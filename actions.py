"""The ONLY things the agent may do to mpv. No raw commands, no shell, no `run`."""
import os, re
from mpv_ipc import MPVError


def _num(v, lo, hi, default=None):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def _safe_get(mpv, prop):
    try:
        return mpv.get(prop)
    except MPVError:
        return None


def state(mpv):
    return {"title": _safe_get(mpv, "media-title"), "position": _safe_get(mpv, "time-pos"),
            "duration": _safe_get(mpv, "duration"), "volume": _safe_get(mpv, "volume"),
            "paused": _safe_get(mpv, "pause"), "speed": _safe_get(mpv, "speed")}


def _valid_target(t):
    return isinstance(t, str) and (re.match(r"^https?://", t) or os.path.isfile(os.path.expanduser(t)))


def run(mpv, tool, args):
    a = args if isinstance(args, dict) else {}
    try:
        if tool == "pause":
            mpv.set("pause", True); return "Paused"
        if tool == "resume":
            mpv.set("pause", False); return "Playing"
        if tool == "toggle":
            mpv.command("cycle", "pause"); return "Toggled play/pause"
        if tool == "seek":
            s = _num(a.get("seconds"), -86400, 86400)
            if s is None: return "seek needs 'seconds'"
            mpv.command("seek", s, "absolute" if a.get("absolute") else "relative")
            return f"Seeked {'to' if a.get('absolute') else 'by'} {s:g}s"
        if tool == "volume":
            if a.get("level") is not None:
                v = _num(a["level"], 0, 130)
            else:
                d = _num(a.get("delta"), -130, 130)
                v = None if d is None else _num((_safe_get(mpv, "volume") or 0) + d, 0, 130)
            if v is None: return "volume needs 'level' or 'delta'"
            mpv.set("volume", v); return f"Volume {v:g}"
        if tool == "mute":
            mpv.set("mute", bool(a["on"])) if "on" in a else mpv.command("cycle", "mute")
            return "Mute updated"
        if tool == "speed":
            f = _num(a.get("factor"), 0.25, 4)
            if f is None and a.get("scale") is not None:
                f = _num((_safe_get(mpv, "speed") or 1) * float(a["scale"]), 0.25, 4)
            if f is None: return "speed needs 'factor' or 'scale'"
            mpv.set("speed", f); return f"Speed {f:g}x"
        if tool == "load":
            t = os.path.expanduser(str(a.get("target", "")))
            if not _valid_target(t): return f"Refused: '{t}' is not an existing file or http(s) URL"
            mpv.command("loadfile", t, "append-play" if a.get("append") else "replace")
            return f"{'Queued' if a.get('append') else 'Loading'} {t}"
        if tool == "next":
            mpv.command("playlist-next"); return "Next"
        if tool == "prev":
            mpv.command("playlist-prev"); return "Previous"
        if tool == "fullscreen":
            mpv.set("fullscreen", bool(a["on"])) if "on" in a else mpv.command("cycle", "fullscreen")
            return "Fullscreen updated"
        if tool == "subtitles":
            if a.get("cycle"): mpv.command("cycle", "sub")
            else: mpv.set("sid", "auto" if a.get("on", True) else "no")
            return "Subtitles updated"
        if tool == "audio_track":
            mpv.command("cycle", "audio"); return "Audio track switched"
        if tool == "screenshot":
            mpv.command("screenshot"); return "Screenshot saved"
        if tool == "status":
            s = state(mpv)
            return (f"{s['title']} | {s['position'] or 0:.0f}/{s['duration'] or 0:.0f}s | "
                    f"vol {s['volume']} | {'paused' if s['paused'] else 'playing'} | {s['speed']}x")
        return f"Unknown tool '{tool}' ignored"
    except MPVError as e:
        return f"mpv said: {e}"
    except (ValueError, TypeError, KeyError) as e:
        return f"Bad arguments for '{tool}': {e}"


MPV_TOOLS = {"pause", "resume", "toggle", "seek", "volume", "mute", "speed", "load", "next", "prev",
             "fullscreen", "subtitles", "audio_track", "screenshot", "status"}
