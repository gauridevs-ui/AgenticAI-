"""Laptop tools. Every tool is an allowlisted function; files stay inside the agent's root folder."""
import datetime, os, platform, shutil, subprocess, sys, time, webbrowser
from pathlib import Path
from urllib.parse import quote_plus

OS = "nt" if os.name == "nt" else ("darwin" if sys.platform == "darwin" else "linux")

APPS = {
    "chrome": {"nt": ["chrome"], "darwin": ["Google Chrome"], "linux": ["google-chrome", "chromium", "chromium-browser"]},
    "firefox": {"nt": ["firefox"], "darwin": ["Firefox"], "linux": ["firefox"]},
    "vscode": {"nt": ["code"], "darwin": ["Visual Studio Code"], "linux": ["code"]},
    "notepad": {"nt": ["notepad"], "darwin": ["TextEdit"], "linux": ["gedit", "kate", "mousepad"]},
    "calculator": {"nt": ["calc"], "darwin": ["Calculator"], "linux": ["gnome-calculator", "kcalc"]},
    "files": {"nt": ["explorer"], "darwin": ["Finder"], "linux": ["nautilus", "dolphin", "thunar"]},
    "spotify": {"nt": ["spotify"], "darwin": ["Spotify"], "linux": ["spotify"]},
}

TOOLS = {"open_app", "open_url", "web_search", "timer", "timers", "cancel_timer", "note", "notes",
         "list_files", "read_file", "system_info", "system_volume", "shell"}


def _num(v, lo, hi):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return None


def safe_path(root, rel):
    """Resolve rel inside root; symlinks and '..' that escape root are rejected."""
    root = Path(root).resolve()
    p = (root / (rel or ".")).resolve()
    if p != root and root not in p.parents:
        raise ValueError("path is outside the agent folder")
    return p


def _open_app(name):
    spec = APPS.get(str(name).lower().strip())
    if not spec:
        return f"Unknown app '{name}'. Allowed: {', '.join(APPS)}"
    cands = spec[OS]
    if OS == "nt":
        subprocess.Popen(["cmd", "/c", "start", "", cands[0]])
    elif OS == "darwin":
        subprocess.Popen(["open", "-a", cands[0]])
    else:
        exe = next((c for c in cands if shutil.which(c)), None)
        if not exe:
            return f"None of {cands} is installed"
        subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return f"Opening {name}"


def _sys_volume(a):
    if OS == "nt":
        return "System volume isn't supported on Windows here; use the mpv 'volume' command"
    try:
        if "mute" in a:
            m = bool(a["mute"])
            if OS == "darwin":
                subprocess.run(["osascript", "-e", f"set volume output muted {'true' if m else 'false'}"], check=True)
            else:
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if m else "0"], check=True)
            return "System mute updated"
        level, delta = _num(a.get("level"), 0, 100), _num(a.get("delta"), -100, 100)
        if level is None and delta is None:
            return "system_volume needs 'level', 'delta' or 'mute'"
        if OS == "darwin":
            if level is None:
                cur = int(subprocess.check_output(["osascript", "-e", "output volume of (get volume settings)"]).strip())
                level = max(0, min(100, cur + delta))
            subprocess.run(["osascript", "-e", f"set volume output volume {int(level)}"], check=True)
        else:
            arg = f"{int(level)}%" if level is not None else f"{'+' if delta >= 0 else '-'}{int(abs(delta))}%"
            subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", arg], check=True)
        return "System volume updated"
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        return f"System volume failed: {e}"


def _info(root):
    lines = [platform.platform(), f"CPU cores: {os.cpu_count()}", time.strftime("Time: %Y-%m-%d %H:%M")]
    lines.append(f"Disk free: {shutil.disk_usage(root).free / 1e9:.1f} GB")
    if hasattr(os, "getloadavg"):
        lines.append("Load avg: " + ", ".join(f"{x:.2f}" for x in os.getloadavg()))
    try:
        import psutil
        b = psutil.sensors_battery()
        if b:
            lines.append(f"Battery: {b.percent:.0f}%{' (charging)' if b.power_plugged else ''}")
        lines.append(f"RAM used: {psutil.virtual_memory().percent:.0f}%")
    except ImportError:
        pass
    return " | ".join(lines)


def run(agent, tool, a, source="console"):
    a = a if isinstance(a, dict) else {}
    try:
        if tool == "open_app":
            return _open_app(a.get("name", ""))
        if tool == "open_url":
            u = str(a.get("url", ""))
            if not u.startswith(("http://", "https://")):
                return "Refused: only http(s) URLs"
            webbrowser.open(u); return f"Opening {u}"
        if tool == "web_search":
            q = str(a.get("query", "")).strip()
            if not q: return "web_search needs 'query'"
            webbrowser.open("https://www.google.com/search?q=" + quote_plus(q)); return f"Searching: {q}"
        if tool == "timer":
            s = _num(a.get("seconds"), 1, 86400)
            if s is None: return "timer needs 'seconds'"
            return agent.add_timer(s, str(a.get("label") or "timer")[:80])
        if tool == "timers":
            return agent.list_timers()
        if tool == "cancel_timer":
            return agent.cancel_timer(a.get("id"))
        if tool == "note":
            text = str(a.get("text", "")).strip()
            if not text: return "note needs 'text'"
            with open(safe_path(agent.root, "notes.md"), "a", encoding="utf-8") as f:
                f.write(f"- {datetime.datetime.now():%Y-%m-%d %H:%M}  {text}\n")
            return "Note saved"
        if tool == "notes":
            p = safe_path(agent.root, "notes.md")
            return p.read_text(encoding="utf-8")[-2000:] if p.exists() else "No notes yet"
        if tool == "list_files":
            p = safe_path(agent.root, a.get("path"))
            items = sorted(p.iterdir())[:60]
            return "\n".join(f"{'[dir] ' if i.is_dir() else ''}{i.name}" for i in items) or "(empty)"
        if tool == "read_file":
            p = safe_path(agent.root, a.get("path"))
            if not p.is_file(): return "Not a file"
            return p.read_text(encoding="utf-8", errors="replace")[:4000]
        if tool == "system_info":
            return _info(agent.root)
        if tool == "system_volume":
            return _sys_volume(a)
        if tool == "shell":
            if not agent.allow_shell: return "Shell is disabled. Start the agent with --allow-shell to enable it"
            if source != "console": return "Shell only runs from the local console, never from remote chat"
            cmd = str(a.get("command", "")).strip()
            if not cmd: return "shell needs 'command'"
            if not agent.confirm(f"Run `{cmd}` ? [y/N] "): return "Cancelled"
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30, cwd=str(agent.root))
            return ((r.stdout + r.stderr).strip() or f"(exit {r.returncode})")[-1500:]
        return f"Unknown tool '{tool}' ignored"
    except subprocess.TimeoutExpired:
        return "Command timed out (30s)"
    except (ValueError, TypeError, OSError, subprocess.SubprocessError) as e:
        return f"{tool} failed: {e}"
