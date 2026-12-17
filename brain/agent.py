import json
import re

from brain.llm import ask_llm
from brain.prompts import get_system_prompt, TOOL_ROUTER_SYSTEM_PROMPT
from brain.tool_router import execute_tool
from logger import logger


def is_compound_request(text: str) -> bool:
    """
    Phát hiện câu lệnh phức hợp nhiều bước ĐỘC LẬP bằng tiếng Việt.
    Lưu ý: Nếu câu lệnh chỉ mô tả chuỗi hành động để mở 1 bài hát trên YouTube
    (vd: 'mở gg chrome truy cập vào youtube tìm kiếm bài X và mở bài ấy lên'),
    đó là 1 macro đơn (play_youtube_video) chứ không phải compound đa công cụ.
    """
    if not isinstance(text, str):
        return False
    low = text.strip().lower()

    # Nếu toàn bộ câu là một lệnh mở trình duyệt -> youtube -> tìm và bật bài hát
    try:
        from tools.media_tools import _extract_youtube_song_query
        song_q, _ = _extract_youtube_song_query(text)
        if song_q and not re.search(r"\b(?:độ\s+sáng|âm\s+lượng|nhắc|hẹn\s+giờ|thời\s+tiết|dọn\s+dẹp|cpu|ram)\b", low):
            return False
    except Exception:
        pass

    return bool(
        re.search(
            r'\b(rồi\s+(?:đọc|tóm tắt|đặt|nhắc|mở|bật|phát|chỉnh|giảm|tăng|tạo|lưu|gửi|xóa|hủy)|'
            r'sau đó|tiếp theo|xong rồi|xong thì|đồng thời|'
            r'(?:,\s*|\s+và\s+)(?:đặt\s+lịch|nhắc\s+tôi|chỉnh\s+độ\s+sáng|giảm\s+độ\s+sáng|tăng\s+độ\s+sáng|đặt\s+âm\s+lượng|bật\s+bài|mở\s+ứng\s+dụng))\b',
            low
        )
    )


# =========================================================
# CLEAN RESPONSE
# =========================================================

def clean_llm_response(text):
    """
    Làm sạch output của LLM trước khi parse JSON.
    """

    if not isinstance(text, str):
        return ""

    text = text.strip()

    if text.startswith("```json"):
        text = text[7:]

    elif text.startswith("```"):
        text = text[3:]

    if text.endswith("```"):
        text = text[:-3]

    return text.strip()


# =========================================================
# PARSE RESPONSE
# =========================================================

def parse_llm_response(text):
    """
    Chuyển output của LLM thành dictionary.
    """

    cleaned = clean_llm_response(text)

    try:
        data = json.loads(cleaned)

    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "LLM không trả JSON hợp lệ.",
            "raw_response": text
        }

    # Hỗ trợ trường hợp LLM trả về list các tool call (lấy tool call đầu tiên + lưu các bước kế tiếp)
    remaining_steps = []
    if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
        remaining_steps = [item for item in data[1:] if isinstance(item, dict)]
        data = data[0]

    if not isinstance(data, dict):
        return {
            "success": False,
            "error": "Response của LLM không phải JSON object.",
            "raw_response": text
        }

    response_type = data.get("type")

    if response_type not in {
        "tool_call",
        "message"
    }:
        return {
            "success": False,
            "error": "type của response không hợp lệ.",
            "raw_response": text
        }

    # =============================================
    # MESSAGE
    # =============================================

    if response_type == "message":

        content = data.get("content")

        if not isinstance(content, str):
            return {
                "success": False,
                "error": "message thiếu content hợp lệ."
            }

        return {
            "success": True,
            "type": "message",
            "content": content
        }

    # =============================================
    # TOOL CALL
    # =============================================

    tool_name = data.get("tool")
    arguments = data.get(
        "arguments",
        {}
    )

    if not isinstance(tool_name, str):
        return {
            "success": False,
            "error": "Tên tool không hợp lệ."
        }

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "error": "arguments không hợp lệ."
        }

    return {
        "success": True,
        "type": "tool_call",
        "tool": tool_name,
        "arguments": arguments,
        "continue": bool(data.get("continue", False)) or bool(remaining_steps),
        "remaining_steps": remaining_steps
    }


# =========================================================
# FORMAT TOOL RESULT
# =========================================================

def format_tool_result(tool_name, result):
    """
    Chuyển kết quả Tool Router thành câu trả lời
    dễ đọc cho người dùng.
    """

    # =============================================
    # ROUTER FAILED
    # =============================================

    if not result.get("success"):

        return result.get(
            "error",
            "Tool không thể thực thi."
        )

    tool_result = result.get(
        "result",
        {}
    )

    if not isinstance(tool_result, dict):

        return str(tool_result)

    # =============================================
    # TOOL FAILED
    # =============================================

    if not tool_result.get("success"):

        return tool_result.get(
            "error",
            "Tool không thể thực thi."
        )

    # =============================================
    # DOCUMENTS AND INDEX
    if tool_name == "refresh_file_index":
        missing = tool_result.get("missing_directories", [])
        message = f"Đã cập nhật chỉ mục {tool_result['indexed_files']} file. Chỉ lưu metadata."
        if missing:
            message += " Thư mục chưa tồn tại: " + ", ".join(missing)
        return message

    if tool_name in {"read_document", "summarize_document"}:
        content = tool_result.get("summary", tool_result.get("text", ""))
        if tool_result.get("truncated"):
            content += "\n\nLưu ý: chỉ xử lý phần đầu tài liệu trong giới hạn dung lượng/ký tự/trang."
        return content

    # RAM
    # =============================================

    if tool_name == "get_ram_usage":

        return (
            f"RAM đang sử dụng "
            f"{tool_result['used_gb']} GB / "
            f"{tool_result['total_gb']} GB "
            f"({tool_result['percent']}%). "
            f"Còn khả dụng "
            f"{tool_result['available_gb']} GB."
        )

    # =============================================
    # CPU
    # =============================================

    if tool_name == "get_cpu_usage":

        return (
            f"CPU hiện đang sử dụng "
            f"{tool_result['cpu_percent']}%."
        )

    # =============================================
    # DISK
    # =============================================

    if tool_name == "get_disk_usage":

        return (
            f"Ổ {tool_result['path']} "
            f"đang sử dụng "
            f"{tool_result['used_gb']} GB / "
            f"{tool_result['total_gb']} GB "
            f"({tool_result['percent']}%). "
            f"Còn trống "
            f"{tool_result['free_gb']} GB."
        )

    # =============================================
    # CALCULATE
    # =============================================

    if tool_name == "calculate":
        return tool_result.get("text", str(tool_result.get("result", "")))

    # =============================================
    # GET VOLUME
    # =============================================

    if tool_name == "get_volume":

        return (
            f"Âm lượng hiện tại là "
            f"{tool_result['volume']}%."
        )

    # =============================================
    # SET VOLUME
    # =============================================

    if tool_name == "set_volume":

        return (
            f"Đã đặt âm lượng thành "
            f"{tool_result['volume']}%."
        )

    # =============================================
    # OPEN APPLICATION
    # =============================================

    if tool_name == "open_application":
        if tool_result.get("message"):
            return tool_result["message"]
        return (
            f"Đã mở "
            f"{tool_result['app']}."
        )

    # =============================================
    # SEARCH FILE
    # =============================================

    if tool_name == "search_file":

        results = tool_result.get(
            "results",
            []
        )

        if not results:
            if tool_result.get("source") == "index":
                return "Không tìm thấy trong chỉ mục. Nếu file mới hoặc đổi tên, hãy cập nhật chỉ mục."
            return "Không tìm thấy file phù hợp."

        lines = [
            f"Tìm thấy {len(results)} file:"
        ]

        for item in results:

            path = item.get(
                "path",
                "Không có đường dẫn"
            )

            lines.append(
                f"- {path}"
            )

        return "\n".join(lines)

    # =============================================
    # RUNNING PROCESSES
    # =============================================

    if tool_name == "get_running_processes":

        processes = tool_result.get(
            "processes",
            []
        )

        if not processes:
            return "Không lấy được danh sách process."

        lines = [
            f"Đang hiển thị "
            f"{len(processes)} process:"
        ]

        for process in processes:

            name = process.get(
                "name",
                "Unknown"
            )

            pid = process.get(
                "pid",
                "?"
            )

            memory_percent = process.get(
                "memory_percent",
                0
            )

            lines.append(
                f"- {name} "
                f"(PID {pid}, "
                f"RAM {memory_percent}%)"
            )

        return "\n".join(lines)

    # =============================================
    # OPEN PROJECT
    # =============================================

    if tool_name == "open_project":

        return (
            f"Đã mở project "
            f"{tool_result['name']} tại "
            f"{tool_result['path']}."
        )

    # =============================================
    # OPEN LAST PROJECT
    # =============================================

    if tool_name == "open_last_project":

        return (
            f"Đã mở project gần nhất "
            f"{tool_result['name']} tại "
            f"{tool_result['path']}."
        )

    # =============================================
    # GET ALIAS
    # =============================================

    if tool_name == "get_alias":

        if not tool_result.get("found"):

            return "Không tìm thấy alias."

        alias = tool_result.get(
            "alias",
            {}
        )

        alias_name = alias.get(
            "alias",
            "Không xác định"
        )

        target_value = alias.get(
            "target_value",
            "Không xác định"
        )

        target_type = alias.get(
            "target_type",
            "Không xác định"
        )

        return (
            f"Alias '{alias_name}' "
            f"thuộc loại '{target_type}' "
            f"và trỏ tới '{target_value}'."
        )

    # =============================================
    # LIST ALIASES
    # =============================================

    if tool_name == "list_aliases":

        aliases = tool_result.get(
            "aliases",
            []
        )

        if not aliases:
            return "Chưa có alias nào trong memory."

        lines = [
            f"Có {len(aliases)} alias:"
        ]

        for alias in aliases:

            lines.append(
                f"- {alias.get('alias')}"
                f" → "
                f"{alias.get('target_value')}"
            )

        return "\n".join(lines)

    # =============================================
    # LIST PROJECTS
    # =============================================

    if tool_name == "list_projects":

        projects = tool_result.get(
            "projects",
            []
        )

        if not projects:
            return "Chưa có project nào trong memory."

        lines = [
            f"Có {len(projects)} project:"
        ]

        for project in projects:

            name = project.get(
                "name",
                "Không xác định"
            )

            path = project.get(
                "path",
                "Không xác định"
            )

            project_type = project.get(
                "project_type"
            )

            if project_type:

                lines.append(
                    f"- {name} "
                    f"({project_type}): "
                    f"{path}"
                )

            else:

                lines.append(
                    f"- {name}: {path}"
                )

        return "\n".join(lines)

    # =============================================
    # REALTIME WEB & NEWS
    # =============================================

    if tool_name in {"web_search", "get_daily_news"}:
        return tool_result.get("text", "Không tìm thấy nội dung.")

    # =============================================
    # MEMORY & TEACH
    # =============================================

    if tool_name == "save_memory":
        key = tool_result.get("key", "")
        return f"Đã ghi nhớ thành công: '{key}'."

    if tool_name == "search_memories":
        mems = tool_result.get("memories", [])
        if not mems:
            return "Không tìm thấy ghi nhớ nào phù hợp trong bộ nhớ."
        lines = [f"Tìm thấy {len(mems)} ghi nhớ đã học:"]
        for m in mems:
            lines.append(f"- **{m.get('key', '')}**: {m.get('value', '')}")
        return "\n".join(lines)

    if tool_name == "list_memories":
        mems = tool_result.get("memories", [])
        if not mems:
            return "Hiện tại tôi chưa có ghi nhớ nào."
        lines = [f"Danh sách {len(mems)} điều tôi đã ghi nhớ:"]
        for m in mems:
            lines.append(f"- **{m.get('key', '')}**: {m.get('value', '')}")
        return "\n".join(lines)

    # =============================================
    # GIT TOOLS
    # =============================================

    if tool_name == "git_status":
        return tool_result.get("status", "Không lấy được trạng thái git.")

    if tool_name == "git_log":
        return tool_result.get("log", "Không lấy được git log.")

    if tool_name == "git_branch":
        return tool_result.get("branches", "Không lấy được danh sách branch.")

    if tool_name == "git_diff":
        return tool_result.get("diff", "Không có thay đổi mã nguồn.")

    if tool_name == "git_commit":
        return tool_result.get("commit", "Đã commit thành công.")

    # =============================================
    # SCREEN & SYSTEM UPDATE
    # =============================================

    if tool_name == "inspect_screen":
        return tool_result.get("analysis", tool_result.get("text", "Đã phân tích màn hình."))

    if tool_name in {"check_app_update", "apply_app_update"}:
        return tool_result.get("message", str(tool_result))

    # =============================================
    # NEW OMNIPOTENT BUTLER TOOLS
    # =============================================

    res = tool_result
    if isinstance(res, dict):
        if tool_name in {
            "media_control", "play_youtube_video", "open_web_destination",
            "set_brightness", "close_application", "focus_window",
            "minimize_all_windows", "open_in_explorer", "smart_clipboard",
            "cancel_reminder", "cancel_all_reminders", "get_recent_downloads",
            "organize_folder", "batch_rename_files", "archive_files",
            "launch_discovered_app", "scan_and_update_system",
            "create_docx_report", "create_excel_csv",
            "get_morning_briefing", "read_webpage_content"
        }:
            return res.get("message", str(res))

        if tool_name == "discover_installed_apps":
            apps = res.get("apps", [])
            if not apps:
                return "Không tìm thấy ứng dụng nào phù hợp trên máy tính."
            lines = [f"📦 Tìm thấy {len(apps)} ứng dụng đã cài đặt:"]
            for a in apps[:15]:
                lines.append(f"• {a['name']} ({a.get('source', 'system')})")
            return "\n".join(lines)

        if tool_name == "get_live_weather":
            return res.get("summary", res.get("message", str(res)))

        if tool_name == "set_reminder":
            return res.get("notification", res.get("message", "Đã đặt lịch nhắc thành công."))

        if tool_name == "list_reminders":
            rems = res.get("reminders", [])
            if not rems:
                return "Hiện tại không có lịch hẹn giờ hoặc nhắc việc nào đang chờ."
            lines = ["⏰ Danh sách nhắc việc đang chờ:"]
            for r in rems:
                lines.append(f"• [#{r['id']}] {r['message']} (đến giờ vào lúc {r['time']})")
            return "\n".join(lines)

        if tool_name == "list_open_windows":
            wins = res.get("windows", [])
            if not wins:
                return "Không tìm thấy cửa sổ ứng dụng nào đang mở."
            lines = [f"🖥️ Danh sách {len(wins)} cửa sổ đang mở:"]
            for w in wins[:10]:
                lines.append(f"• {w['title']} ({w.get('process', '')})")
            return "\n".join(lines)

        if tool_name == "find_files_everywhere":
            files = res.get("results", [])
            if not files:
                return f"Không tìm thấy tệp nào khớp với từ khóa '{res.get('query', '')}' trên máy."
            lines = [f"📁 Tìm thấy {res.get('count', len(files))} tệp phù hợp:"]
            for f in files[:8]:
                lines.append(f"• {f['name']} ({f.get('size_kb', 0)} KB)\n  └ {f['path']}")
            return "\n".join(lines)

    # =============================================
    # FALLBACK
    # =============================================

    return str(tool_result)


# =========================================================
# RUN AGENT
# =========================================================

def run_agent(
    user_message,
    *,
    confirm=None,
    stream_callback=None,
    progress_callback=None,
    cancel_event=None,
    max_steps=6
):
    """
    Luồng xử lý Multi-Step ReAct Agent:
      Người dùng -> Fast Paths (< 1ms) hoặc Vòng lặp Suy luận Đa bước (Think -> Tool Router -> Observe -> Synthesize)
    """

    if not isinstance(
        user_message,
        str
    ):
        return {
            "success": False,
            "response": "Yêu cầu không hợp lệ."
        }

    user_message = user_message.strip()
    logger.info("request received chars=%d", len(user_message))

    if not user_message:
        return {
            "success": False,
            "response": "Yêu cầu trống."
        }

    compound_mode = is_compound_request(user_message)

    # =============================================
    # FAST PATHS (Chỉ áp dụng cho câu lệnh đơn 1 bước < 1ms)
    # =============================================
    if not compound_mode:
        try:
            from tools.temporal_tools import resolve_temporal_query
            fast_temp_res = resolve_temporal_query(user_message)
            if fast_temp_res:
                logger.info("Fast temporal resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_temp_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_temp_res
                }
        except Exception as exc:
            logger.warning("Fast temporal check error: %s", exc)

        try:
            from tools.temporal_tools import resolve_teach_query
            fast_teach_res = resolve_teach_query(user_message)
            if fast_teach_res:
                logger.info("Fast teach resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_teach_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_teach_res
                }
        except Exception as exc:
            logger.warning("Fast teach check error: %s", exc)

        try:
            from tools.math_tools import solve_vietnamese_math
            fast_math_res = solve_vietnamese_math(user_message)
            if fast_math_res:
                logger.info("Fast math resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_math_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_math_res
                }
        except Exception as exc:
            logger.warning("Fast math check error: %s", exc)

        try:
            from tools.reminder_tools import resolve_reminder_fast_query
            fast_rem_res = resolve_reminder_fast_query(user_message)
            if fast_rem_res:
                logger.info("Fast reminder resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_rem_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_rem_res
                }
        except Exception as exc:
            logger.warning("Fast reminder check error: %s", exc)

        try:
            from tools.file_tools import resolve_file_fast_query
            fast_file_res = resolve_file_fast_query(user_message)
            if fast_file_res:
                logger.info("Fast file resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_file_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_file_res
                }
        except Exception as exc:
            logger.warning("Fast file check error: %s", exc)

        try:
            from tools.web_tools import resolve_gold_or_fx_fast_query
            fast_gold_res = resolve_gold_or_fx_fast_query(user_message)
            if fast_gold_res:
                logger.info("Fast gold/FX resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_gold_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_gold_res
                }
        except Exception as exc:
            logger.warning("Fast gold/FX check error: %s", exc)

        try:
            from tools.media_tools import resolve_media_fast_query
            fast_media_res = resolve_media_fast_query(user_message)
            if fast_media_res:
                logger.info("Fast media/YouTube macro resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_media_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_media_res
                }
        except Exception as exc:
            logger.warning("Fast media check error: %s", exc)

        try:
            from tools.app_tools import resolve_app_fast_query
            fast_app_res = resolve_app_fast_query(user_message)
            if fast_app_res:
                logger.info("Fast app launch/scan resolved query")
                if stream_callback:
                    try:
                        stream_callback(fast_app_res)
                    except Exception:
                        pass
                return {
                    "success": True,
                    "type": "message",
                    "response": fast_app_res
                }
        except Exception as exc:
            logger.warning("Fast app check error: %s", exc)

    # =============================================
    # SEND TO LLM (MULTI-STEP REACT LOOP)
    # =============================================

    try:
        system_content = get_system_prompt()
    except Exception:
        system_content = TOOL_ROUTER_SYSTEM_PROMPT

    messages = [
        {
            "role": "system",
            "content": system_content
        }
    ]

    # Nạp ngữ cảnh các tin nhắn gần nhất từ SQLite để hiểu liên kết hội thoại
    try:
        from memory.chat_history import get_chat_history
        recent_history = get_chat_history(limit=6)
        for h in recent_history:
            role = "user" if h.get("sender") in ("Bạn", "user", "User") else "assistant"
            msg_text = (h.get("message") or "").strip()
            if msg_text and msg_text != user_message.strip():
                messages.append({
                    "role": role,
                    "content": msg_text
                })
    except Exception as exc:
        logger.warning("Could not load recent chat history: %s", exc)

    messages.append({
        "role": "user",
        "content": user_message
    })

    executed_steps = []
    seen_signatures = set()
    pending_queue = []
    max_react_steps = max(1, min(8, int(max_steps or 6)))

    for step_idx in range(max_react_steps):
        if cancel_event is not None and cancel_event.is_set():
            break

        if pending_queue:
            next_item = pending_queue.pop(0)
            parsed = {
                "success": True,
                "type": next_item.get("type", "tool_call"),
                "tool": next_item.get("tool"),
                "arguments": next_item.get("arguments", {}),
                "continue": bool(next_item.get("continue", False)) or bool(pending_queue),
            }
        else:
            try:
                llm_response = ask_llm(
                    messages,
                    stream_callback=stream_callback if step_idx == 0 else None
                )
            except Exception as e:
                logger.warning("LLM request failed: %s", type(e).__name__)
                if executed_steps:
                    break
                return {
                    "success": False,
                    "response": f"Lỗi LLM: {e}"
                }

            parsed = parse_llm_response(llm_response)
            if not parsed["success"]:
                # Nếu ở bước tổng hợp sau khi tra cứu web mà LLM trả về thẳng văn bản Markdown thay vì JSON
                if (
                    executed_steps
                    and executed_steps[-1]["tool"] in {"web_search", "read_webpage_content"}
                    and isinstance(llm_response, str)
                    and len(llm_response.strip()) >= 30
                    and not llm_response.strip().startswith("{")
                ):
                    parsed = {
                        "success": True,
                        "type": "message",
                        "content": llm_response.strip()
                    }
                else:
                    logger.warning("LLM response rejected at step %d", step_idx + 1)
                    if executed_steps:
                        break
                    return {
                        "success": False,
                        "response": parsed["error"],
                        "raw_response": parsed.get("raw_response")
                    }

            if parsed.get("remaining_steps"):
                pending_queue.extend(parsed["remaining_steps"])

        # Nếu LLM trả về message trực tiếp (hoặc câu trả lời tổng hợp cuối chuỗi ReAct)
        if parsed["type"] == "message":
            logger.info("response type=message (steps=%d)", len(executed_steps))
            if not executed_steps:
                return {
                    "success": True,
                    "type": "message",
                    "response": parsed["content"]
                }
            last_step = executed_steps[-1]
            return {
                "success": any(s["success"] for s in executed_steps),
                "type": "tool_call",
                "tool": last_step["tool"],
                "arguments": last_step["arguments"],
                "tool_result": last_step["tool_result"],
                "steps": executed_steps,
                "response": parsed["content"]
            }

        tool_name = parsed["tool"]
        arguments = parsed["arguments"]

        # Loop Guard: Chặn gọi lặp đúng cùng một tool + arguments trong cùng lượt
        try:
            sig = (tool_name, json.dumps(arguments, sort_keys=True, ensure_ascii=False))
        except Exception:
            sig = (tool_name, str(arguments))

        if sig in seen_signatures:
            logger.info("ReAct Loop Guard stopped duplicate tool call: %s", tool_name)
            break
        seen_signatures.add(sig)

        if progress_callback:
            try:
                progress_callback(f"⚡ Bước {step_idx + 1}: Đang thực hiện {tool_name}...")
            except Exception:
                pass

        tool_result = execute_tool(
            tool_name,
            arguments,
            confirm=confirm
        )

        step_response = format_tool_result(
            tool_name,
            tool_result
        )

        step_record = {
            "step": step_idx + 1,
            "tool": tool_name,
            "arguments": arguments,
            "tool_result": tool_result,
            "response": step_response,
            "success": bool(tool_result.get("success", False))
        }
        executed_steps.append(step_record)

        # Nếu tool là tra cứu Internet (web_search, read_webpage_content), LUÔN tiếp tục thêm 1 bước để AI đọc hiểu và tổng hợp câu trả lời chính xác
        needs_llm_synthesis = (
            tool_name in {"web_search", "read_webpage_content"}
            and step_idx == 0
            and not bool(parsed.get("continue"))
            and not bool(pending_queue)
            and not compound_mode
        )

        # Nếu tool bị từ chối quyền hoặc thất bại ở bước đơn, thoát ngay
        should_continue = (
            (step_idx + 1 < max_react_steps)
            and bool(tool_result.get("success", False))
            and (bool(parsed.get("continue")) or bool(pending_queue) or compound_mode or needs_llm_synthesis)
        )

        if not should_continue:
            break

        # Đưa kết quả bước hiện tại vào lịch sử suy luận để LLM quyết định bước kế tiếp hoặc tổng hợp câu trả lời
        messages.append({
            "role": "assistant",
            "content": json.dumps({
                "type": "tool_call",
                "tool": tool_name,
                "arguments": arguments
            }, ensure_ascii=False)
        })
        if needs_llm_synthesis:
            if progress_callback:
                try:
                    progress_callback("🧠 Jarvis đang đọc hiểu tài liệu & tổng hợp câu trả lời chính xác...")
                except Exception:
                    pass
            messages.append({
                "role": "user",
                "content": (
                    f"[DỮ LIỆU TRA CỨU INTERNET ({tool_name})]:\n"
                    f"{step_response[:6500]}\n\n"
                    f"YÊU CẦU ĐỌC HIỂU & TRẢ LỜI CHÍNH XÁC: Hãy đọc kỹ câu hỏi gốc của người dùng (\"{user_message}\") "
                    "và toàn bộ nội dung bài viết vừa thu thập ở trên. Hãy chắt lọc các thông tin, danh sách, con số cụ thể chính xác nhất "
                    "(tuyệt đối loại bỏ mọi kết quả nhiễu hoặc không đúng chủ đề câu hỏi) để trả lời TRỰC TIẾP, ĐẦY ĐỦ và RÕ RÀNG đúng trọng tâm câu hỏi của người dùng, "
                    "kèm trích dẫn nguồn bài viết ở cuối. Trả về duy nhất JSON: {\"type\":\"message\",\"content\":\"...\"}"
                )
            })
        else:
            messages.append({
                "role": "user",
                "content": (
                    f"[KẾT QUẢ TOOL {tool_name} (Bước {step_idx + 1})]:\n"
                    f"{step_response[:6000]}\n\n"
                    "Hãy thực hiện bước tiếp theo trong yêu cầu của người dùng, hoặc trả về "
                    "{\"type\":\"message\",\"content\":\"...\"} nếu mọi yêu cầu đã hoàn tất."
                )
            })

    if not executed_steps:
        return {
            "success": False,
            "response": "Không có bước nào được thực thi."
        }

    if len(executed_steps) == 1:
        only = executed_steps[0]
        return {
            "success": only["success"],
            "type": "tool_call",
            "tool": only["tool"],
            "arguments": only["arguments"],
            "tool_result": only["tool_result"],
            "response": only["response"]
        }

    # Tổng hợp kết quả chuỗi đa bước nếu vòng lặp kết thúc bằng tool_call
    combined_lines = [f"✅ Đã hoàn thành chuỗi {len(executed_steps)} bước tác vụ:"]
    for s in executed_steps:
        combined_lines.append(f"\n**Bước {s['step']} ({s['tool']}):**\n{s['response']}")
    last_step = executed_steps[-1]
    return {
        "success": all(s["success"] for s in executed_steps),
        "type": "tool_call",
        "tool": last_step["tool"],
        "arguments": last_step["arguments"],
        "tool_result": last_step["tool_result"],
        "steps": executed_steps,
        "response": "\n".join(combined_lines)
    }


# =========================================================
# MANUAL TEST
# =========================================================

if __name__ == "__main__":

    while True:

        print()

        user_input = input(
            "Bạn: "
        ).strip()

        if user_input.lower() in {
            "exit",
            "quit",
            "thoát"
        }:
            break

        result = run_agent(
            user_input
        )

        print()
        print("Jarvis:")
        print(
            result.get(
                "response"
            )
        )
