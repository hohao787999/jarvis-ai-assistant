from brain.tool_registry import TOOL_REGISTRY

def validate_arguments(name, arguments, registry=None):
    registry = TOOL_REGISTRY if registry is None else registry
    if not isinstance(name, str) or name not in registry:
        return False, "Tool không được đăng ký."
    if not isinstance(arguments, dict):
        return False, "Arguments phải là object."
    schema = registry[name]["parameters"]
    props = schema["properties"]
    if set(arguments) - set(props):
        return False, "Có tham số không được phép."
    for field in schema.get("required", []):
        if field not in arguments:
            return False, f"Thiếu tham số {field}."
    for field, value in arguments.items():
        rule = props[field]
        kind = rule["type"]
        if kind not in {"string", "integer", "boolean"}:
            return False, f"Kiểu tham số {field} chưa được hỗ trợ."
        if kind == "boolean" and type(value) is not bool:
            return False, f"{field} phải là boolean."
        if kind == "string" and (not isinstance(value, str) or not value.strip()):
            return False, f"{field} phải là chuỗi không rỗng."
        if kind == "integer" and (type(value) is not int or not rule.get("minimum", value) <= value <= rule.get("maximum", value)):
            return False, f"{field} phải là số nguyên trong phạm vi cho phép."
        if "enum" in rule and value not in rule["enum"]:
            return False, f"{field} không thuộc danh sách cho phép."
        if kind == "string" and not rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", len(value)):
            return False, f"Độ dài {field} không hợp lệ."
    return True, None

def validate_tool_call(tool_call):
    function = tool_call.get("function") if isinstance(tool_call, dict) else getattr(tool_call, "function", None)
    if function is None:
        return False, "Thiếu function."
    name = function.get("name") if isinstance(function, dict) else getattr(function, "name", None)
    args = function.get("arguments", {}) if isinstance(function, dict) else getattr(function, "arguments", {})
    return validate_arguments(name, args)
