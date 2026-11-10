import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa, utils

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from security_artifacts import encode_vault, verify_partition_table, verify_sbv2, VAULT_SIZE


class SecurityArtifactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        cls.public = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        numbers = key.public_key().public_numbers()
        data = b"synthetic test image".ljust(4096, b"\xff")
        digest = hashlib.sha256(data).digest()
        signature = key.sign(digest, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), utils.Prehashed(hashes.SHA256()))
        block = (b"\xe7\x02\x00\x00" + digest + numbers.n.to_bytes(384, "little") + struct.pack("<I", numbers.e)
                 + pow(2, 6144, numbers.n).to_bytes(384, "little")
                 + struct.pack("<I", (-pow(numbers.n, -1, 2**32)) % 2**32) + signature[::-1])
        block += struct.pack("<I", zlib.crc32(block)) + bytes(16)
        cls.image = data + block.ljust(4096, b"\xff")

    def test_signature_and_tampering(self):
        self.assertEqual(verify_sbv2(self.image, self.public), 0)
        damaged = bytearray(self.image)
        damaged[10] ^= 1
        with self.assertRaisesRegex(ValueError, "digest"):
            verify_sbv2(bytes(damaged), self.public)

    def test_untrusted_key_and_corrupt_block(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=3072).public_key()
        public = other.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        with self.assertRaisesRegex(ValueError, "trusted key"):
            verify_sbv2(self.image, public)
        damaged = bytearray(self.image)
        damaged[-4096 + 900] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC"):
            verify_sbv2(bytes(damaged), self.public)

    def test_vault_matches_firmware_layout_and_limit(self):
        # Disposable test value; never access the owner's local setup in unit tests.
        device = dict(schema=1, credential_kind="numeric_pin", credential="1234")
        vault = encode_vault(device)
        length, = struct.unpack_from("<I", vault)
        self.assertEqual(len(vault), VAULT_SIZE)
        self.assertEqual(json.loads(vault[32:32 + length]), device)
        self.assertEqual(vault[4:32], bytes(28))
        with self.assertRaises(ValueError):
            encode_vault(dict(device, credential="unicode-๑๒๓๔"))
        with self.assertRaises(ValueError):
            encode_vault(dict(device, ssid="x" * 12288))

    def test_partition_layout_and_md5(self):
        records = [("nvs", 1, 2, 0x11000, 0x6000, 0), ("otadata", 1, 0, 0x17000, 0x2000, 0),
                   ("app0", 0, 0x10, 0x20000, 0x300000, 0), ("app1", 0, 0x11, 0x320000, 0x300000, 0),
                   ("vault", 1, 0x40, 0x620000, 0x20000, 1)]
        table = b"".join(struct.pack("<HBBII16sI", 0x50AA, kind, sub, offset, size, name.encode(), flags)
                         for name, kind, sub, offset, size, flags in records)
        table += b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(table).digest()
        self.assertEqual(verify_partition_table(table)["vault"][-1], 1)
        with self.assertRaisesRegex(ValueError, "MD5"):
            verify_partition_table(table[:-1] + bytes([table[-1] ^ 1]))
        # Even a valid new MD5 cannot make an unexpected partition layout acceptable.
        changed = bytearray(table[:-32])
        changed[-4] = 0
        changed += b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(changed).digest()
        with self.assertRaisesRegex(ValueError, "layout"):
            verify_partition_table(bytes(changed))


if __name__ == "__main__":
    unittest.main()
