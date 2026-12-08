"""Minimal mpv JSON IPC client (Unix socket + Windows named pipe). Stdlib only."""
import itertools, json, os, socket, subprocess, time


class MPVError(Exception):
    pass


class MPV:
    def __init__(self, path=None):
        self.path = path or (r"\\.\pipe\mpv-copilot" if os.name == "nt" else "/tmp/mpv-copilot.sock")
        self.proc = None
        self._ids = itertools.count(1)
        self._send = self._recv = None

    def start(self, files=(), extra=()):
        cmd = ["mpv", "--idle=yes", "--force-window=yes",
               f"--input-ipc-server={self.path}", *extra, *files]
        try:
            self.proc = subprocess.Popen(cmd)
        except FileNotFoundError:
            raise MPVError("mpv not found. Install it first (apt install mpv / brew install mpv / winget install mpv)")
        self.connect()

    def connect(self, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if os.name == "nt":
                    f = open(self.path, "r+b", buffering=0)
                    self._send, self._recv = f.write, f.readline
                else:
                    s = socket.socket(socket.AF_UNIX)
                    try:
                        s.connect(self.path)
                    except OSError:
                        s.close()
                        raise
                    r = s.makefile("rb")
                    self._send, self._recv = s.sendall, r.readline
                return
            except OSError:
                time.sleep(0.2)
        raise MPVError(f"could not connect to mpv at {self.path}")

    def command(self, *args):
        rid = next(self._ids)
        try:
            self._send((json.dumps({"command": list(args), "request_id": rid}) + "\n").encode())
        except OSError:
            raise MPVError("mpv closed the connection")
        while True:
            try:
                line = self._recv()
            except OSError:
                raise MPVError("mpv closed the connection")
            if not line:
                raise MPVError("mpv closed the connection")
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("request_id") == rid:  # skip async events
                if msg.get("error") != "success":
                    raise MPVError(msg.get("error", "unknown error"))
                return msg.get("data")

    def get(self, prop):
        return self.command("get_property", prop)

    def set(self, prop, value):
        return self.command("set_property", prop, value)

    def close(self):
        try:
            self.command("quit")
        except Exception:
            pass
        if self.proc:
            try:
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.terminate()
