from brain.tool_registry import TOOL_REGISTRY


def build_tools_schema():
    tools = []

    for tool_name, tool_data in TOOL_REGISTRY.items():
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": tool_data["description"],
                    "parameters": tool_data["parameters"]
                }
            }
        )
    return tools


def build_compact_tools_prompt():
    lines = []
    for tool_name, tool_data in TOOL_REGISTRY.items():
        props = tool_data.get("parameters", {}).get("properties", {})
        required = set(tool_data.get("parameters", {}).get("required", []))
        args = []
        for prop, p_data in props.items():
            args.append(prop if prop in required else f"{prop}?")
        arg_str = ", ".join(args)
        lines.append(f"- {tool_name}({arg_str}): {tool_data['description']}")
    return "\n".join(lines)


TOOLS = build_tools_schema()