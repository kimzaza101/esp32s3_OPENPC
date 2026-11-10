"""Read-only Telegram pairing: token stays local; user sends a random challenge in private chat."""
import hmac
import json
import re
from http.client import HTTPException
import secrets
import ssl
import time
import urllib.error
import urllib.request


def match_pair(message, challenge, now):
    if not isinstance(message, dict):
        return None
    chat, sender = message.get("chat", {}), message.get("from", {})
    if not isinstance(chat, dict) or not isinstance(sender, dict):
        return None
    chat_id, user_id = chat.get("id"), sender.get("id")
    text, date = message.get("text"), message.get("date")
    if (chat.get("type") != "private" or sender.get("is_bot") is not False or
            type(chat_id) is not int or type(user_id) is not int or chat_id <= 0 or chat_id != user_id or
            type(date) is not int or not -5 <= now-date <= 60 or not isinstance(text, str)):
        return None
    if not hmac.compare_digest(text.encode(), ("/pair " + challenge).encode()):
        return None
    return chat_id, user_id


def normalize_token(token):
    if not isinstance(token, str):
        raise RuntimeError("Invalid bot token format. Paste the complete BotFather token: digits:letters.")
    token = token.strip()
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
        token = token[1:-1].strip()
    if not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,128}", token):
        raise RuntimeError("Invalid bot token format. Paste only the complete BotFather token (digits:letters), not the bot username or the whole message.")
    return token


def pair(token):
    token = normalize_token(token)
    context = ssl.create_default_context()

    def call(method, body=None):
        data = json.dumps(body or {}).encode()
        request = urllib.request.Request("https://api.telegram.org/bot" + token + "/" + method,
            data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, context=context, timeout=8) as response:
                raw = response.read(262145)
            if len(raw) > 262144:
                raise RuntimeError("Telegram response too large")
            result = json.loads(raw)
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            raise RuntimeError(f"Telegram API HTTP {code}; token is not printed") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, HTTPException):
            raise RuntimeError("Telegram HTTPS/network response failed; token is not printed") from None
        if result.get("ok") is not True:
            raise RuntimeError("Telegram API rejected request; token is not printed")
        return result["result"]

    bot = call("getMe")
    if call("getWebhookInfo").get("url"):
        raise RuntimeError("Bot already has a webhook; use a dedicated bot or remove its webhook intentionally")
    previous = call("getUpdates", {"offset": -1, "limit": 1, "timeout": 0, "allowed_updates": ["message"]})
    offset = previous[-1]["update_id"] + 1 if previous else 0
    challenge = secrets.token_hex(16)
    print(f"Open your bot @{bot['username']} in Telegram, press Start, then send this exact private message:")
    print("/pair " + challenge)
    print("Waiting up to 3 minutes. No PIN or password is sent to Telegram.")
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        updates = call("getUpdates", {"offset": offset, "limit": 10, "timeout": 0, "allowed_updates": ["message"]})
        for update in updates:
            offset = max(offset, update["update_id"] + 1)
            identity = match_pair(update.get("message"), challenge, int(time.time()))
            if identity:
                print(f"Paired private Chat ID {identity[0]} / User ID {identity[1]}.")
                return identity
        time.sleep(1)
    raise RuntimeError("Pairing expired; no identity accepted")
