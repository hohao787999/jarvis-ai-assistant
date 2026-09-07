import json


def confirm_action(tool_name, arguments):
    print("\nCần xác nhận thao tác:", tool_name)
    print(json.dumps(arguments, ensure_ascii=False, indent=2))
    return input("Nhập YES để thực hiện, Enter để hủy: ").strip() == "YES"
