"""Generate a unique host key set for this device project. No device/eFuse access."""
import hashlib
import json
from pathlib import Path
import secrets
import uuid
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from prepare import protect_directory, write_private
from security_artifacts import validate_audit

ROOT = Path(__file__).resolve().parents[1]
audit_bytes = (ROOT / ".local/security/device-audit.json").read_bytes()
device_mac = validate_audit(json.loads(audit_bytes))
directory = ROOT / ".local/security/keys"
if directory.exists() and any(directory.iterdir()):
    raise SystemExit("Security key directory already contains files; never overwrite an existing key set")
protect_directory(directory)
manifest = {"schema": 1, "key_set_id": str(uuid.uuid4()), "target_chip": "esp32s3",
            "flash_bytes": 16777216, "rsa_bits": 3072, "flash_key_bits": 256,
            "device_bound": True, "device_mac": device_mac, "audit_file": "../device-audit.json",
            "audit_sha256": hashlib.sha256(audit_bytes).hexdigest(), "signing_public_sha256": {}}
for name in ("primary", "recovery"):
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    write_private(directory / f"secure-boot-{name}.pem", key.private_bytes(serialization.Encoding.PEM,
                  serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    write_private(directory / f"secure-boot-{name}-public.pem", public)
    manifest["signing_public_sha256"][name] = hashlib.sha256(public).hexdigest()
flash_key = secrets.token_bytes(32)
write_private(directory / "flash-encryption.bin", flash_key)
manifest["flash_key_sha256"] = hashlib.sha256(flash_key).hexdigest()
write_private(directory / "key-set.json", json.dumps(manifest, indent=2))
print("Prepared protected RSA-3072 primary/recovery keys and a unique AES-XTS key.")
print("No device access or eFuse changes. Back up the key set offline before activation.")
