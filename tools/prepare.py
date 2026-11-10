"""Create protected local setup files; optional visible token entry, no secrets in status output."""
from __future__ import annotations
import argparse
import csv
import getpass
import ipaddress
import json
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def protect_directory(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], text=True)
        sid = next(csv.reader([identity.strip()]))[1]
        subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"*{sid}:(OI)(CI)F",
                        "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"], check=True,
                       stdout=subprocess.DEVNULL)
    else:
        path.chmod(0o700)


def write_private(path: Path, data: str | bytes):
    if isinstance(data, str):
        data = data.encode("utf-8")
    with path.open("xb") as file:
        file.write(data)
    if sys.platform != "win32":
        path.chmod(0o600)


def telegram_trust_anchor() -> str:
    # Python 3.13+ returns the actually VERIFIED chain, including its trust anchor.
    context = ssl.create_default_context()
    with socket.create_connection(("api.telegram.org", 443), timeout=8) as connection:
        with context.wrap_socket(connection, server_hostname="api.telegram.org") as tls:
            chain = tls.get_verified_chain()
    if not chain or chain[-1] not in context.get_ca_certs(binary_form=True):
        raise RuntimeError("Verified chain did not end in the local trusted CA store; provide --telegram-ca")
    # TLS already checked the server, hostname and chain. Preserve the exact trusted
    # DER bytes instead of reparsing legacy trust anchors with cryptography: some
    # installed public roots have serial 0, deprecated by that independent parser.
    return ssl.DER_cert_to_PEM_cert(chain[-1])


def make_certificates(out: Path, host: str):
    now = datetime.now(timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Remote PC private CA")])
    ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
          .not_valid_after(now + timedelta(days=730)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), False)
          .sign(key, hashes.SHA256()))
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    try:
        san = x509.IPAddress(ipaddress.ip_address(host))
    except ValueError:
        san = x509.DNSName(host)
    server = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, host)]))
              .issuer_name(name).public_key(server_key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
              .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
              .add_extension(x509.KeyUsage(True, False, True, False, False, False, False, False, False), True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(server_key.public_key()), False)
              .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), False)
              .add_extension(x509.SubjectAlternativeName([san]), False)
              .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
              .sign(key, hashes.SHA256()))
    for filename, obj in (("ca.key", key), ("server.key", server_key)):
        write_private(out / filename, obj.private_bytes(serialization.Encoding.PEM,
                      serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    write_private(out / "ca.pem", ca.public_bytes(serialization.Encoding.PEM))
    write_private(out / "server.pem", server.public_bytes(serialization.Encoding.PEM))
    return ca.public_bytes(serialization.Encoding.PEM).decode()


def prompt_telegram(pair_telegram, visible_token=False):
    from telegram_pairing import normalize_token, pair
    while True:
        token = (input("Telegram bot token (visible): ") if visible_token else
                 getpass.getpass("Telegram bot token (hidden): "))
        try:
            token = normalize_token(token)
            if pair_telegram:
                chat_id, user_id = pair(token)
                return token, chat_id, user_id
        except RuntimeError as error:
            print(str(error))
            print("Try the token again. Wi-Fi entries are kept for this setup session. Ctrl+C cancels.")
            continue
        chat_id = int(input("Authorized private chat ID: "))
        user_id = int(input("Authorized user ID: "))
        return token, chat_id, user_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True, help="Reserved LAN IPv4 or DNS name of Windows PC")
    parser.add_argument("--target-sid", required=True)
    parser.add_argument("--mac", required=True, help="Wired Ethernet MAC, colon-separated")
    parser.add_argument("--out", type=Path, default=Path(".local/setup"))
    parser.add_argument("--telegram-ca", type=Path, help="Optional verified public Telegram trust anchor")
    parser.add_argument("--password-us", action="store_true", help="ASCII US-layout password instead of numeric PIN")
    parser.add_argument("--pair-telegram", action="store_true", help="Discover owner IDs using a private random challenge")
    parser.add_argument("--visible-token", action="store_true", help="Show bot token as it is typed in this local terminal")
    parser.add_argument("--ssid", help="Pre-fill the known Wi-Fi SSID without storing it in source")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Output directory must be new/empty; use a new name for credential rotation")
    protect_directory(out)
    ssid = args.ssid or input("Wi-Fi SSID: ").strip()
    if args.ssid:
        print(f"Wi-Fi SSID: {ssid}")
    wifi_password = getpass.getpass("Wi-Fi password (hidden): ")
    token, chat_id, user_id = prompt_telegram(args.pair_telegram, args.visible_token)
    credential = getpass.getpass("US ASCII password (hidden): " if args.password_us else "Numeric Windows PIN (hidden): ")
    repeated = getpass.getpass("Repeat credential (hidden): ")
    if credential != repeated or not credential or len(credential) > (128 if args.password_us else 32):
        parser.error("Credential mismatch or invalid length")
    if (args.password_us and any(not 32 <= ord(c) <= 126 for c in credential)) or (
            not args.password_us and any(c not in "0123456789" for c in credential)):
        parser.error("Only printable US ASCII passwords or numeric PINs are supported")
    telegram_ca = args.telegram_ca.read_text(encoding="ascii") if args.telegram_ca else telegram_trust_anchor()
    agent_ca = make_certificates(out, args.host)
    key = secrets.token_hex(32)
    agent = {"bind": "0.0.0.0", "port": 8443, "agent_key": key, "target_sid": args.target_sid,
             "certificate": str(out / "server.pem"), "private_key": str(out / "server.key")}
    device = {"schema": 1, "ssid": ssid, "wifi_password": wifi_password, "telegram_token": token,
              "chat_id": chat_id, "user_id": user_id, "agent_host": args.host, "agent_port": 8443,
              "agent_key": key, "agent_ca": agent_ca, "telegram_ca": telegram_ca,
              "target_sid": args.target_sid, "credential_kind": "password_us" if args.password_us else "numeric_pin",
              "credential": credential, "key_interval_ms": 100, "mac": args.mac}
    write_private(out / "agent.json", json.dumps(agent, indent=2))
    write_private(out / "device.json", json.dumps(device, ensure_ascii=True, separators=(",", ":")))
    print(f"Prepared protected files in {out}. Do not commit/copy device.json to the agent.")


if __name__ == "__main__":
    main()
