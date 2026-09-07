from copy import deepcopy
from brain.tool_registry import TOOL_REGISTRY
from brain.tool_validator import validate_arguments
from security.permissions import authorize
from logger import logger

def get_available_tools():
    return [{"name": name, "permission": data["permission"]} for name, data in TOOL_REGISTRY.items()]

def tool_exists(tool_name):
    return isinstance(tool_name, str) and tool_name in TOOL_REGISTRY

def _audit(name, arguments, outcome):
    logger.info("tool=%s status=%s", name, outcome["status"])
    try:
        from memory.memory_service import log_tool_execution
        saved = log_tool_execution(str(name), {key: "[redacted]" for key in arguments},
                                   outcome["success"], outcome["status"])
        if not saved.get("success"):
            logger.warning("Memory audit could not be saved")
    except Exception:
        logger.warning("Memory audit unavailable")

def execute_tool(tool_name, arguments=None, *, confirm=None):
    arguments = {} if arguments is None else deepcopy(arguments)
    valid, error = validate_arguments(tool_name, arguments, TOOL_REGISTRY)
    outcome = {"success": False, "tool": tool_name, "status": "invalid", "error": error}
    if valid:
        tool = TOOL_REGISTRY[tool_name]
        allowed, error = authorize(tool.get("permission", "BLOCK"), tool_name, arguments, confirm)
        if not allowed:
            outcome.update(status="denied", error=error)
        else:
            try:
                result = tool["function"](**arguments)
                success = isinstance(result, dict) and result.get("success") is True
                outcome.update(success=success, status="completed" if success else "failed",
                               permission=tool["permission"], result=result,
                               error=None if success else (result.get("error", "Thao tác không thành công.") if isinstance(result, dict) else "Tool trả kết quả không hợp lệ."))
            except Exception as exc:
                outcome.update(status="failed", error=f"Lỗi công cụ: {exc}")
    _audit(tool_name, arguments if isinstance(arguments, dict) else {}, outcome)
    return outcome
