"""
Model Context Protocol (MCP) Client Bridge for Jarvis Butler (Phase 3).
Allows connecting external MCP Servers (Google Workspace, Notion, GitHub, etc.)
over JSON-RPC 2.0 stdio and dynamically mapping tools into TOOL_REGISTRY with CONFIRM safety.
"""
import json
import logging
import subprocess
from brain.tool_registry import TOOL_REGISTRY

logger = logging.getLogger("AI_Assistant")


def call_stdio_mcp_tool(command: list, tool_name: str, arguments: dict, timeout: int = 20) -> dict:
    """
    Gửi yêu cầu JSON-RPC 2.0 tools/call tới một MCP server chạy qua stdio.
    """
    if not command or not isinstance(command, list):
        return {"success": False, "error": "Cấu hình lệnh khởi chạy MCP server không hợp lệ."}

    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "JarvisButler", "version": "1.0.3"}
        }
    }
    call_req = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments or {}
        }
    }
    payload = json.dumps(init_req) + "\n" + json.dumps(call_req) + "\n"

    try:
        proc = subprocess.run(
            command,
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            shell=False
        )
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        for ln in reversed(lines):
            try:
                msg = json.loads(ln)
                if msg.get("id") == 2:
                    if "error" in msg:
                        return {"success": False, "error": str(msg["error"])}
                    res = msg.get("result", {})
                    return {"success": True, "result": res, "message": json.dumps(res, ensure_ascii=False)}
            except Exception:
                continue
        return {"success": False, "error": "MCP server không trả về phản hồi JSON-RPC hợp lệ."}
    except Exception as exc:
        return {"success": False, "error": f"Lỗi gọi MCP server: {exc}"}


def register_dynamic_mcp_tool(
    server_name: str,
    command: list,
    tool_name: str,
    description: str,
    parameters_schema: dict = None,
    permission: str = "CONFIRM"
) -> str:
    """
    Đăng ký động một công cụ từ MCP Server vào TOOL_REGISTRY của Jarvis.
    Mặc định yêu cầu quyền CONFIRM để đảm bảo an toàn tuyệt đối.
    """
    full_name = f"mcp_{server_name}_{tool_name}"
    safe_perm = "CONFIRM" if permission != "SAFE" else "SAFE"
    props = (parameters_schema or {}).get("properties", {})
    req = list((parameters_schema or {}).get("required", []))

    def _runner(**kwargs):
        return call_stdio_mcp_tool(command, tool_name, kwargs)

    TOOL_REGISTRY[full_name] = {
        "function": _runner,
        "description": f"[MCP:{server_name}] {description}",
        "permission": safe_perm,
        "parameters": {
            "type": "object",
            "properties": props,
            "required": req,
            "additionalProperties": False
        }
    }
    logger.info("Registered MCP tool: %s (permission=%s)", full_name, safe_perm)
    return full_name
