"""Control the laptop agent from your phone through a private Telegram bot (stdlib only).
Only messages from TELEGRAM_CHAT_ID are accepted; everything else is ignored."""
import json, threading, time, urllib.request


class TelegramBridge(threading.Thread):
    def __init__(self, agent, token, chat_id):
        super().__init__(daemon=True)
        self.agent, self.token, self.chat_id = agent, token, int(chat_id)
        self._stop_evt = threading.Event()

    def api(self, method, **params):
        req = urllib.request.Request(f"https://api.telegram.org/bot{self.token}/{method}",
                                     json.dumps(params).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.load(r)

    def send(self, text):
        self.api("sendMessage", chat_id=self.chat_id, text=str(text)[:4000])

    def stop(self):
        self._stop_evt.set()

    def _answer(self, text):
        try:
            self.send("\n".join(self.agent.handle(text, source="telegram")))
        except Exception as e:
            print(f"[telegram reply failed: {e}]")

    def handle_update(self, u):
        msg = u.get("message") or {}
        cid = (msg.get("chat") or {}).get("id")
        if cid != self.chat_id:
            print(f"[telegram] ignored message from chat id {cid} (set TELEGRAM_CHAT_ID to authorize)")
            return False
        if msg.get("text"):
            self.agent.pool.submit(self._answer, msg["text"])
            return True
        return False

    def run(self):
        offset = None
        while not self._stop_evt.is_set():
            try:
                params = {"timeout": 25}
                if offset is not None:
                    params["offset"] = offset
                for u in self.api("getUpdates", **params).get("result", []):
                    offset = u["update_id"] + 1
                    self.handle_update(u)
            except Exception as e:
                print(f"[telegram] {e}; retrying in 5s")
                self._stop_evt.wait(5)
