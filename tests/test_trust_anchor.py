import importlib.util
from pathlib import Path
import ssl
import unittest
from unittest.mock import MagicMock, patch

spec = importlib.util.spec_from_file_location("prepare_trust", Path(__file__).resolve().parents[1] / "tools/prepare.py")
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class TrustAnchorTests(unittest.TestCase):
    def run_fetch(self, chain, trusted):
        context = MagicMock()
        context.get_ca_certs.return_value = trusted
        context.wrap_socket.return_value.__enter__.return_value.get_verified_chain.return_value = chain
        with patch.object(prepare.ssl, "create_default_context", return_value=context), \
                patch.object(prepare.socket, "create_connection"), \
                patch.object(prepare.x509, "load_der_x509_certificate", side_effect=AssertionError("Do not reparse trusted roots")):
            result = prepare.telegram_trust_anchor()
        context.wrap_socket.assert_called_once()
        self.assertEqual(context.wrap_socket.call_args.kwargs["server_hostname"], "api.telegram.org")
        context.get_ca_certs.assert_called_once_with(binary_form=True)
        return result

    def test_exports_exact_trust_anchor_from_verified_chain(self):
        root_der = b"DER anchor returned by verified TLS"
        pem = self.run_fetch([b"leaf", root_der], [root_der])
        self.assertEqual(ssl.PEM_cert_to_DER_cert(pem), root_der)

    def test_empty_verified_chain_rejected(self):
        with self.assertRaises(RuntimeError):
            self.run_fetch([], [])

    def test_chain_not_anchored_in_ca_store_rejected(self):
        with self.assertRaises(RuntimeError):
            self.run_fetch([b"leaf", b"untrusted root"], [b"different trusted root"])

    def test_tls_verification_failure_is_not_bypassed(self):
        context = MagicMock()
        context.wrap_socket.side_effect = ssl.SSLCertVerificationError("invalid certificate")
        with patch.object(prepare.ssl, "create_default_context", return_value=context), \
                patch.object(prepare.socket, "create_connection"):
            with self.assertRaises(ssl.SSLCertVerificationError):
                prepare.telegram_trust_anchor()


if __name__ == "__main__":
    unittest.main()
