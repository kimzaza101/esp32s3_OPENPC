import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prepare = load_module("prepare_input", "prepare.py")
pairing = load_module("pairing_input", "telegram_pairing.py")


class PrepareInputTests(unittest.TestCase):
    def test_visible_token_retries_bad_format_without_restarting_setup(self):
        token = "123456789:" + "a" * 35
        output = io.StringIO()
        with patch.dict(sys.modules, {"telegram_pairing": pairing}), \
                patch("builtins.input", side_effect=["@wrong_bot", token]) as prompt, \
                patch.object(prepare.getpass, "getpass") as hidden, \
                patch.object(pairing, "pair", return_value=(101, 101)) as pair, \
                contextlib.redirect_stdout(output):
            self.assertEqual(prepare.prompt_telegram(True, True), (token, 101, 101))
        self.assertEqual(prompt.call_count, 2)
        hidden.assert_not_called()
        pair.assert_called_once_with(token)
        self.assertTrue(all("visible" in call.args[0] for call in prompt.call_args_list))
        self.assertNotIn(token, output.getvalue())

    def test_api_error_allows_new_token(self):
        old_token = "123456789:" + "a" * 35
        new_token = "123456789:" + "b" * 35
        with patch.dict(sys.modules, {"telegram_pairing": pairing}), \
                patch("builtins.input", side_effect=[old_token, new_token]), \
                patch.object(pairing, "pair", side_effect=[RuntimeError("Telegram API HTTP 401"), (101, 101)]) as pair, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(prepare.prompt_telegram(True, True), (new_token, 101, 101))
        self.assertEqual(pair.call_count, 2)

    def test_standalone_default_uses_hidden_token_entry(self):
        token = "123456789:" + "a" * 35
        with patch.dict(sys.modules, {"telegram_pairing": pairing}), \
                patch("builtins.input") as visible, \
                patch.object(prepare.getpass, "getpass", return_value=token) as hidden, \
                patch.object(pairing, "pair", return_value=(101, 101)):
            self.assertEqual(prepare.prompt_telegram(True), (token, 101, 101))
        visible.assert_not_called()
        hidden.assert_called_once()


if __name__ == "__main__":
    unittest.main()
