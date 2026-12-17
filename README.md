# Jarvis — Hybrid AI Desktop Assistant for Windows

<p align="center">
  <a href="https://github.com/hohao787999/jarvis-ai-assistant/actions/workflows/ci.yml">
    <img src="https://github.com/hohao787999/jarvis-ai-assistant/actions/workflows/ci.yml/badge.svg" alt="Jarvis CI" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/LLM-Gemini%20%2B%20Ollama-4285F4?style=flat-square&logo=google&logoColor=white" alt="Gemini + Ollama" />
  <img src="https://img.shields.io/badge/Tools-70%20Registered-00C853?style=flat-square" alt="70 Registered Tools" />
  <img src="https://img.shields.io/badge/Tests-188%20Passing-brightgreen?style=flat-square" alt="188 Tests Passing" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=flat-square" alt="MIT License" />
</p>

**Jarvis** is a modular, security-first **Vietnamese/English AI Desktop Assistant** for Windows that combines cloud reasoning (**Google Gemini API**) with local offline fallback (**Ollama**), a **70-tool OS & productivity ecosystem**, an end-to-end **voice pipeline**, **isolated Playwright browser automation**, and a **PyWebView HTML5/CSS3 desktop dashboard** with 11 customizable themes.

---

## Why This Project Stands Out

- **Hybrid Cloud + Local LLM Architecture**: Streams responses via Google Gemini API with automatic fallback to local Ollama (`qwen3:4b-q4_K_M`, adaptive `think: "auto"` mode) so the assistant remains fast, resilient, and privacy-capable.
- **Security-by-Design Tool Execution**: Centralized `TOOL_REGISTRY` (**70 tools**: `52 SAFE`, `18 CONFIRM`) with strict JSON schema validation, fail-closed `BLOCK` defaults, directory/host allowlists, and interactive human-in-the-loop confirmation to mitigate prompt injection and unintended system actions.
- **Full-Stack Desktop Engineering**: Spans LLM orchestration, voice AI (VAD + Faster-Whisper + Edge-TTS / VieNeu / Windows SAPI OneCore), WinRT offline OCR, SQLite persistent memory & file indexing, Windows Named Pipe IPC for isolated Edge automation, MCP stdio client bridge, and Windows installer packaging (PyInstaller + Inno Setup).
- **Verified by 188 Automated Tests**: 16 `unittest` suites covering tool validation, permission enforcement, prompt-injection defense, browser isolation, document parsing, OCR error handling, updater integrity, voice pipelines, and Web UI APIs.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Interfaces["User Interfaces & Entry Points"]
        UI["PyWebView Desktop Dashboard<br/>(11 Themes, Tray, Hotkeys)"]
        CLI["CLI & Voice Terminal<br/>(main.py)"]
        COMP["Companion Utilities<br/>(F9 Screen Reader / F10 Translator)"]
    end

    subgraph Voice["Voice Pipeline (voice/)"]
        VAD["Adaptive VAD Mic Capture"]
        STT["Faster-Whisper STT"]
        WAKE["Offline Wake Word (System.Speech)"]
        TTS["Multi-Engine TTS<br/>(Edge-TTS / VieNeu / Windows SAPI)"]
    end

    subgraph Core["Agent & Safety Core (brain/ & security/)"]
        AGENT["Agent Orchestrator & Fast-Path Router"]
        LLM["Hybrid LLM Client<br/>(Gemini API Streaming + Ollama Local)"]
        VAL["Schema Validator & Permission Gate<br/>(SAFE / CONFIRM / BLOCK)"]
        PROACTIVE["Proactive Butler Daemon<br/>(Morning Briefing, Reminders, Health)"]
        MCP["MCP Client Bridge<br/>(JSON-RPC 2.0 stdio)"]
    end

    subgraph Execution["70 Registered Tools & Persistence"]
        TOOLS["OS, Apps, Windows, Media, Clipboard,<br/>Weather, Web Search, Math, Git"]
        DOCS["Scoped File Indexer, PDF/DOCX Reader<br/>& WinRT Offline OCR"]
        BROWSER["Isolated Playwright + Edge<br/>(Named Pipe IPC + Host Allowlist)"]
        DB["SQLite Persistence<br/>(Memory, Chat History, Audit Logs)"]
    end

    UI <--> AGENT
    CLI <--> AGENT
    Voice <--> AGENT
    AGENT <--> LLM
    AGENT --> VAL
    VAL -->|"SAFE / User Confirmed"| TOOLS
    VAL -->|"Scoped Path Check"| DOCS
    VAL -->|"Host Allowlist + Confirm"| BROWSER
    VAL <--> MCP
    PROACTIVE --> UI
    AGENT <--> DB
```

---

## Setup & Run Guide (Windows 10 / 11)

> Follow these steps to install and run Jarvis on your own Windows PC in under 3 minutes. *(Xem thêm hướng dẫn Tiếng Việt chi tiết ở mục phía dưới.)*

### Prerequisites

| Requirement | Details |
|---|---|
| **OS** | Windows 10 (1903+) or Windows 11 |
| **Python** | Python **3.11 – 3.14** ([Download Python](https://www.python.org/downloads/) — check **"Add Python to PATH"** during install) |
| **Microsoft Edge / WebView2** | Pre-installed on Windows 11 & updated Windows 10 (used for PyWebView Dashboard and Playwright `msedge` browser automation — no separate Chromium download needed) |
| **AI Backend (Choose 1 or both)** | **Option A (Recommended):** Free [Google Gemini API Key](https://aistudio.google.com/apikey) • **Option B (100% Offline):** [Ollama](https://ollama.com/) |

---

### Option 1 — Quick Automated Setup (Recommended)

Open **PowerShell** and run:

```powershell
git clone https://github.com/hohao787999/jarvis-ai-assistant.git
cd jarvis-ai-assistant
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

`setup.ps1` automatically creates `.venv`, installs all Python dependencies from `requirements.txt`, and generates `config/.env` from `config/.env.example`.

---

### Option 2 — Manual Setup (Step-by-Step)

```powershell
# 1. Clone the repository
git clone https://github.com/hohao787999/jarvis-ai-assistant.git
cd jarvis-ai-assistant

# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Create local environment file
Copy-Item config\.env.example config\.env
```

---

### Configure Your AI Provider

#### A. Google Gemini API (Fastest & Recommended)
1. Get a free API key at **[Google AI Studio](https://aistudio.google.com/apikey)**.
2. Either paste it into `config/.env`:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   **Or** skip editing files and paste the key directly inside the Jarvis Dashboard under **Settings → Google AI Studio (`GEMINI_API_KEY`) → Verify & Connect** after launching.

#### B. 100% Local Offline Mode with Ollama (Optional Fallback)
1. Install **[Ollama](https://ollama.com/)** and make sure Ollama is running at `127.0.0.1:11434`.
2. Pull the default local model:
   ```powershell
   ollama pull qwen3:4b-q4_K_M
   ```
3. To use Ollama as your primary provider (no internet/API key required), set `"provider": "ollama"` in `config/settings.json`.

---

### Launch Jarvis

```powershell
# Launch the Modern Desktop Dashboard (recommended — also starts F9 Reader & F10 Translator in tray)
.\.venv\Scripts\pythonw.exe desktop.py
```
> **Tip:** You can also **double-click `Jarvis.vbs`** in File Explorer to launch silently without a console window.

Other run modes:
```powershell
# Terminal Chat Mode (CLI)
.\.venv\Scripts\python.exe -X utf8 main.py

# Terminal Voice Mode (CLI)
.\.venv\Scripts\python.exe -X utf8 main.py --voice

# Run Companion Utilities Standalone
.\.venv\Scripts\pythonw.exe jarvis_reader.pyw      # Highlight text anywhere + press F9 to read aloud
.\.venv\Scripts\pythonw.exe jarvis_translator.pyw  # Highlight text anywhere + press F10 to translate popup
```

### Try These Commands Right After Launching

- **System & Productivity:** `"Kiểm tra CPU và RAM"`, `"Chỉnh âm lượng 50%"`, `"Nhắc tôi uống nước sau 15 phút"`, `"Thời tiết Hà Nội hôm nay"`
- **Documents & OCR:** `"Cập nhật chỉ mục file"`, `"Tìm file báo cáo"`, `"Chụp màn hình và đọc lỗi giúp tôi"`
- **Safe Confirmation Flow (`CONFIRM`):** `"Mở trang https://vi.wikipedia.org/wiki/Việt_Nam"`, `"Dọn dẹp thư mục Downloads"` *(Jarvis shows exact parameters and waits for your explicit approval before executing)*
- **Global Hotkeys:** `Ctrl+Alt+J` (toggle Jarvis window) • `Ctrl+Alt+K` (emergency stop voice/generation) • `F9` (read selected text) • `F10` (translate selected text)

### Run the Automated Test Suite (No API Key Needed)

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
```
Expected result: **188 tests passing** using isolated temporary SQLite databases and mocked OS/audio/browser layers.

---

### Troubleshooting

| Issue | Fix |
|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `.\.venv\Scripts\python.exe` directly without activating. |
| Dashboard window fails to open | Install [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) (usually pre-installed on Windows 10/11). |
| First voice turn takes a few seconds | Faster-Whisper downloads its speech model once on the first voice turn; subsequent turns are fast. |
| Microphone not capturing audio | Check **Windows Settings → Privacy & security → Microphone** and allow desktop apps access. |
| Offline Vietnamese TTS voice missing | Default TTS uses `edge_tts` (works out-of-the-box online). For offline SAPI, install the Vietnamese language speech pack in Windows Settings or switch `voice.tts_engine` in `config/settings.json`. |

---

## Core Capabilities

| Module | Key Features |
|---|---|
| **Hybrid LLM (`brain/llm.py`, `brain/agent.py`)** | Google Gemini API (streaming & multimodal) + local Ollama fallback, adaptive thinking (`auto`/`true`/`false`), compound request handling, and deterministic fast-paths for latency-critical commands. |
| **Permissioned Tool Engine (`brain/tool_registry.py`)** | **70 registered tools** across system monitoring, app discovery/launch, window & media control, smart clipboard, reminders, file organization, weather, real-time web search, news, calculator, Git workflows, and DOCX/CSV report generation. |
| **Voice Pipeline (`voice/`)** | Adaptive Voice Activity Detection (VAD), Faster-Whisper speech-to-text, multi-engine TTS (Microsoft Edge-TTS, local VieNeu neural TTS, Windows SAPI/OneCore offline voices), and cancellable turn-based streaming playback. |
| **Isolated Browser Control (`tools/browser_tools.py`, `ui/browser_session.py`)** | Separate Edge profile managed via Playwright over a locked Windows Named Pipe (no exposed network port, no access to personal cookies/logins), strict host allowlist, paginated reading, and explicit confirmation before clicking/filling. |
| **Document & Screen Intelligence (`tools/document_*.py`, `tools/screen_tools.py`)** | Scoped SQLite file indexer (up to 100k files), safe readers for TXT/MD/PDF/DOCX/JSON/CSV/LOG with size/timeout guards, WinRT offline OCR (`tools/ocr_helper.ps1`) for screenshots/scans, and non-agentic summarization. |
| **Persistent Memory (`memory/`)** | SQLite stores for long-term user memories, chat history, app/project aliases, file metadata index, proactive event logs, and redacted tool audit logs. |
| **Proactive Butler & MCP (`brain/proactive_engine.py`, `brain/mcp_client.py`)** | Background morning briefing (weather, reminders, system health), persistent reminder scheduler, and JSON-RPC 2.0 stdio MCP client bridge to attach external MCP servers under `CONFIRM` safety. |
| **Companion Utilities (`jarvis_reader.pyw`, `jarvis_translator.pyw`)** | Standalone tray utilities: select text anywhere on Windows and press **F9** to read aloud (`Jarvis Reader`) or **F10** for an instant silent floating Vietnamese translation popup (`Jarvis Translator`). |
| **Desktop UI & Packaging (`ui/`, `installer/`, `build_app.ps1`)** | PyWebView Edge WebView2 dashboard with 11 themes (Arc Reactor Cyan, Cyberpunk Nebula, Sakura, Titanium Dark, etc.), global hotkeys (`Ctrl+Alt+J` / `Ctrl+Alt+K`), system tray integration, PyInstaller + Inno Setup installer, and SHA-256 verified updater. |

---

## Security & Safety Model

Jarvis treats LLM outputs, documents, and web pages strictly as **untrusted data**, never executable instructions:

1. **Three-Tier Tool Permissions**: Every tool in `brain/tool_registry.py` is explicitly classified as `SAFE`, `CONFIRM`, or `BLOCK`. Unknown tools or unrecognized permission levels fail closed.
2. **Non-Bypassable Human Confirmation**: `CONFIRM` tools (e.g., `git_commit`, `browser_click`, `browser_fill`, `organize_folder`, `close_application`, `create_docx_report`) display exact validated arguments in the UI and require explicit user approval; models cannot inject confirmation flags.
3. **Strict Parameter Validation (`brain/tool_validator.py`)**: Rejects extra properties, invalid types (including `bool`-as-`int` coercion), and out-of-range values before execution.
4. **Scoped Access Boundaries (`security/file_access.py`)**: Resolves symlinks/junctions, enforces directory allowlists for file reading, repository allowlists for Git commands, and host allowlists for browser automation.
5. **Redacted Audit Logging**: Tool execution history masks sensitive argument values and never stores raw document contents or secrets.

---

## Project Structure

```text
.
├── .github/workflows/      # GitHub Actions CI (automated Windows unittest suite)
├── brain/                  # Agent orchestrator, Hybrid LLM client, tool registry/validator, MCP & proactive engine
├── config/                 # settings.json and .env.example (secrets & local app indexes are gitignored)
├── installer/              # Inno Setup script (Jarvis.iss) for Windows installer packaging
├── memory/                 # SQLite database layer, chat history, file index, memory & alias services
├── scripts/                # Packaging verification and Windows shortcut helper scripts
├── security/               # Path canonicalization and file-access allowlist enforcement
├── tests/                  # 16 automated unittest suites (188 tests)
├── tools/                  # 70 tool implementations (OS, apps, browser, docs, OCR, Git, web, media, etc.)
├── ui/                     # PyWebView dashboard (ui/web/), Tkinter fallback, hotkeys, tray, browser pipe, updater
├── voice/                  # VAD microphone, Faster-Whisper STT, Edge-TTS / VieNeu / SAPI TTS, wake word
├── desktop.py              # Primary desktop application entry point
├── main.py                 # CLI & voice terminal entry point
├── jarvis_reader.pyw       # Companion F9 selected-text TTS tray app
├── jarvis_translator.pyw   # Companion F10 selected-text popup translator tray app
├── paths.py                # Centralized dev & frozen (PyInstaller) path resolution
├── setup.ps1               # One-command Windows setup script
├── build_app.ps1           # Automated PyInstaller + Inno Setup build pipeline
└── requirements.txt        # Python dependencies
```

---

<details>
<summary><strong>Hướng dẫn cài đặt & chạy nhanh bằng Tiếng Việt (Vietnamese Guide)</strong></summary>

### Yêu cầu hệ thống
- **Windows 10 / 11** và **Python 3.11 trở lên** (nhớ tích *Add Python to PATH* khi cài).
- **Microsoft Edge / WebView2** (có sẵn trên Windows 10/11).
- Một **Google Gemini API Key** miễn phí lấy tại [Google AI Studio](https://aistudio.google.com/apikey) *(hoặc cài [Ollama](https://ollama.com/) nếu muốn chạy 100% offline không cần mạng)*.

### Cách cài đặt nhanh (3 bước)
Mở **PowerShell** và chạy:
```powershell
git clone https://github.com/hohao787999/jarvis-ai-assistant.git
cd jarvis-ai-assistant
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

### Cấu hình API Key & Khởi chạy
1. Mở file `config\.env` và điền khóa của bạn:
   ```env
   GEMINI_API_KEY=AIzaSy...
   ```
   *(Hoặc mở ứng dụng lên rồi dán trực tiếp API key trong tab **Cài đặt** ngay trên giao diện Jarvis.)*
2. Khởi chạy Jarvis Desktop Dashboard:
   ```powershell
   .\.venv\Scripts\pythonw.exe desktop.py
   ```
   *(Hoặc nhấp đúp trực tiếp file `Jarvis.vbs` trong thư mục dự án — tự động bật luôn cả tiện ích bôi đen nhấn **F9 để đọc** và **F10 để dịch**.)*
3. Chạy thử toàn bộ 188 bài kiểm thử tự động (không cần API key):
   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
   ```

</details>

---

## License

Released under the [MIT License](LICENSE).
