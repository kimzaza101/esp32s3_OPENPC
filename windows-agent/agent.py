"""HTTPS console evidence agent. No credential handling and no secure-desktop UI claims."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes as W
import hmac
import json
from pathlib import Path
import re
import ssl
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOOT_ID = str(uuid.uuid4())  # Process instance, deliberately changes on agent restart too.
NONCE = re.compile(r"^[0-9a-f]{32}$")


def classify(*, user: str, sid: str | None, flags: int | None, active: bool,
             target_sid: str) -> str:
    if not active or flags not in (0, 1):
        return "unknown"
    if not user:
        return "logged_out" if flags == 0 else "unknown"
    if not sid:
        return "unknown"
    if sid != target_sid:
        return "other_user"
    return "locked_target" if flags == 0 else "unlocked_target"


class WindowsProbe:
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("Windows only")
        self.wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        self.wts.WTSQuerySessionInformationW.argtypes = [W.HANDLE, W.DWORD, ctypes.c_int,
                                                       ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(W.DWORD)]
        self.wts.WTSQuerySessionInformationW.restype = W.BOOL
        self.wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
        self.kernel.WTSGetActiveConsoleSessionId.restype = W.DWORD
        self.kernel.LocalFree.argtypes = [W.HLOCAL]
        self.kernel.LocalFree.restype = W.HLOCAL
        self.advapi.LookupAccountNameW.argtypes = [W.LPCWSTR, W.LPCWSTR, ctypes.c_void_p,
            ctypes.POINTER(W.DWORD), W.LPWSTR, ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD)]
        self.advapi.LookupAccountNameW.restype = W.BOOL
        self.advapi.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(W.LPWSTR)]
        self.advapi.ConvertSidToStringSidW.restype = W.BOOL
        self.kernel.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]
        self.kernel.CreateToolhelp32Snapshot.restype = W.HANDLE
        self.kernel.ProcessIdToSessionId.argtypes = [W.DWORD, ctypes.POINTER(W.DWORD)]
        self.kernel.ProcessIdToSessionId.restype = W.BOOL
        self.kernel.CloseHandle.argtypes = [W.HANDLE]

    def query(self, session: int, info_class: int, decoder):
        ptr, size = ctypes.c_void_p(), W.DWORD()
        if not self.wts.WTSQuerySessionInformationW(None, session, info_class, ctypes.byref(ptr), ctypes.byref(size)):
            raise OSError("WTS query unavailable")
        try:
            return decoder(ptr, size.value)
        finally:
            self.wts.WTSFreeMemory(ptr)

    def account_sid(self, account: str) -> str | None:
        size, domain_size, use = W.DWORD(), W.DWORD(), W.DWORD()
        self.advapi.LookupAccountNameW(None, account, None, ctypes.byref(size), None,
                                     ctypes.byref(domain_size), ctypes.byref(use))
        if not 0 < size.value < 4096 or domain_size.value > 4096:
            return None
        sid = ctypes.create_string_buffer(size.value)
        domain = ctypes.create_unicode_buffer(max(1, domain_size.value))
        if not self.advapi.LookupAccountNameW(None, account, sid, ctypes.byref(size), domain,
                                            ctypes.byref(domain_size), ctypes.byref(use)):
            return None
        result = W.LPWSTR()
        if not self.advapi.ConvertSidToStringSidW(sid, ctypes.byref(result)):
            return None
        try:
            return result.value
        finally:
            self.kernel.LocalFree(ctypes.cast(result, W.HLOCAL))

    def explorer_present(self, session_id: int) -> bool:
        # Shell process presence is supporting evidence, not proof that the desktop is rendered.
        class ProcessEntry(ctypes.Structure):
            _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ProcessID", W.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", W.DWORD),
                        ("cntThreads", W.DWORD), ("th32ParentProcessID", W.DWORD),
                        ("pcPriClassBase", W.LONG), ("dwFlags", W.DWORD), ("szExeFile", W.WCHAR * 260)]
        self.kernel.Process32FirstW.argtypes = [W.HANDLE, ctypes.POINTER(ProcessEntry)]
        self.kernel.Process32NextW.argtypes = [W.HANDLE, ctypes.POINTER(ProcessEntry)]
        snap = self.kernel.CreateToolhelp32Snapshot(2, 0)
        if snap == ctypes.c_void_p(-1).value:
            return False
        entry = ProcessEntry()
        entry.dwSize = ctypes.sizeof(entry)
        try:
            more = self.kernel.Process32FirstW(snap, ctypes.byref(entry))
            while more:
                session = W.DWORD()
                if entry.szExeFile.lower() == "explorer.exe" and self.kernel.ProcessIdToSessionId(
                        entry.th32ProcessID, ctypes.byref(session)) and session.value == session_id:
                    return True
                more = self.kernel.Process32NextW(snap, ctypes.byref(entry))
        finally:
            self.kernel.CloseHandle(snap)
        return False

    def snapshot(self, target_sid: str) -> dict:
        session = self.kernel.WTSGetActiveConsoleSessionId()
        result = {"session_id": session, "session_state": "unknown", "shell_present": False}
        if session == 0xFFFFFFFF:
            return result

        class Level1(ctypes.Structure):
            _fields_ = [("SessionId", W.ULONG), ("SessionState", ctypes.c_int),
                        ("SessionFlags", W.LONG), ("WinStationName", W.WCHAR * 33),
                        ("UserName", W.WCHAR * 21), ("DomainName", W.WCHAR * 18),
                        ("LogonTime", ctypes.c_longlong), ("ConnectTime", ctypes.c_longlong),
                        ("DisconnectTime", ctypes.c_longlong), ("LastInputTime", ctypes.c_longlong),
                        ("CurrentTime", ctypes.c_longlong), ("IncomingBytes", W.DWORD),
                        ("OutgoingBytes", W.DWORD), ("IncomingFrames", W.DWORD),
                        ("OutgoingFrames", W.DWORD), ("IncomingCompressedBytes", W.DWORD),
                        ("OutgoingCompressedBytes", W.DWORD)]

        class Data(ctypes.Union):
            _fields_ = [("level1", Level1)]

        class Info(ctypes.Structure):
            _fields_ = [("Level", W.DWORD), ("Data", Data)]

        def decode_info(ptr, size):
            if size < ctypes.sizeof(Info):
                raise ValueError("Truncated WTSINFOEX")
            value = ctypes.cast(ptr, ctypes.POINTER(Info)).contents
            if value.Level != 1 or value.Data.level1.SessionId != session:
                raise ValueError("Unexpected WTSINFOEX")
            return value.Data.level1.SessionFlags, value.Data.level1.SessionState

        try:
            flags, state = self.query(session, 25, decode_info)  # WTSSessionInfoEx
            user = self.query(session, 5, lambda p, n: ctypes.wstring_at(p) if n >= 2 else "")
            domain = self.query(session, 7, lambda p, n: ctypes.wstring_at(p) if n >= 2 else "")
            sid = self.account_sid(f"{domain}\\{user}" if domain else user) if user else None
            result["session_state"] = classify(user=user, sid=sid, flags=flags, active=state == 0,
                                               target_sid=target_sid)
            if result["session_state"] == "unlocked_target":
                result["shell_present"] = self.explorer_present(session)
        except (OSError, ValueError):
            pass  # Fail closed; never manufacture a locked/unlocked result.
        return result


class EvidenceSource:
    def __init__(self, target_sid, probe):
        self.target_sid, self.probe = target_sid, probe
        self.lock = threading.Lock()
        self.previous = None
        self.epoch = str(uuid.uuid4())

    def status(self, nonce):
        with self.lock:
            evidence = self.probe.snapshot(self.target_sid)
            identity = (evidence["session_id"], evidence["session_state"])
            if identity != self.previous:
                self.epoch, self.previous = str(uuid.uuid4()), identity
            return {"schema": 1, "nonce": nonce, "boot_id": BOOT_ID, "epoch": self.epoch,
                    "target_sid": self.target_sid, "input_ready": False,
                    "input_ready_reason": "secure_desktop_field_focus_not_observed", **evidence}


def create_server(config: dict, source: EvidenceSource):
    key = config["agent_key"]
    if not re.fullmatch(r"[0-9a-f]{64}", key) or not re.fullmatch(r"S-1-[0-9-]+", config["target_sid"]):
        raise ValueError("Invalid agent key or SID")

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, *_):
            pass  # Request headers and authorization tokens never reach logs.

        def do_POST(self):
            if self.path != "/v1/status":
                self.send_error(404)
                return
            auth = self.headers.get("Authorization", "")
            if not hmac.compare_digest(auth.encode(), ("Bearer " + key).encode()):
                self.send_error(401)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 256 or self.headers.get("Transfer-Encoding"):
                    raise ValueError()
                request = json.loads(self.rfile.read(size))
                nonce = request["nonce"]
                if not isinstance(nonce, str) or not NONCE.fullmatch(nonce):
                    raise ValueError()
            except (ValueError, KeyError, TypeError):
                self.send_error(400)
                return
            payload = json.dumps(source.status(nonce), separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 4
        slots = threading.BoundedSemaphore(4)

        def get_request(self):
            sock, address = super().get_request()
            sock.settimeout(3)
            try:
                return self.tls.wrap_socket(sock, server_side=True), address
            except Exception:
                sock.close()
                raise

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                self.shutdown_request(request)
                return
            try:
                super().process_request(request, client_address)
            except Exception:
                self.slots.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

        def handle_error(self, *_):
            pass

    server = Server((config["bind"], int(config["port"])), Handler)
    server.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.tls.minimum_version = ssl.TLSVersion.TLSv1_2
    server.tls.load_cert_chain(config["certificate"], config["private_key"])
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path)
    parser.add_argument("--probe", metavar="TARGET_SID", help="Read-only local evidence; starts no server")
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(WindowsProbe().snapshot(args.probe), indent=2))
        return
    if args.config is None:
        parser.error("--config required")
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    source = EvidenceSource(config["target_sid"], WindowsProbe())
    server = create_server(config, source)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
