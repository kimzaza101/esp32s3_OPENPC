"""Fetch exact USB build inputs. Never opens a device or generates security keys."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPENDENCIES = (
    ("arduino-lib-builder-modern", "espressif/esp32-arduino-lib-builder", "2fb1cc310ca5e83de4f32b034b18c489f7b04c8d"),
    ("tinyusb-modern", "hathach/tinyusb", "26adc208a2bf6a6b3e582c1d72867008f1fbb3b1"),
)


def bootstrap():
    base = ROOT / ".local/deps"
    base.mkdir(parents=True, exist_ok=True)
    for name, repository, revision in DEPENDENCIES:
        path = base / name
        if not path.exists():
            subprocess.run(["git", "clone", "--no-checkout", "--filter=blob:none",
                            f"https://github.com/{repository}.git", str(path)], check=True)
            subprocess.run(["git", "-C", str(path), "checkout", "--detach", revision], check=True)
        head = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(path), "status", "--porcelain"], text=True).strip()
        if head != revision or dirty:
            raise SystemExit(f"Dependency differs from pinned, clean source: {name}")
        print(f"Verified {name} {revision[:12]}")


if __name__ == "__main__":
    bootstrap()
