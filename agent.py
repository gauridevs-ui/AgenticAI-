"""Agent core: one brain, many tools, many tasks at once (console + timers + Telegram)."""
import os, subprocess, shutil, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import actions, brain, system_tools
from mpv_ipc import MPV, MPVError


def desktop_notify(text):
    text = text.replace('"', "'").replace("\\", "")[:200]
    try:
        if system_tools.OS == "darwin":
            subprocess.Popen(["osascript", "-e", f'display notification "{text}" with title "Agent"'])
        elif system_tools.OS == "linux" and shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "Agent", text])
    except OSError:
        pass


class Agent:
    def __init__(self, backend="rules", mpv=None, owns_mpv=True, allow_shell=False, root=None, ipc_path=None):
        self.backend, self.mpv, self.owns_mpv, self.ipc_path = backend, mpv, owns_mpv, ipc_path
        self.allow_shell = allow_shell
        self.root = Path(root or os.environ.get("AGENT_HOME") or Path.home() / "AgentFiles").expanduser()
        self.root.mkdir(parents=True, exist_ok=True)
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.timers, self._tid = {}, 0
        self._lock, self._mpv_lock = threading.Lock(), threading.Lock()
        self.confirm = lambda prompt: input(prompt).strip().lower() == "y"
        self.notifiers = [lambda m: print(f"\n🔔 {m}"), desktop_notify]
        self.telegram = None

    # ---- notifications / remote ----
    def notify(self, text):
        for fn in list(self.notifiers):
            try:
                fn(text)
            except Exception:
                pass

    def start_telegram(self, token, chat_id):
        from telegram_bridge import TelegramBridge
        self.telegram = TelegramBridge(self, token, chat_id)
        self.notifiers.append(self.telegram.send)
        self.telegram.start()

    # ---- timers (background tasks) ----
    def add_timer(self, secs, label):
        with self._lock:
            self._tid += 1
            tid = self._tid
            t = threading.Timer(secs, self._fire, args=(tid,))
            t.daemon = True
            self.timers[tid] = (t, label, time.time() + secs)
        t.start()
        return f"Timer #{tid} '{label}' set for {int(secs // 60)}m {int(secs % 60)}s"

    def _fire(self, tid):
        with self._lock:
            item = self.timers.pop(tid, None)
        if item:
            self.notify(f"Timer #{tid} done: {item[1]}")

    def list_timers(self):
        with self._lock:
            rows = [f"#{i} '{l}' in {max(0, int(d - time.time()))}s" for i, (_, l, d) in sorted(self.timers.items())]
        return "\n".join(rows) or "No active timers"

    def cancel_timer(self, tid=None):
        with self._lock:
            if tid is None and self.timers:
                tid = max(self.timers)
            item = self.timers.pop(int(tid), None) if tid is not None else None
        if not item:
            return "No such timer"
        item[0].cancel()
        return f"Cancelled timer #{tid}"

    # ---- mpv access (the IPC client is not thread-safe, hence the lock) ----
    def _mpv_call(self, tool, args):
        with self._mpv_lock:
            if self.mpv is None:
                if tool != "load":
                    return "mpv isn't running. Say: play <file>"
                try:
                    self.mpv = MPV(self.ipc_path)
                    self.mpv.start([])
                    self.owns_mpv = True
                except MPVError as e:
                    self.mpv = None
                    return f"Error: {e}"
            res = actions.run(self.mpv, tool, args)
            if "closed the connection" in res:
                self.mpv = None  # window was closed; next 'play' starts a new one
            return res

    def _state(self):
        with self._mpv_lock:
            return actions.state(self.mpv) if self.mpv else {}

    # ---- main entry: same path for console and Telegram ----
    def execute(self, tool, args, source="console"):
        if tool in actions.MPV_TOOLS:
            return self._mpv_call(tool, args)
        if tool in system_tools.TOOLS:
            return system_tools.run(self, tool, args, source)
        return f"Unknown tool '{tool}' ignored"

    def handle(self, text, source="console"):
        calls, say = brain.plan(text, self.backend, self._state())
        out = [self.execute(t, a, source) for t, a in calls]
        if say:
            out.append(say)
        return out or ["(nothing to do)"]

    def shutdown(self):
        with self._lock:
            for t, _, _ in self.timers.values():
                t.cancel()
            self.timers.clear()
        if self.telegram:
            self.telegram.stop()
        if self.mpv and self.owns_mpv:
            self.mpv.close()
        self.pool.shutdown(wait=False)
