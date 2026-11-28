# Q-Pix — Local AI Agent

**Q-Pix** is a self-hosted AI agent that runs 100% locally on Windows. It gives a local LLM (via Ollama) the ability to see your screen, control the mouse and keyboard, launch applications, browse the web, search, fetch pages, and read/write files — all through a natural-language chat interface.

> ⚠️ **Security Warning:** This agent can run **any command** on your computer and **read/write any file**. Authentication is **OFF by default**. Never run this on a work computer, and never open port `5000` to the internet without setting `QPIX_REQUIRE_AUTH=1` and a strong password. See [`SECURITY.md`](SECURITY.md) for details.

> **Portfolio project.** Built to demonstrate production-grade Python engineering: clean architecture, authentication, device profiles, CI/CD, testing, and security-conscious design.

---

## 🎯 The problem

Most AI agents are cloud-based: they send your data to third-party APIs, require monthly subscriptions, and can't directly control your desktop. Q-Pix is a self-hosted alternative — everything runs on your own hardware, no cloud, no subscriptions.

---

## 🛠 Tech stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.10+ |
| Web framework | Flask |
| AI backend | Ollama (local LLM server) |
| Desktop automation | PowerShell + Win32 APIs (mouse, keyboard, windows, screenshots) |
| Browser automation | Playwright (Chromium) |
| Frontend | Vanilla HTML/CSS/JS (SSE streaming) |
| Packaging | `pip` + `venv` (Windows native) |
| Tests | `pytest` |
| CI | GitHub Actions |
| License | MIT |

> 🖥️ **Windows only:** This project uses PowerShell scripts and `.bat` files, so it runs on **Windows only**. It will not work on Mac or Linux without changes.

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Q-Pix Agent                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │   Flask API  │  │  Agent Loop  │  │  Tool Belt   │  │
│  │  (SSE chat)  │  │  (Ollama)    │  │  (PowerShell)│  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
│         │                 │                 │           │
│         ▼                 ▼                 ▼           │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Desktop: screenshot, mouse, type, hotkey       │   │
│  │  Apps: launch, focus, list windows              │   │
│  │  Browser: open, click, type, screenshot         │   │
│  │  Web: search (Bing), fetch (page text)          │   │
│  │  Files: read, write, list, grep, glob           │   │
│  │  Clipboard: read                                │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

The agent loop follows a **ReAct** pattern: think → act (call a tool) → observe (read the tool result) → repeat, up to a configurable step limit.

---

## 🚀 Quick demo (for interviews)

### One-click setup
```bash
# 1. Clone the repo
git clone https://github.com/yourusername/q-pix.git
cd q-pix

# 2. Run the installer
install.bat

# 2.5. Install Playwright browser (required for web features)
playwright install chromium

# 3. Set up Ollama (one command)
powershell -ExecutionPolicy Bypass -File setup-ollama.ps1

# 4. Launch
start-web.bat        # opens http://127.0.0.1:5000 in your browser
# OR
agent.bat            # terminal CLI
```

### Demo prompts to try
- *"Take a screenshot and describe what you see."*
- *"Open a browser, go to wikipedia.org, and tell me the featured article."*
- *"List all open windows on my desktop."*
- *"Read the file C:\Users\you\notes.txt and summarize it."*
- *"Search the web for the latest Python 3.12 release notes."*

---

## 🔐 Security decisions (discussed in interviews)

| Decision | Rationale |
|----------|-----------|
| HTTP Basic Auth (`QPIX_REQUIRE_AUTH=1`) | Prevents unauthorized remote control of the machine |
| No auth by default | Local-first development; opt-in for networked use |
| No TLS (localhost only) | Simpler local setup; use a reverse proxy for remote access |
| No PII in repo | Real leads/phones removed; sample CSV template provided |
| WhatsApp requires `-Confirm` switch | Prevents accidental bulk messaging |
| Device profiles (`low`/`medium`/`high`) | Prevents OOM crashes on low-end hardware |

---

## 🧪 Engineering decisions worth discussing

**Paths:** All paths are resolved relative to the script location (`__file__` / `$PSScriptRoot`), not hardcoded to `C:\Users\dell\...`. The project is portable.

**Device profiles:** Three profiles (`low`, `medium`, `high`) tune image width, max steps, and context window so the agent works on everything from old laptops to workstations.

**Streaming:** Server-Sent Events (SSE) give real-time token streaming in the web UI, so users don't stare at a blank screen while the model thinks.

**Error handling:** Every tool call is wrapped in try/except. The agent reports failures gracefully instead of crashing.

---

## 📊 Project status

- ✅ Web UI + terminal CLI
- ✅ Desktop vision & control (screenshot, mouse, type, hotkey)
- ✅ App launching & window focus
- ✅ Real browser automation (Playwright)
- ✅ Web search & page fetch
- ✅ File system tools (read/write/list/grep/glob)
- ✅ HTTP Basic Auth
- ✅ Device performance profiles
- ✅ Tests + CI pipeline
- ✅ Dockerfile
- ⏳ Packaged `.exe` (future: PyInstaller for CLI only)

---

## 📄 License

MIT License. See `LICENSE`.

---

## 🙋‍♂️ About this project

This was rebuilt from a prototype into a production-ready local agent. The refactor focused on: removing hardcoded user paths, adding authentication, eliminating PII from the repository, adding test coverage, and making the agent performant on low-end devices.

Built by **Aaditya Shah** (Nepal) — [aadityashahofficial2060@gmail.com](mailto:aadityashahofficial2060@gmail.com) — available for full-time engineering roles.
