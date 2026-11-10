"""Run actual core/controller C++ with mocked hardware; not a hardware test."""
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / ".local/tests"
out.mkdir(parents=True, exist_ok=True)
compiler = shutil.which("g++")
prefix = [compiler] if compiler else [sys.executable, "-m", "ziglang", "c++"]
exe = out / ("core-tests-" + uuid.uuid4().hex[:8] + (".exe" if sys.platform == "win32" else ""))
subprocess.run(prefix + ["-std=c++17", "-Itests/stubs", "-Iinclude", "src/core.cpp",
    "src/login_manager.cpp", "tests/core_test.cpp", "-o", str(exe)], cwd=ROOT, check=True)
for scenario in ("core", "wrong-nonce", "stale", "session-change", "usb-reconnect", "cancel",
                 "storage-failure", "reboot-latch", "success", "timeout-latch"):
    subprocess.run([str(exe), scenario], check=True, cwd=ROOT)
