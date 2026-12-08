"""Tests for the laptop-agent layer. No mpv, no network."""
import os, tempfile, time
import brain
from agent import Agent
from telegram_bridge import TelegramBridge

root = tempfile.mkdtemp()
msgs = []
ag = Agent("rules", None, root=root)
ag.notifiers = [msgs.append]
j = lambda out: "\n".join(out)

# rules
assert brain.rules("open chrome") == [("open_app", {"name": "chrome"})]
assert brain.rules("open https://example.com") == [("open_url", {"url": "https://example.com"})]
assert brain.rules("google python docs") == [("web_search", {"query": "python docs"})]
assert brain.rules("remind me in 10 minutes to drink water") == [("timer", {"seconds": 600, "label": "drink water"})]
assert brain.rules("note: buy milk") == [("note", {"text": "buy milk"})]
assert brain.rules("play /tmp/a.mp4") == [("load", {"target": "/tmp/a.mp4"})]
assert brain.rules("ls") == [("list_files", {"path": ""})]

# multitasking: a timer runs in the background while commands keep working
assert "Timer #1" in j(ag.handle("timer 1 sec to stretch"))
assert "Timer #2" in j(ag.handle("remind me in 10 minutes to drink water"))
assert "#2" in j(ag.handle("timers"))
assert "Cancelled timer #2" in j(ag.handle("cancel timer 2"))
time.sleep(1.6)
assert any("stretch" in m for m in msgs), msgs

# notes + file sandbox
ag.handle("note buy milk")
assert "buy milk" in j(ag.handle("show notes"))
assert "outside" in j(ag.handle("read ../../etc/passwd"))
if os.name != "nt":
    os.symlink("/etc", os.path.join(root, "link"))
    assert "outside" in j(ag.handle("read link/hostname"))

# no mpv running
assert "isn't running" in j(ag.handle("pause"))

# shell: off by default, console-only, confirm-first
assert "disabled" in j(ag.handle("run echo hi"))
ag2 = Agent("rules", None, root=root, allow_shell=True)
ag2.notifiers = []
assert "console" in j(ag2.handle("run echo hi", source="telegram"))
ag2.confirm = lambda p: False
assert "Cancelled" in j(ag2.handle("run echo hi"))
ag2.confirm = lambda p: True
assert "hi" in j(ag2.handle("run echo hi"))

# bad LLM output never crashes
assert "Unknown" in ag.execute("rm_rf", {})
assert "Refused" in ag.execute("open_url", {"url": "file:///etc/passwd"})
assert "Unknown app" in ag.execute("open_app", {"name": "../../bin/sh"})

# telegram: only the authorized chat id is accepted
sent = []
tb = TelegramBridge(ag, "TOKEN", 111)
tb.send = sent.append
assert tb.handle_update({"update_id": 1, "message": {"chat": {"id": 999}, "text": "pause"}}) is False
assert tb.handle_update({"update_id": 2, "message": {"chat": {"id": 111}, "text": "timers"}}) is True
time.sleep(0.5)
assert sent and "No active timers" in sent[0], sent
ag.shutdown()
print("agent tests passed")
