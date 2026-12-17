# Jarvis — Hybrid AI Desktop Assistant for Windows

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/LLM-Gemini%20%2B%20Ollama-4285F4?style=for-the-badge&logo=google&logoColor=white" alt="Gemini + Ollama" />
  <img src="https://img.shields.io/badge/Tools-70%20Registered-00C853?style=for-the-badge" alt="70 Tools" />
  <img src="https://img.shields.io/badge/Tests-188%20Passing-brightgreen?style=for-the-badge" alt="188 Tests Passing" />
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="MIT License" />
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
├── build_app.ps1           # Automated PyInstaller + Inno Setup build pipeline
└── requirements.txt        # Python dependencies
```

---

## Quick Start (Windows 10 / 11)

### 1. Clone & Set Up Virtual Environment

```powershell
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure API Key (Cloud Gemini) or Local Ollama

- **Option A — Google Gemini (Recommended):**
  Copy `config/.env.example` to `config/.env` and set your key from [Google AI Studio](https://aistudio.google.com/apikey):
  ```env
  GEMINI_API_KEY=your_gemini_api_key_here
  ```
- **Option B — 100% Local with Ollama:**
  Install [Ollama](https://ollama.com/), pull the configured model (`ollama pull qwen3:4b-q4_K_M`), and set `"provider": "ollama"` in `config/settings.json`.

### 3. Run Jarvis

```powershell
# Modern Desktop Dashboard (PyWebView + System Tray)
.\.venv\Scripts\pythonw.exe desktop.py

# CLI Text Mode
.\.venv\Scripts\python.exe -X utf8 main.py

# CLI Voice Mode
.\.venv\Scripts\python.exe -X utf8 main.py --voice

# Optional Companion Tray Apps
.\.venv\Scripts\pythonw.exe jarvis_reader.pyw      # Press F9 on selected text to speak
.\.venv\Scripts\pythonw.exe jarvis_translator.pyw  # Press F10 on selected text to translate
```

### 4. Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
```

Expected output: **188 tests passing** using isolated temporary SQLite databases and mocked OS/audio/browser boundaries (no live API key required).

---

<details>
<summary><strong>Tóm tắt bằng Tiếng Việt (Vietnamese Overview)</strong></summary>

**Jarvis** là trợ lý AI Desktop đa phương thức trên Windows với kiến trúc **Hybrid LLM** (Google Gemini API streaming kết hợp Ollama chạy nội bộ), sở hữu **70 công cụ** điều khiển hệ thống và hỗ trợ công việc (mở ứng dụng, tìm/đọc/tóm tắt PDF & DOCX, OCR màn hình WinRT offline, quản lý Git, tra cứu web thời gian thực, tự động hóa trình duyệt Playwright cô lập, nhắc việc chủ động).

Hệ thống áp dụng cơ chế bảo mật **phân quyền 3 lớp (`SAFE` / `CONFIRM` / `BLOCK`)** kèm kiểm tra schema đầu vào và allowlist thư mục/tên miền để ngăn chặn prompt injection. Dự án đi kèm giao diện hiện đại **PyWebView (11 themes)**, pipeline giọng nói tiếng Việt (**Faster-Whisper + Edge-TTS / SAPI**), hai tiện ích khay hệ thống (**F9 Đọc chữ**, **F10 Dịch nhanh**), quy trình đóng gói bộ cài Windows (**PyInstaller + Inno Setup**) và **188 kiểm thử tự động đạt 100%**.

</details>

---

## License

Released under the [MIT License](LICENSE).
