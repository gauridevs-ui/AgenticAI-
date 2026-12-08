"""One-click setup:  python setup_env.py   (the VS Code task 'Setup' runs this)."""
import os, shutil, subprocess, sys, venv
from pathlib import Path

here = Path(__file__).parent
vdir = here / ".venv"
try:
    if not vdir.exists():
        print("Creating .venv ...")
        venv.create(vdir, with_pip=True)
    py = vdir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.check_call([str(py), "-m", "pip", "install", "-q", "-r", str(here / "requirements.txt")])
    print("Python environment ready (.venv)")
except Exception as e:
    print(f"[warn] venv/pip step failed: {e}\n  The agent only needs the standard library, so you can still run: python cli.py"
          "\n  (Debian/Ubuntu: sudo apt install python3-venv)")

if not (here / ".env").exists():
    shutil.copy(here / ".env.example", here / ".env")
    print("Created .env  (add keys there only if you want Claude/Telegram)")

if shutil.which("mpv"):
    print("mpv found")
else:
    hint = {"nt": "winget install mpv", "darwin": "brew install mpv"}.get(os.name if os.name == "nt" else sys.platform, "sudo apt install mpv")
    print(f"[warn] mpv not found. Install it:  {hint}   (media commands need it; laptop tools work without it)")
print("\nDone. Press F5 in VS Code and choose 'Agent (offline)'.")
