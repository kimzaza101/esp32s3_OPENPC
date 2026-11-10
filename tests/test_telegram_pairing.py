import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("pairing", Path(__file__).resolve().parents[1] / "tools/telegram_pairing.py")
pairing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pairing)


class PairingTests(unittest.TestCase):
    def setUp(self):
        self.challenge = "a" * 32
        self.message = {"chat": {"id": 101, "type": "private"},
                        "from": {"id": 101, "is_bot": False}, "date": 1000,
                        "text": "/pair " + self.challenge}

    def test_private_challenge_matches_identity(self):
        self.assertEqual(pairing.match_pair(self.message, self.challenge, 1000), (101, 101))

    def test_nonce_and_message_age_must_match(self):
        self.assertIsNone(pairing.match_pair(self.message, "b" * 32, 1000))
        self.assertIsNone(pairing.match_pair(self.message, self.challenge, 1061))
        self.assertIsNone(pairing.match_pair(self.message, self.challenge, 994))

    def test_group_bot_and_different_sender_rejected(self):
        for change in ({"chat": {"id": -1, "type": "group"}},
                       {"from": {"id": 101, "is_bot": True}},
                       {"from": {"id": 102, "is_bot": False}}, {"text": "hello"},
                       {"chat": None}, {"from": []}):
            with self.subTest(change=change):
                self.assertIsNone(pairing.match_pair(self.message | change, self.challenge, 1000))

    def test_invalid_token_rejected_before_network(self):
        secret = "invalid token containing control\ncharacters"
        with self.assertRaises(RuntimeError) as error:
            pairing.pair(secret)
        self.assertNotIn(secret, str(error.exception))

    def test_token_whitespace_and_surrounding_quotes(self):
        token = "123456789:" + "a" * 35
        self.assertEqual(pairing.normalize_token(" \t" + token + "\n"), token)
        self.assertEqual(pairing.normalize_token(' "' + token + '" '), token)
        with self.assertRaises(RuntimeError):
            pairing.normalize_token("Here is your token: " + token)


if __name__ == "__main__":
    unittest.main()
