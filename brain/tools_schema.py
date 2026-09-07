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


TOOLS = build_tools_schema()