"""Interactive memory editor. Importing this module performs no actions."""
from memory.database import initialize_database
from memory import memory_service as memory
from brain.tool_router import execute_tool
from security.console import confirm_action
from logger import configure_logging

def main():
    initialize_database()
    configure_logging()
    readers = {"1": memory.list_aliases, "2": memory.list_projects,
               "3": memory.list_memories, "4": memory.get_tool_history}
    deletes = {"5": ("delete_alias", "alias"), "6": ("delete_project", "name"),
               "7": ("delete_memory", "key")}
    while True:
        print("\n1 Aliases | 2 Projects | 3 Memories | 4 Lịch sử")
        print("5 Xóa alias | 6 Xóa project | 7 Xóa memory | 8 Xóa lịch sử")
        print("9 Thêm/sửa alias | 10 Thêm/sửa project | 0 Thoát")
        try:
            choice = input("Chọn: ").strip()
            if choice == "0":
                return
            if choice in readers:
                print(readers[choice]())
                continue
            if choice in deletes:
                tool, key = deletes[choice]
                args = {key: input(f"{key}: ").strip()}
            elif choice == "8":
                tool, args = "clear_tool_history", {}
            elif choice == "9":
                tool = "save_alias"
                args = {"alias": input("Alias: ").strip(),
                        "target_type": input("Loại (application/project): ").strip().lower(),
                        "target_value": input("Tên ứng dụng hoặc project đã lưu: ").strip()}
            elif choice == "10":
                tool = "save_project"
                args = {"name": input("Tên project (dùng tên cũ để sửa): ").strip(),
                        "path": input("Đường dẫn thư mục: ").strip().strip('"')}
                kind = input("Loại project (có thể bỏ trống): ").strip()
                if kind:
                    args["project_type"] = kind
            else:
                print("Lựa chọn không hợp lệ.")
                continue
            print(execute_tool(tool, args, confirm=confirm_action))
        except (KeyboardInterrupt, EOFError):
            print("\nĐã dừng quản lý memory.")
            return

if __name__ == "__main__":
    main()
