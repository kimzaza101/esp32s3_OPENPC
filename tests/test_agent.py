import importlib.util
import json
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("agent", ROOT / "windows-agent/agent.py")
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)
spec = importlib.util.spec_from_file_location("prepare", ROOT / "tools/prepare.py")
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)
SID = "S-1-5-21-100-200-300-1001"


class Probe:
    state = "locked_target"
    session = 1

    def snapshot(self, target):
        return {"session_id": self.session, "session_state": self.state,
                "shell_present": self.state == "unlocked_target"}


class EvidenceTests(unittest.TestCase):
    def test_locked_is_not_input_ready(self):
        status = agent.EvidenceSource(SID, Probe()).status("0" * 32)
        self.assertFalse(status["input_ready"])
        self.assertEqual(status["session_state"], "locked_target")

    def test_transition_changes_epoch(self):
        probe = Probe()
        source = agent.EvidenceSource(SID, probe)
        a = source.status("1" * 32)
        self.assertEqual(a["epoch"], source.status("2" * 32)["epoch"])
        probe.state = "unlocked_target"
        b = source.status("3" * 32)
        self.assertNotEqual(a["epoch"], b["epoch"])
        probe.session = 2
        self.assertNotEqual(b["epoch"], source.status("4" * 32)["epoch"])

    def test_classification(self):
        base = dict(user="target", sid=SID, flags=1, active=True, target_sid=SID)
        self.assertEqual(agent.classify(**base), "unlocked_target")
        for override, expected in [({"flags": 0}, "locked_target"), ({"flags": -1}, "unknown"),
                ({"active": False}, "unknown"), ({"sid": None}, "unknown"),
                ({"sid": "S-1-5-99"}, "other_user"), ({"user": "", "sid": None, "flags": 0}, "logged_out"),
                ({"user": "", "flags": 1}, "unknown")]:
            with self.subTest(override=override):
                self.assertEqual(agent.classify(**(base | override)), expected)


class HttpsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        prepare.make_certificates(out, "127.0.0.1")
        cls.key = "a" * 64  # Synthetic test key only.
        cls.source = agent.EvidenceSource(SID, Probe())
        cls.server = agent.create_server({"agent_key": cls.key, "target_sid": SID, "bind": "127.0.0.1",
            "port": 0, "certificate": str(out / "server.pem"), "private_key": str(out / "server.key")}, cls.source)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"https://127.0.0.1:{cls.server.server_port}/v1/status"
        cls.context = ssl.create_default_context(cafile=str(out / "ca.pem"))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def request(self, payload, key=None, context=None, url=None):
        request = urllib.request.Request(url or self.url, data=payload,
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + (key or self.key)})
        return urllib.request.urlopen(request, context=context or self.context, timeout=4)

    def test_validated_tls_nonce_and_no_ready_claim(self):
        with self.request(json.dumps({"nonce": "b" * 32}).encode()) as response:
            data = json.load(response)
        self.assertEqual(data["nonce"], "b" * 32)
        self.assertEqual(data["target_sid"], SID)
        self.assertFalse(data["input_ready"])

    def test_unauthorized(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(b'{"nonce":"' + b"b" * 32 + b'"}', key="wrong")
        self.assertEqual(error.exception.code, 401)
        error.exception.close()

    def test_invalid_payloads(self):
        for payload in (b"{}", b"garbage", b'{"nonce":1}', b'{"nonce":"wrong"}', b"x" * 300):
            with self.subTest(payload=payload[:30]):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    self.request(payload)
                self.assertEqual(error.exception.code, 400)
                error.exception.close()

    def test_unknown_route(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request(b"{}", url=self.url + "-wrong")
        self.assertEqual(error.exception.code, 404)
        error.exception.close()

    def test_untrusted_certificate_rejected(self):
        with self.assertRaises(urllib.error.URLError):
            self.request(b"{}", context=ssl.create_default_context())

    def test_hostname_mismatch_rejected(self):
        with self.assertRaises(urllib.error.URLError):
            self.request(b"{}", url=self.url.replace("127.0.0.1", "localhost"))


if __name__ == "__main__":
    unittest.main()
