"""Send config over local COM/UART during the boot window; never echoes input."""
import argparse
import json
from pathlib import Path
import time
import serial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--file", type=Path)
    parser.add_argument("--reset-attempt", action="store_true", help="Only after inspecting actual Windows state")
    args = parser.parse_args()
    if bool(args.file) == args.reset_attempt:
        parser.error("Choose exactly one of --file or --reset-attempt")
    payload = b"RESET_ATTEMPT"
    if args.file:
        data = json.loads(args.file.read_text(encoding="utf-8-sig"))
        payload = json.dumps(data, separators=(",", ":"), ensure_ascii=True).encode()
        if len(payload) > 12288:
            parser.error("Bundle too large")
    with serial.Serial(port=None, baudrate=115200, timeout=0.5, write_timeout=5) as uart:
        uart.dtr = False
        uart.rts = False
        uart.port = args.port
        uart.open()
        print("Reset the ESP32 now to open its 30-second UART provisioning window.")
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            line = uart.readline()
            if b"UART provisioning:" in line:
                uart.write(payload + b"\n")
                uart.flush()
            elif b"PROVISION_OK_REBOOT" in line or b"ATTEMPT_RESET_OK" in line:
                print("Local provisioning succeeded. Reset board and close the COM connection.")
                return
            elif line.startswith(b"ERROR_"):
                raise SystemExit(line.decode("ascii", errors="replace").strip())
        raise SystemExit("No acknowledgement; no success claimed")


if __name__ == "__main__":
    main()
