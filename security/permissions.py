"""Permission decisions belong to the application, never model arguments."""
from copy import deepcopy

def authorize(permission, tool_name, arguments, confirm=None):
    if permission == "SAFE":
        return True, None
    if permission != "CONFIRM":
        return False, "Thao tác bị chặn bởi chính sách quyền."
    if confirm is None:
        return False, "Thao tác cần người dùng xác nhận."
    try:
        accepted = confirm(tool_name, deepcopy(arguments)) is True
    except Exception:
        accepted = False
    return (True, None) if accepted else (False, "Người dùng chưa xác nhận hoặc đã hủy thao tác.")
