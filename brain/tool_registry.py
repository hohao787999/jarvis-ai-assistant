"""Single source for schemas, permissions and lazy Python dispatch."""
from importlib import import_module

def text():
    return {"type": "string", "minLength": 1}

def integer(low, high):
    return {"type": "integer", "minimum": low, "maximum": high}

def entry(module, name, description, properties=None, required=(), permission="SAFE"):
    def call(**kwargs):
        return getattr(import_module(module), name)(**kwargs)
    return {"function": call, "description": description, "permission": permission,
            "parameters": {"type": "object", "properties": properties or {},
                           "required": list(required), "additionalProperties": False}}

TOOL_REGISTRY = {
    "get_cpu_usage": entry("tools.system_tools", "get_cpu_usage", "Đọc CPU."),
    "get_ram_usage": entry("tools.system_tools", "get_ram_usage", "Đọc RAM."),
    "get_disk_usage": entry("tools.system_tools", "get_disk_usage", "Đọc dung lượng ổ đĩa.", {"path": text()}),
    "get_running_processes": entry("tools.system_tools", "get_running_processes", "Liệt kê tiến trình.", {"limit": integer(1, 100)}),
    "get_volume": entry("tools.volume_tools", "get_volume", "Đọc âm lượng."),
    "set_volume": entry("tools.volume_tools", "set_volume", "Đặt âm lượng.", {"level": integer(0, 100)}, ("level",)),
    "open_application": entry("tools.app_tools", "open_application", "Mở ứng dụng hoặc alias được phép.", {"app_name": text()}, ("app_name",)),
    "search_file": entry("tools.file_tools", "search_file", "Tìm tên file trong thư mục được phép.", {"query": text(), "max_results": integer(1, 100)}, ("query",)),
    "open_project": entry("tools.project_tools", "open_project", "Mở project hoặc alias đã lưu.", {"name": text()}, ("name",)),
    "open_last_project": entry("tools.project_tools", "open_last_project", "Mở project lần trước, có thể lọc theo loại.", {"project_type": text()}),
    "get_alias": entry("memory.memory_service", "get_alias", "Tra cứu alias.", {"alias": text()}, ("alias",)),
    "list_aliases": entry("memory.memory_service", "list_aliases", "Xem aliases."),
    "list_projects": entry("memory.memory_service", "list_projects", "Xem projects."),
    "refresh_file_index": entry("memory.file_index", "refresh_file_index", "Cập nhật chỉ mục metadata trong các thư mục được phép; không đọc nội dung tài liệu."),
    "read_document": entry("tools.document_tools", "read_document", "Đọc TXT/MD/PDF/DOCX được người dùng chọn bằng đường dẫn tuyệt đối; tối đa 10 MB.", {"path": text(), "max_chars": integer(100, 20000)}, ("path",)),
    "summarize_document": entry("tools.document_tools", "summarize_document", "Tóm tắt tài liệu người dùng chọn bằng LLM local. Cần đường dẫn tuyệt đối; không đoán đường dẫn.", {"path": text()}, ("path",)),
}
for name, description, props, required in [
    ("save_alias", "Thêm hoặc sửa alias sau xác nhận.", {"alias": text(), "target_type": {"type": "string", "enum": ["application", "project"]}, "target_value": text()}, ("alias", "target_type", "target_value")),
    ("save_project", "Thêm hoặc sửa project sau xác nhận. path là thư mục có thật.", {"name": text(), "path": text(), "project_type": text()}, ("name", "path")),
    ("delete_alias", "Xóa alias sau xác nhận.", {"alias": text()}, ("alias",)),
    ("delete_project", "Xóa project khỏi bộ nhớ sau xác nhận, không xóa file.", {"name": text()}, ("name",)),
    ("delete_memory", "Xóa mục nhớ sau xác nhận.", {"key": text()}, ("key",)),
    ("clear_tool_history", "Xóa lịch sử công cụ sau xác nhận.", {}, ()),
]:
    TOOL_REGISTRY[name] = entry("memory.memory_service", name, description, props, required, "CONFIRM")
