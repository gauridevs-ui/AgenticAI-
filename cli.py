"""mpv-copilot laptop agent.  python cli.py [files] [--backend rules|ollama|anthropic] [--telegram] [--allow-shell]"""
import argparse, os
from pathlib import Path

from agent import Agent
from mpv_ipc import MPV, MPVError


def load_env():
    p = Path(__file__).with_name(".env")
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                v = v.strip().strip("\"'")
                if v:
                    os.environ.setdefault(k.strip(), v)


def main():
    load_env()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="*", help="media to play right away (optional)")
    p.add_argument("--backend", choices=["rules", "ollama", "anthropic"],
                   default=os.environ.get("MPV_COPILOT_BACKEND", "rules"))
    p.add_argument("--attach", action="store_true", help="connect to an already running mpv")
    p.add_argument("--socket", help="mpv IPC socket / pipe path")
    p.add_argument("--telegram", action="store_true", help="also accept commands from your Telegram bot")
    p.add_argument("--allow-shell", action="store_true", help="enable the confirm-first shell tool (console only)")
    p.add_argument("--root", help="folder the agent may read/write (default ~/AgentFiles)")
    a = p.parse_args()

    mpv = None
    try:
        if a.attach or a.files:
            mpv = MPV(a.socket)
            mpv.connect() if a.attach else mpv.start(a.files)
    except MPVError as e:
        raise SystemExit(f"Error: {e}")

    agent = Agent(a.backend, mpv, owns_mpv=not a.attach, allow_shell=a.allow_shell, root=a.root, ipc_path=a.socket)
    if a.telegram:
        try:
            agent.start_telegram(os.environ["TELEGRAM_BOT_TOKEN"], int(os.environ["TELEGRAM_CHAT_ID"]))
        except (KeyError, ValueError):
            raise SystemExit("Telegram needs TELEGRAM_BOT_TOKEN and a numeric TELEGRAM_CHAT_ID in .env")
        print("Telegram bridge on (only your chat id is accepted)")
    print(f"Agent ready. Backend: {a.backend}. Files folder: {agent.root}. Type 'quit' to exit.")
    try:
        while True:
            text = input("agent> ").strip()
            if text.lower() in ("quit", "exit", "q"):
                break
            if text:
                for line in agent.handle(text):
                    print(" •", line)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        agent.shutdown()


if __name__ == "__main__":
    main()
