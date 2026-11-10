"""Reject accidental secret/runtime artifacts in Git's index. No matched content is printed."""
from pathlib import Path
import re
import subprocess

files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
errors = []
for name in filter(None, files):
    path = Path(name)
    if name.startswith((".local/", ".venv/", ".venv-idf/", ".pio/")) or path.suffix in (".pem", ".key", ".pfx", ".bin", ".elf"):
        errors.append(name + ": forbidden artifact")
        continue
    data = subprocess.check_output(["git", "show", ":" + name])
    patterns = [rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
                rb"[0-9]{8,15}:[A-Za-z0-9_-]{30,}",
                rb'"(?:wifi_password|telegram_token|credential)"\s*:\s*"(?!<)[^"\r\n]+"']
    if any(re.search(pattern, data) for pattern in patterns):
        errors.append(name + ": potential secret; inspect locally")
if errors:
    raise SystemExit("\n".join(errors))
print(f"Git index artifact/secret checks passed ({len(list(filter(None, files)))} files).")
