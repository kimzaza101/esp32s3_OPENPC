"""Offline checks for the ESP32-S3 security preparation kit. No serial access."""
import hashlib
import json
import re
import struct
import zlib
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, utils

VAULT_OFFSET = 0x620000
VAULT_SIZE = 0x20000
VAULT_MAX = 12288


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_release_config(text):
    values = {}
    for line in text.splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            name, value = line.split("=", 1)
            values[name] = value
    required = {
        "SECURE_BOOT": "y", "SECURE_BOOT_V2_ENABLED": "y",
        "SECURE_SIGNED_APPS_RSA_SCHEME": "y", "SECURE_BOOT_BUILD_SIGNED_BINARIES": "y",
        "SECURE_FLASH_ENC_ENABLED": "y", "SECURE_FLASH_ENCRYPTION_AES128": "y",
        "SECURE_FLASH_ENCRYPTION_MODE_RELEASE": "y", "SECURE_ENABLE_SECURE_ROM_DL_MODE": "y",
        "SECURE_FLASH_CHECK_ENC_EN_IN_APP": "y", "ESPTOOLPY_FLASHSIZE_16MB": "y",
        "PARTITION_TABLE_OFFSET": "0x10000", "TINYUSB_ENABLED": "y",
        "SECURE_BOOT_SIGNING_KEY": '".local/security/keys/secure-boot-primary.pem"',
    }
    forbidden = ("SECURE_BOOT_INSECURE", "SECURE_BOOT_ALLOW_JTAG",
                 "SECURE_BOOT_ENABLE_AGGRESSIVE_KEY_REVOKE", "SECURE_DISABLE_ROM_DL_MODE",
                 "SECURE_INSECURE_ALLOW_DL_MODE", "SECURE_FLASH_ENCRYPTION_MODE_DEVELOPMENT",
                 "SECURE_BOOT_V2_ALLOW_EFUSE_RD_DIS", "SPIRAM")
    for name, value in required.items():
        if values.get("CONFIG_" + name) != value:
            raise ValueError("Release config mismatch: " + name)
    if any(values.get("CONFIG_" + name) == "y" for name in forbidden):
        raise ValueError("Unexpected insecure/recovery policy in release config")
    return {name: values["CONFIG_" + name] for name in required}


def validate_audit(audit):
    def value(name):
        return audit[name]["value"]
    if value("SECURE_BOOT_EN") is not False or value("SPI_BOOT_CRYPT_CNT") != "Disable":
        raise ValueError("Expected a device with security not yet enabled")
    for index in range(3):
        block = audit[f"BLOCK_KEY{index}"]
        digits = str(block["value"]).lower().replace("0x", "").replace(" ", "").replace(":", "")
        if not digits or set(digits) != {"0"} or not block["readable"] or not block["writeable"]:
            raise ValueError("Key block unavailable; a device-specific review is required")
        if value(f"KEY_PURPOSE_{index}") != "USER" or value(f"SECURE_BOOT_KEY_REVOKE{index}") is not False:
            raise ValueError("Key purpose/revocation differs from the reviewed plan")
    if value("DIS_DOWNLOAD_MODE") or value("ENABLE_SECURITY_DOWNLOAD"):
        raise ValueError("Device download mode differs from the reviewed plan")
    match = re.fullmatch(r"([0-9a-f]{2}(?::[0-9a-f]{2}){5})(?: \(OK\))?", str(value("MAC")).lower(), re.I)
    if not match:
        raise ValueError("Unrecognized or failed MAC audit")
    return match.group(1).lower()


def verify_partition_table(data):
    expected = {
        "nvs": (1, 2, 0x11000, 0x6000, 0),
        "otadata": (1, 0, 0x17000, 0x2000, 0),
        "app0": (0, 0x10, 0x20000, 0x300000, 0),
        "app1": (0, 0x11, 0x320000, 0x300000, 0),
        "vault": (1, 0x40, VAULT_OFFSET, VAULT_SIZE, 1),
    }
    found = {}
    md5_checked = False
    for offset in range(0, len(data), 32):
        record = data[offset:offset + 32]
        if record[:2] == b"\xeb\xeb":
            if record[:16] != b"\xeb\xeb" + b"\xff" * 14 or record[16:] != hashlib.md5(data[:offset]).digest():
                raise ValueError("Partition table MD5 mismatch")
            md5_checked = True
            break
        if record[:2] == b"\xff\xff":
            break
        if len(record) != 32:
            raise ValueError("Truncated partition record")
        magic, kind, subtype, start, size, label, flags = struct.unpack("<HBBII16sI", record)
        name = label.split(b"\0", 1)[0].decode("ascii")
        if magic != 0x50AA or name in found:
            raise ValueError("Invalid/duplicate partition record")
        found[name] = (kind, subtype, start, size, flags)
    if found != expected or not md5_checked:
        raise ValueError("Partition layout differs from the reviewed 16 MB plan")
    return found


def encode_vault(device):
    if device.get("schema") != 1 or device.get("credential_kind") != "numeric_pin":
        raise ValueError("This kit requires the reviewed numeric PIN setup")
    pin = device.get("credential", "")
    if not pin.isascii() or not pin.isdigit() or not 4 <= len(pin) <= 32:
        raise ValueError("Invalid numeric PIN; value is not printed")
    payload = json.dumps(device, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if not payload or len(payload) > VAULT_MAX:
        raise ValueError("Vault payload exceeds the firmware limit")
    return struct.pack("<I", len(payload)) + bytes(28) + payload + bytes(VAULT_SIZE - 32 - len(payload))


def verify_sbv2(image, public_pem):
    """Check RSA-3072 key, CRC, digest and PSS signature independently of espsecure."""
    if len(image) < 8192 or len(image) % 4096:
        raise ValueError("Signed image alignment is invalid")
    public = serialization.load_pem_public_key(public_pem)
    numbers = public.public_numbers()
    digest = hashlib.sha256(image[:-4096]).digest()
    for index in range(3):
        block = image[-4096 + index * 1216:][:1216]
        if block[:2] != b"\xe7\x02":
            continue
        if struct.unpack_from("<I", block, 1196)[0] != zlib.crc32(block[:1196]) & 0xFFFFFFFF:
            raise ValueError("Signature block CRC mismatch")
        if block[4:36] != digest:
            raise ValueError("Signed image digest mismatch")
        if int.from_bytes(block[36:420], "little") != numbers.n or int.from_bytes(block[420:424], "little") != numbers.e:
            continue
        if int.from_bytes(block[424:808], "little") != pow(2, 6144, numbers.n) or int.from_bytes(block[808:812], "little") != (-pow(numbers.n, -1, 2**32)) % 2**32:
            raise ValueError("RSA hardware verification parameters mismatch")
        public.verify(block[812:1196][::-1], digest,
                      padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                      utils.Prehashed(hashes.SHA256()))
        return index
    raise ValueError("No signature matches the trusted key")
