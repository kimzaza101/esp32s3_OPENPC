"""Prepare and verify signed/encrypted recovery artifacts OFFLINE. No hardware writes."""
import argparse
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile
import struct

from cryptography.hazmat.primitives import serialization
from bootstrap_secure_build import bootstrap
from prepare import protect_directory, write_private
from security_artifacts import (VAULT_OFFSET, VAULT_SIZE, encode_vault, sha256,
                                validate_audit, verify_partition_table, verify_release_config, verify_sbv2)

ROOT = Path(__file__).resolve().parents[1]


def prepare_bundle(out, espsecure):
    if out.exists():
        raise ValueError("Output already exists; preserve each reviewed kit and use a new directory")
    if not out.is_relative_to(ROOT / ".local/security"):
        raise ValueError("Output must be inside the protected .local/security directory")
    bootstrap()
    keys = ROOT / ".local/security/keys"
    key_set = json.loads((keys / "key-set.json").read_text())
    audit_bytes = (ROOT / ".local/security/device-audit.json").read_bytes()
    mac = validate_audit(json.loads(audit_bytes))
    if not key_set.get("device_bound") or mac != key_set["device_mac"] or sha256(audit_bytes) != key_set["audit_sha256"]:
        raise ValueError("Device audit and key binding do not match")
    flash_key = keys / "flash-encryption.bin"
    if len(flash_key.read_bytes()) != 32 or sha256(flash_key.read_bytes()) != key_set["flash_key_sha256"]:
        raise ValueError("Flash encryption key mismatch")
    for role in ("primary", "recovery"):
        public = (keys / f"secure-boot-{role}-public.pem").read_bytes()
        private = serialization.load_pem_private_key((keys / f"secure-boot-{role}.pem").read_bytes(), None)
        if private.key_size != 3072 or private.public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo) != public:
            raise ValueError("Signing key pair mismatch")
        if sha256(public) != key_set["signing_public_sha256"][role]:
            raise ValueError("Public key manifest mismatch")
    build = ROOT / ".pio/build/secure-release"
    effective = verify_release_config((ROOT / "sdkconfig.secure-release").read_text())
    built_config = json.loads((build / "config/sdkconfig.json").read_text())
    config_text = "\n".join("CONFIG_" + name + "=" + ("y" if value is True else "n" if value is False else
                            json.dumps(value) if isinstance(value, str) and not value.startswith("0x") else str(value))
                            for name, value in built_config.items())
    # Numeric hex sdkconfig values are represented as integers in the JSON export.
    config_text = config_text.replace("CONFIG_PARTITION_TABLE_OFFSET=65536", "CONFIG_PARTITION_TABLE_OFFSET=0x10000")
    if verify_release_config(config_text) != effective:
        raise ValueError("Built sdkconfig differs from the reviewed release config")
    project = json.loads((build / "project_description.json").read_text())
    if project["git_revision"] != "5.5.5" or project["target"] != "esp32s3":
        raise ValueError("Unexpected ESP-IDF version or target")
    arduino_package = Path(project["idf_path"]).parent / "framework-arduinoespressif32/package.json"
    if json.loads(arduino_package.read_text())["version"] != "4.30312.261024":
        raise ValueError("Unexpected Arduino source package")
    for name in ("bootloader.bin", "firmware.bin"):
        header = (build / name).read_bytes()[:24]
        if len(header) != 24 or header[0] != 0xE9 or struct.unpack_from("<H", header, 12)[0] != 9:
            raise ValueError("Image is not an ESP32-S3 image: " + name)
    table = (build / "partitions.bin").read_bytes()
    verify_partition_table(table)
    device = json.loads((ROOT / ".local/setup/device.json").read_text())
    vault = encode_vault(device)
    protect_directory(out)
    tool_calls = 0

    def run(*args):
        nonlocal tool_calls
        result = subprocess.run([str(espsecure), *map(str, args)], capture_output=True, cwd=ROOT)
        if result.returncode:
            raise ValueError("Offline espsecure operation failed: " + str(args[0]))
        tool_calls += 1

    def sign(source, destination, role):
        run("sign-data", "--version", "2", "--keyfile", keys / f"secure-boot-{role}.pem",
            "--output", destination, "--", source)

    for role in ("primary", "recovery"):
        run("digest-sbv2-public-key", "--keyfile", keys / f"secure-boot-{role}-public.pem",
            "--output", out / f"secure-boot-{role}-digest.bin")
    signed_boot = out / "bootloader-dual-signed.bin"
    # PIO's raw bootloader/app binaries already have the correct SBv2 padding policy.
    sign(build / "bootloader.bin", signed_boot, "primary")
    run("sign-data", "--version", "2", "--append-signatures", "--keyfile", keys / "secure-boot-recovery.pem", "--", signed_boot)
    apps = {}
    for role in ("primary", "recovery"):
        path = out / f"app-{role}-signed.bin"
        sign(build / "firmware.bin", path, role)
        apps[role] = path
    signatures = {}
    for path, roles in ((signed_boot, ("primary", "recovery")), (apps["primary"], ("primary",)),
                        (apps["recovery"], ("recovery",))):
        if path.stat().st_size > (0x10000 if path == signed_boot else 0x300000):
            raise ValueError("Signed image exceeds its reserved flash area")
        for role in roles:
            public = keys / f"secure-boot-{role}-public.pem"
            data = path.read_bytes()
            index = verify_sbv2(data, public.read_bytes())
            signatures[path.name + ":" + role] = index
            start = len(data) - 4096 + index * 1216
            if hashlib.sha256(data[start + 36:start + 812]).digest() != (out / f"secure-boot-{role}-digest.bin").read_bytes():
                raise ValueError("eFuse digest differs from signed image public-key block")
            run("verify-signature", "--version", "2", "--keyfile", public, "--", path)
    # Negative test: a changed application must fail the independent signature check.
    damaged = bytearray(apps["primary"].read_bytes())
    damaged[128] ^= 1
    try:
        verify_sbv2(bytes(damaged), (keys / "secure-boot-primary-public.pem").read_bytes())
    except ValueError:
        pass
    else:
        raise ValueError("Tampered image unexpectedly verified")

    write_private(out / "partitions.bin", table)
    write_private(out / "otadata-erased.bin", b"\xff" * 0x2000)
    images = [(0, signed_boot, "before-first-boot"), (0x10000, out / "partitions.bin", "before-first-boot"),
              (0x17000, out / "otadata-erased.bin", "before-first-boot"),
              (0x20000, apps["primary"], "before-first-boot"),
              (0x320000, apps["recovery"], "before-first-boot")]
    entries = []
    with tempfile.TemporaryDirectory(prefix="offline-", dir=out) as temporary:
        temporary = Path(temporary)
        plaintext = temporary / "vault-plaintext.bin"
        write_private(plaintext, vault)
        for address, source, stage in images + [(VAULT_OFFSET, plaintext, "after-release-mode-verified")]:
            name = "vault" if address == VAULT_OFFSET else source.stem
            encrypted = out / f"{name}-encrypted.bin"
            run("encrypt-flash-data", "--aes-xts", "--keyfile", flash_key, "--address", hex(address),
                "--output", encrypted, source)
            restored = temporary / "restored.bin"
            run("decrypt-flash-data", "--aes-xts", "--keyfile", flash_key, "--address", hex(address),
                "--output", restored, encrypted)
            if restored.read_bytes() != source.read_bytes() or encrypted.read_bytes() == source.read_bytes():
                raise ValueError("Encryption round-trip failed")
            entries.append({"address": hex(address), "plaintext": None if address == VAULT_OFFSET else source.name,
                            "ciphertext": encrypted.name, "length": encrypted.stat().st_size,
                            "ciphertext_sha256": sha256(encrypted.read_bytes()), "initial_stage": stage})
        # AES-XTS depends on the absolute flash address. An incorrect offset must not restore the image.
        run("decrypt-flash-data", "--aes-xts", "--keyfile", flash_key, "--address", hex(VAULT_OFFSET + 0x1000),
            "--output", temporary / "wrong-address.bin", out / "vault-encrypted.bin")
        if (temporary / "wrong-address.bin").read_bytes() == vault:
            raise ValueError("Incorrect flash offset unexpectedly restored the vault")
    manifest = {"schema": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
                "status": "OFFLINE_VERIFIED_NOT_ACTIVATED", "device_mac": mac,
                "key_set_id": key_set["key_set_id"], "audit_sha256": sha256(audit_bytes),
                "external_backup_exists": False, "hardware_boot_tested": False,
                "esp_idf": "5.5.5", "arduino": "3.3.12", "platform_espressif32": "8.0.0",
                "effective_security": effective, "signature_blocks": signatures,
                "tamper_rejected": True, "ciphertext_round_trips": len(entries), "wrong_offset_rejected": True,
                "espsecure_operations": tool_calls, "images": entries,
                "efuse_plan": ["BLOCK_KEY0: XTS_AES_128_KEY; read/write protected",
                               "BLOCK_KEY1: SECURE_BOOT_DIGEST0 (primary); write protected, READABLE",
                               "BLOCK_KEY2: SECURE_BOOT_DIGEST1 (recovery); write protected, READABLE"],
                "activation_requires_review": True}
    manifest["source_sha256"] = {str(path.relative_to(ROOT)): sha256(path.read_bytes())
                                 for folder in ("src", "include", "config", "components")
                                 for path in (ROOT / folder).rglob("*") if path.is_file()}
    manifest["source_sha256"]["platformio.ini"] = sha256((ROOT / "platformio.ini").read_bytes())
    manifest["files"] = {path.name: sha256(path.read_bytes()) for path in out.iterdir() if path.is_file()}
    write_private(out / "manifest.json", json.dumps(manifest, indent=2))
    write_private(out / "READ-ME-FIRST.txt", (
        "OFFLINE VERIFIED ONLY. NOT ACTIVATED OR HARDWARE BOOT-TESTED.\n"
        "This directory contains encrypted Windows credentials. The ZIP also contains PRIVATE KEYS.\n"
        "Local ACLs are access control; this ZIP is NOT password-encrypted or an independent backup.\n"
        "Never publish, attach, or upload this kit to GitHub. Keep an independent protected copy when possible.\n"
        "Do not flash these files until the device-specific activation procedure is reviewed and approved.\n"
        "First boot of the signed security bootloader can burn irreversible eFuses.\n"
        "Initial staging uses signed PLAINTEXT boot/app images and the plain partition table.\n"
        "The bootloader must encrypt these in place using the pre-burned host-retained XTS key.\n"
        "Do NOT stage the encrypted vault before that first boot: it would be encrypted twice.\n"
        "Write vault-encrypted.bin only AFTER confirming release-mode flash encryption and Secure Boot.\n"
        "Subsequent UART recovery uses CIPHERTEXT at the exact offsets in manifest.json, no stub/compression.\n"
        "Never use the old plaintext full-flash backup after activation.\n"
        "Preserve COM/UART access, stable power and both signing keys. Do not read-protect boot digests.\n"
        "See docs/permanent-security.md for scope, checks and remaining activation work.\n"))
    archive = out / "PRIVATE-recovery-kit.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as zip_file:
        for path in keys.iterdir():
            if path.is_file():
                zip_file.write(path, "keys/" + path.name)
        zip_file.writestr("device-audit.json", audit_bytes)
        for path in out.iterdir():
            if path.is_file() and path != archive:
                zip_file.write(path, "images/" + path.name)
    with zipfile.ZipFile(archive) as zip_file:
        if zip_file.testzip() is not None:
            raise ValueError("Recovery archive CRC check failed")
        for path in keys.iterdir():
            if path.is_file() and zip_file.read("keys/" + path.name) != path.read_bytes():
                raise ValueError("Recovery key archive comparison failed")
        for path in out.iterdir():
            if path.is_file() and path != archive and zip_file.read("images/" + path.name) != path.read_bytes():
                raise ValueError("Recovery image archive comparison failed")
    write_private(out / "archive-sha256.txt", sha256(archive.read_bytes()) + "  " + archive.name + "\n")
    print("Prepared offline-verified kit:", out)
    print("Verified signatures, tamper rejection, six ciphertext round-trips, wrong-offset rejection and recovery ZIP.")
    print("No serial/device access, credential provisioning or eFuse writes. No independent backup exists.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / ".local/security/candidate")
    parser.add_argument("--espsecure", type=Path, default=Path.home() / ".platformio/packages/tool-esptool/espsecure.exe")
    args = parser.parse_args()
    try:
        prepare_bundle(args.out.resolve(), args.espsecure.resolve())
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None
