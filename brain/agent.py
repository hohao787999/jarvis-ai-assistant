import json

from brain.llm import ask_llm
from brain.prompts import TOOL_ROUTER_SYSTEM_PROMPT
from brain.tool_router import execute_tool
from logger import logger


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
        "arguments": arguments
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
    # FALLBACK
    # =============================================

    return str(tool_result)


# =========================================================
# RUN AGENT
# =========================================================

def run_agent(user_message, *, confirm=None):
    """
    Luồng xử lý:

    Người dùng
        ↓
    LLM
        ↓
    JSON tool call
        ↓
    Tool Router
        ↓
    Python Tool
        ↓
    Format kết quả
        ↓
    Người dùng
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

    # =============================================
    # SEND TO LLM
    # =============================================

    messages = [
        {
            "role": "system",
            "content": TOOL_ROUTER_SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": user_message
        }
    ]

    try:

        llm_response = ask_llm(
            messages
        )

    except Exception as e:
        logger.warning("LLM request failed: %s", type(e).__name__)
        return {
            "success": False,
            "response": (
                f"Lỗi LLM: {e}"
            )
        }

    # =============================================
    # PARSE LLM
    # =============================================

    parsed = parse_llm_response(
        llm_response
    )

    if not parsed["success"]:
        logger.warning("LLM response rejected")

        return {
            "success": False,
            "response": parsed["error"],
            "raw_response": parsed.get(
                "raw_response"
            )
        }

    # =============================================
    # NORMAL MESSAGE
    # =============================================

    if parsed["type"] == "message":
        logger.info("response type=message")

        return {
            "success": True,
            "type": "message",
            "response": parsed["content"]
        }

    # =============================================
    # TOOL CALL
    # =============================================

    tool_name = parsed["tool"]

    arguments = parsed[
        "arguments"
    ]

    # =============================================
    # EXECUTE THROUGH ROUTER
    # =============================================

    tool_result = execute_tool(
        tool_name,
        arguments,
        confirm=confirm
    )

    # =============================================
    # FORMAT RESPONSE
    # =============================================

    response = format_tool_result(
        tool_name,
        tool_result
    )

    return {
        "success": tool_result.get(
            "success",
            False
        ),

        "type": "tool_call",

        "tool": tool_name,

        "arguments": arguments,

        "tool_result": tool_result,

        "response": response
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
