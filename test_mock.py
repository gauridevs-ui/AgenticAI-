"""Runs without mpv: a fake IPC server checks the client, rules and safety checks."""
import json, os, socket, tempfile, threading
import actions, brain
from mpv_ipc import MPV

PATH = os.path.join(tempfile.mkdtemp(), "mock.sock")
props, log = {"volume": 50.0, "pause": False, "speed": 1.0}, []


def server():
    s = socket.socket(socket.AF_UNIX); s.bind(PATH); s.listen(1)
    c, _ = s.accept(); f = c.makefile("rb")
    for line in f:
        m = json.loads(line); cmd = m["command"]; log.append(cmd)
        c.sendall(b'{"event":"tick"}\n')  # async event must be skipped
        data = None
        if cmd[0] == "get_property": data = props.get(cmd[1])
        if cmd[0] == "set_property": props[cmd[1]] = cmd[2]
        c.sendall((json.dumps({"error": "success", "data": data, "request_id": m["request_id"]}) + "\n").encode())

threading.Thread(target=server, daemon=True).start()
mpv = MPV(PATH); mpv.connect()

assert brain.rules("pause") == [("pause", {})]
assert brain.rules("set volume to 80") == [("volume", {"level": 80})]
assert brain.rules("rewind 2 min") == [("seek", {"seconds": -120})]
assert brain.rules("go to 1:30") == [("seek", {"seconds": 90, "absolute": True})]
assert brain.rules("play /etc/hosts") == [("load", {"target": "/etc/hosts"})]

actions.run(mpv, "volume", {"delta": 100}); assert props["volume"] == 130  # clamped
actions.run(mpv, "speed", {"factor": 99}); assert props["speed"] == 4      # clamped
assert "Refused" in actions.run(mpv, "load", {"target": "/nope/missing.mp4"})
assert "Unknown" in actions.run(mpv, "run", {"cmd": "rm -rf /"})            # no raw commands
assert not any(c[0] in ("run", "subprocess") for c in log)
print("all tests passed")

assert brain.rules("volume up 20") == [("volume", {"delta": 20})]
assert brain.rules("turn the volume down") == [("volume", {"delta": -10})]
assert brain.rules("speed up") == [("speed", {"scale": 1.25})]
assert "Bad arguments" in actions.run(mpv, "speed", {"scale": "abc"})
assert "needs" in actions.run(mpv, "seek", ["oops"])                      # non-dict args
assert brain.plan("pause", "anthropic", {})[0] == [("pause", {})]         # no API key -> offline fallback
print("extra tests passed")
