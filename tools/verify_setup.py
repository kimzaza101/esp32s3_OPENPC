"""Read-only setup preflight. Prints booleans/evidence only; never prints credentials."""
import argparse
import hmac
import http.client
import importlib.util
import json
from pathlib import Path
import secrets
import socket
import ssl
import threading
import urllib.request


def telegram_call(token, ca, method):
    context = ssl.create_default_context(cadata=ca)
    request = urllib.request.Request("https://api.telegram.org/bot" + token + "/" + method,
        data=b"{}", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, context=context, timeout=8) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise RuntimeError("Response too large")
    result = json.loads(raw)
    if result.get("ok") is not True:
        raise RuntimeError("Telegram request rejected")
    return result["result"]


def probe_agent(setup, device, config):
    spec = importlib.util.spec_from_file_location("local_agent_preflight",
        Path(__file__).resolve().parents[1] / "windows-agent/agent.py")
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    # Force loopback and an ephemeral port. Do not modify agent.json or install a task.
    server_config = dict(config, bind="127.0.0.1", port=0)
    server = agent.create_server(server_config, agent.EvidenceSource(config["target_sid"], agent.WindowsProbe()))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        context = ssl.create_default_context(cafile=str(setup / "ca.pem"))
        challenge = secrets.token_hex(16)
        payload = json.dumps({"nonce": challenge}).encode()
        with socket.create_connection(("127.0.0.1", server.server_port), timeout=5) as raw:
            # Verify the configured PC identity even though the test transport is loopback.
            with context.wrap_socket(raw, server_hostname=device["agent_host"]) as tls:
                request = ("POST /v1/status HTTP/1.0\r\nHost: " + device["agent_host"] +
                    "\r\nAuthorization: Bearer " + config["agent_key"] +
                    "\r\nContent-Type: application/json\r\nContent-Length: " + str(len(payload)) + "\r\n\r\n").encode()
                tls.sendall(request + payload)
                response = http.client.HTTPResponse(tls)
                response.begin()
                if response.status != 200:
                    raise RuntimeError("Agent rejected preflight")
                result = json.loads(response.read(8193))
                response.close()
        if result.get("nonce") != challenge:
            raise RuntimeError("Agent nonce mismatch")
        return result
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", type=Path, default=Path(".local/setup"))
    args = parser.parse_args()
    checks = {}
    try:
        setup = args.setup.resolve()
        device = json.loads((setup / "device.json").read_text(encoding="utf-8-sig"))
        config = json.loads((setup / "agent.json").read_text(encoding="utf-8-sig"))
        checks["config_consistent"] = (device["schema"] == 1 and device["target_sid"] == config["target_sid"] and
            hmac.compare_digest(device["agent_key"], config["agent_key"]) and
            device["agent_ca"] == (setup / "ca.pem").read_text(encoding="ascii") and
            device["chat_id"] == device["user_id"] and device["chat_id"] > 0)
        if not checks["config_consistent"]:
            raise RuntimeError("Inconsistent setup")
        from telegram_pairing import normalize_token
        token = normalize_token(device["telegram_token"])
        bot = telegram_call(token, device["telegram_ca"], "getMe")
        checks["telegram_bot_authenticated"] = bot.get("is_bot") is True and str(bot.get("id")) == token.split(":", 1)[0]
        checks["telegram_polling_available"] = not telegram_call(token, device["telegram_ca"], "getWebhookInfo").get("url")
        evidence = probe_agent(setup, device, config)
        checks["agent_https_authenticated"] = evidence.get("schema") == 1
        checks["agent_target_matches"] = evidence.get("target_sid") == device["target_sid"]
        checks["agent_does_not_claim_input_ready"] = evidence.get("input_ready") is False
        checks["agent_response_has_no_credentials"] = not {"credential", "pin", "password", "telegram_token", "agent_key"}.intersection(evidence)
        report = {"checks": checks, "observed_console": {"session_state": evidence.get("session_state"),
            "shell_present": evidence.get("shell_present"), "input_ready": evidence.get("input_ready")},
            "scope": "read_only_telegram_and_loopback_agent; no_PIN_typing_or_SYSTEM_install"}
        print(json.dumps(report, indent=2))
        if not all(checks.values()):
            raise SystemExit(1)
    except Exception as error:
        # urllib errors may contain token-bearing URLs. Never print exception text/traceback.
        print(json.dumps({"checks_completed": checks, "preflight_failed": type(error).__name__,
                          "credentials_omitted": True}, indent=2))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
