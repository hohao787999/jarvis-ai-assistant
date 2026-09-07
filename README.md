# Jarvis trên Windows

Trợ lý local nhận văn bản hoặc từng lượt giọng nói, gọi công cụ Python có kiểm tra tham số và quyền. Cấu hình model trong `config/settings.json`; Ollama dùng địa chỉ loopback `127.0.0.1:11434`.

## Chạy

Từ thư mục dự án trong PowerShell:

```powershell
.\.venv\Scripts\python.exe -X utf8 main.py
.\.venv\Scripts\python.exe -X utf8 main.py --voice
.\.venv\Scripts\python.exe -X utf8 manage_memory.py
```

Chế độ voice: nhấn Enter để bắt đầu ghi 5 giây. Microphone tắt trong lúc xử lý và đọc phản hồi. Nhập `text` để chuyển về văn bản; `exit` hoặc Ctrl+C để dừng. Ctrl+C hủy ở điểm Python xử lý được tín hiệu; không hoàn tác công cụ đã chạy, và thư viện native đang bận có thể phản hồi chậm.

TTS dùng Windows SAPI offline. Mặc định yêu cầu giọng tiếng Việt (mã 42A); có thể chọn tên giọng đã cài qua `voice.voice_name`. Nếu chưa có giọng tương thích, ứng dụng vẫn in văn bản và báo rõ lỗi TTS. Không tự cài hoặc tải giọng. Whisper có thể cần tải model lần đầu; chỉ khởi tạo khi người dùng bắt đầu lượt nói.

## Quyền và bộ nhớ

Registry duy nhất: `brain/tool_registry.py`. Mỗi công cụ có schema và quyền. SAFE được chạy; CONFIRM chỉ chạy khi giao diện hiển thị đúng tham số và người dùng nhập `YES`; quyền lạ và BLOCK luôn bị chặn. Model không thể gửi tham số tự cấp quyền.

Thêm/sửa alias và project qua `manage_memory.py` hoặc yêu cầu trong chat. Alias ứng dụng chỉ trỏ đến allowlist; alias project trỏ tới project đã lưu. Đường dẫn project phải tuyệt đối và tồn tại. Xóa project khỏi bộ nhớ không xóa thư mục. Thêm/sửa dùng tên cũ để cập nhật; không đổi tên bản ghi.

SQLite lưu ở `memory/memory.db`; khởi tạo bởi giao diện. Không commit database, log, ghi âm hoặc bản sao lưu. Nhật ký vận hành chỉ lưu loại sự kiện, trạng thái, độ dài yêu cầu; lịch sử tool che giá trị tham số. Dữ liệu log cũ không bị tự xóa. Xóa lịch sử sẽ tạo một bản ghi audit cho chính thao tác xóa.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
```

Các kiểm thử tự động dùng SQLite tạm, công cụ và mic/loa giả lập. Các file `test_*.py` ở thư mục gốc là chẩn đoán thủ công cũ; chỉ chạy riêng khi chủ động thử vì chúng có thể mở ứng dụng, ghi âm hoặc sửa dữ liệu mẫu. Import chúng không tự chạy tác vụ.

Chưa nghiệm thu thực tế mic, Whisper và loa; cần người dùng kiểm tra trên máy. Chưa có index tài liệu, wake word, tray/UI hoặc cơ chế dừng khẩn cấp độc lập. Xem kế hoạch cập nhật trong `output` để theo dõi các mốc còn lại.
