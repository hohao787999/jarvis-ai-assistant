"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    from brain.tool_router import execute_tool


    print("\n===== RAM =====")

    print(
        execute_tool(
            "get_ram_usage"
        )
    )


    print("\n===== PROCESSES =====")

    print(
        execute_tool(
            "get_running_processes",
            {
                "limit": 10
            }
        )
    )


    print("\n===== VOLUME =====")

    print(
        execute_tool(
            "get_volume"
        )
    )


    print("\n===== SEARCH FILE =====")

    print(
        execute_tool(
            "search_file",
            {
                "query": "test"
            }
        )
    )


    print("\n===== BLOCK INVALID TOOL =====")

    print(
        execute_tool(
            "powershell",
            {
                "command": "whoami"
            }
        )
    )


    print("\n===== OPEN CHROME =====")

    print(
        execute_tool(
            "open_application",
            {
                "app_name": "chrome"
            }
        )
    )


    print("\n===== OPEN PROJECT =====")

    print(
        execute_tool(
            "open_project",
            {
                "name": "Memory",
            }
        )
    )

if __name__ == "__main__":
    main()
