"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    from memory.memory_service import (
        save_alias,
        get_alias,
        list_aliases,
        save_project,
        get_project,
        list_projects,
        update_project_last_opened,
        get_last_opened_project,
        save_memory,
        get_memory,
        list_memories
    )


    print("\n===== TEST ALIAS =====")

    print(
        save_alias(
            alias="trình duyệt",
            target_type="application",
            target_value="chrome"
        )
    )

    print(
        get_alias(
            "trình duyệt"
        )
    )


    print("\n===== TEST PROJECT =====")

    print(
        save_project(
            name="Memory",
            path=r"D:\memory Quản gia\Memory",
            project_type="android"
        )
    )

    print(
        get_project(
            "Memory"
        )
    )


    print("\n===== TEST LAST OPENED =====")

    print(
        update_project_last_opened(
            "Android Test"
        )
    )

    print(
        get_last_opened_project(
            "android"
        )
    )


    print("\n===== TEST GENERAL MEMORY =====")

    print(
        save_memory(
            key="preferred_browser",
            value="chrome",
            category="preference"
        )
    )

    print(
        get_memory(
            "preferred_browser"
        )
    )


    print("\n===== ALL ALIASES =====")
    print(
        list_aliases()
    )


    print("\n===== ALL PROJECTS =====")
    print(
        list_projects()
    )


    print("\n===== ALL MEMORIES =====")
    print(
        list_memories()
    )

if __name__ == "__main__":
    main()
