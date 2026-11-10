"""Read numeric diagnostic telemetry; never sends keyboard reports or prints other UART data."""
import argparse
import json
from pathlib import Path
import time
import serial
from serial.tools import list_ports

FIELDS = {"seq", "uptime_ms", "hid_ready", "led_known", "num_lock", "caps_lock", "led_reports", "free_heap"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", help="Explicit port; otherwise wait for native Espressif CDC")
    parser.add_argument("--seconds", type=int, default=8)
    parser.add_argument("--wait-seconds", type=int, default=0)
    parser.add_argument("--require-hid", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 30 or not 0 <= args.wait_seconds <= 60:
        parser.error("seconds must be 1..30 and wait-seconds 0..60")
    deadline = time.monotonic() + args.wait_seconds
    port = None
    while True:
        candidates = [p for p in list_ports.comports() if p.device == args.port] if args.port else [
            p for p in list_ports.comports() if p.vid == 0x303A]
        if len(candidates) == 1:
            port = candidates[0]
            break
        if len(candidates) > 1:
            parser.error("Multiple native devices; specify --port")
        if time.monotonic() >= deadline:
            raise SystemExit("No diagnostic port found. Connect the single cable to native USB.")
        time.sleep(0.5)
    samples = []
    with serial.Serial(port=None, baudrate=115200, timeout=0.5) as connection:
        connection.dtr = port.vid == 0x303A
        # Arduino ESP32 2.0.17 USBCDC marks connected only when both DTR and RTS are set.
        # Keep both deasserted on CH343: those pins drive the board's reset/boot circuit.
        connection.rts = port.vid == 0x303A
        connection.port = port.device
        connection.open()
        deadline = time.monotonic() + args.seconds
        while time.monotonic() < deadline:
            line = connection.readline().decode("ascii", errors="ignore").strip()
            if not line.startswith("DIAG_STATUS "):
                continue
            values = dict(item.split("=", 1) for item in line.split()[1:] if "=" in item)
            if values.get("key_output") != "disabled" or not all(values.get(key, "").isdigit() for key in FIELDS):
                continue
            samples.append({key: int(values[key]) for key in sorted(FIELDS)})
    if not samples:
        raise SystemExit("No valid diagnostic telemetry; no USB result claimed.")
    result = {"schema": 1, "port": port.device, "transport": "native_cdc" if port.vid == 0x303A else "uart_bridge",
              "key_output": "disabled", "sample_count": len(samples), "last": samples[-1]}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if args.require_hid and samples[-1]["hid_ready"] != 1:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
