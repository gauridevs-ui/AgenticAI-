# mpv-copilot: multitasking laptop agent

Plain-language control (Hindi/English) for **mpv** and your **laptop**, from the console or from your phone via Telegram.
Python 3.8+, no required dependencies.

## VS Code setup (3 steps)
1. Unzip, then **File → Open Folder** → `mpv-copilot`. Click *Allow* when VS Code asks to run the `Setup` task
   (it creates `.venv`, copies `.env.example` to `.env`, and checks for mpv). Or run `python setup_env.py` yourself.
2. Install mpv once: `winget install mpv` / `brew install mpv` / `sudo apt install mpv`.
3. Press **F5** → pick **Agent (offline)**. Type commands at the `agent>` prompt.

Other launch options (F5 menu): Agent (Claude), Agent (Ollama local), Agent + Telegram, Agent (shell enabled).

## What it can do
| Area | Examples |
|---|---|
| Media (mpv) | `play movie.mp4`, `pause`, `volume 60`, `forward 30`, `go to 1:30`, `faster`, `subtitles off`, `status` |
| Apps / web | `open chrome`, `open vscode`, `google python asyncio`, `open https://github.com` |
| Background tasks | `timer 5 min`, `remind me in 10 minutes to drink water`, `timers`, `cancel timer 2` |
| Notes / files | `note: buy milk`, `show notes`, `ls`, `read notes.md` (inside `~/AgentFiles` only) |
| System | `system info`, `system volume 40` (macOS/Linux) |
| Shell (opt-in) | `run git status`, needs `--allow-shell` and asks y/N every time |

With `--backend anthropic` or `ollama`, free-form sentences work: "thoda aage badha do aur chrome kholo".

## Phone control (Telegram)
1. In Telegram, talk to **@BotFather** → `/newbot` → copy the token into `.env` (`TELEGRAM_BOT_TOKEN`).
2. Run `Agent + Telegram`, send your bot any message; the console prints `ignored message from chat id 12345`.
3. Put that number in `.env` as `TELEGRAM_CHAT_ID`, restart. Now only your chat can command the laptop.

## Multitasking design
Console, Telegram, timers and notifications run concurrently. Commands from Telegram run in a thread pool and the
mpv connection is behind a lock, so a timer firing never blocks a song command.

## Safety model (important when an agent touches your laptop)
- The AI never gets raw access: it can only call the ~28 allowlisted tools in `actions.py` / `system_tools.py`.
- Apps: fixed allowlist. URLs: http(s) only. Files: confined to `~/AgentFiles` (symlinks and `..` are rejected).
- Shell is off by default, console-only (never from Telegram), and asks for confirmation before each command.
- Telegram accepts only your chat id; tool output is shown to you and never fed back to the model.
- Keep `.env` private (it's in `.gitignore`).

## Files
`cli.py` entry · `agent.py` core + timers · `brain.py` text→tools (rules/LLM) · `actions.py` mpv tools ·
`system_tools.py` laptop tools · `mpv_ipc.py` mpv client · `telegram_bridge.py` phone bridge ·
`setup_env.py` + `.vscode/` one-click setup · `test_mock.py`, `test_agent.py` tests (task: *Run tests*).
