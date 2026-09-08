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

TTS dùng Windows SAPI offline. Máy đã cài giọng An và cấu hình `voice.voice_name` là `Microsoft An - Vietnamese (Vietnam)`. Jarvis đọc thêm token OneCore để thấy giọng này; không sao chép hay sửa Registry. Có thể chọn tên giọng đã cài khác qua `voice.voice_name`. Nếu thiếu giọng trên máy khác, ứng dụng vẫn in văn bản và báo rõ lỗi TTS. Ứng dụng không tự cài hoặc tải giọng. Whisper có thể cần tải model lần đầu; chỉ khởi tạo khi người dùng bắt đầu lượt nói.

## Quyền và bộ nhớ

Registry duy nhất: `brain/tool_registry.py`. Mỗi công cụ có schema và quyền. SAFE được chạy; CONFIRM chỉ chạy khi giao diện hiển thị đúng tham số và người dùng nhập `YES`; quyền lạ và BLOCK luôn bị chặn. Model không thể gửi tham số tự cấp quyền.

Thêm/sửa alias và project qua `manage_memory.py` hoặc yêu cầu trong chat. Alias ứng dụng chỉ trỏ đến allowlist; alias project trỏ tới project đã lưu. Đường dẫn project phải tuyệt đối và tồn tại. Xóa project khỏi bộ nhớ không xóa thư mục. Thêm/sửa dùng tên cũ để cập nhật; không đổi tên bản ghi.

SQLite lưu ở `memory/memory.db`; khởi tạo bởi giao diện. Không commit database, log, ghi âm hoặc bản sao lưu. Nhật ký vận hành chỉ lưu loại sự kiện, trạng thái, độ dài yêu cầu; lịch sử tool che giá trị tham số. Dữ liệu log cũ không bị tự xóa. Xóa lịch sử sẽ tạo một bản ghi audit cho chính thao tác xóa.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
```

Các kiểm thử tự động dùng SQLite tạm, công cụ và mic/loa giả lập. Các file `test_*.py` ở thư mục gốc là chẩn đoán thủ công cũ; chỉ chạy riêng khi chủ động thử vì chúng có thể mở ứng dụng, ghi âm hoặc sửa dữ liệu mẫu. Import chúng không tự chạy tác vụ.

Giọng An đã phát thử thành công và được người dùng xác nhận nghe được. Mic đã thu được tín hiệu nhưng rất nhỏ; chất lượng nhận dạng Whisper và luồng nói trọn vẹn còn cần nghiệm thu. Giao diện M6 và giới hạn nghiệm thu được mô tả bên dưới.

## M6 giao diện desktop

Nhấp đúp `Jarvis.vbs` trong thư mục dự án, hoặc chạy `.\.venv\Scripts\pythonw.exe desktop.py`. Cần Windows, môi trường Python đã cài requirements và Ollama cho chat. Mỗi lần chỉ chạy một cửa sổ desktop.

- Ctrl+Alt+J: hiện cửa sổ và icon Jarvis nổi do dự án tự thiết kế. Có thể kéo icon, bấm để mở cửa sổ, bấm chuột phải để dừng.
- Ctrl+Alt+K, Escape trong cửa sổ, hoặc Dừng ngay: ngắt tiến trình xử lý, phát giọng và bộ nghe. Không hoàn tác thao tác đã thực hiện. Ứng dụng được công cụ mở trước đó vẫn giữ nguyên.
- Nhập văn bản rồi Gửi; tắt Đọc phản hồi nếu chỉ muốn chữ. Công cụ CONFIRM hiển thị tham số và nút Xác nhận thao tác/Hủy; dừng làm vô hiệu xác nhận cũ.
- Nói với Jarvis: thu 5 giây khi trạng thái hiện Đang nghe bạn. Bỏ Cho phép mic sẽ dừng lượt giọng đang chạy và tắt bộ nghe.
- Bật gọi Jarvis bằng giọng nói: nghe offline qua Windows System.Speech, nhận Jarvis/Hey Jarvis rồi mở một lượt nói. Chờ trạng thái Đang nghe bạn trước khi ra lệnh. Bộ nghe tạm dừng khi xử lý hoặc phát giọng để tránh tự kích hoạt. Mặc định tắt mỗi lần mở app.
- Tự chạy cùng Windows: mặc định tắt; chỉ thay đổi mục JarvisPersonalAssistant trong HKCU Run khi bạn chọn. Khi bật, lần đăng nhập sau mở ẩn ở khay, wake word vẫn tắt.
- Nút Ẩn/đóng cửa sổ đưa ứng dụng về khay; Thoát kết thúc ứng dụng. Nếu phím tắt bị ứng dụng khác giữ, dùng icon khay hoặc nút trên cửa sổ.

Bộ nhận tên cần bộ nhận tiếng Anh Windows đã có trên máy này; câu lệnh tiếng Việt dùng Whisper và phản hồi dùng An. Chưa tải thêm mô hình wake word hoặc đăng ký dịch vụ. Mẫu Hey Jarvis tổng hợp nhận thành công; lượt mic thật tối đa 20 giây ngày 08/09 chưa nhận được tên gọi, đã tự tắt. Chưa coi gọi bằng giọng thật là đã nghiệm thu. Không lưu âm thanh của bộ nghe; tệp ghi câu lệnh nằm trong temp và được xóa sau lượt hoặc khi dừng bình thường qua giao diện.

## M5 tìm và đọc tài liệu

Trong chat có thể yêu cầu:

- “Cập nhật chỉ mục file.”
- “Tìm file kế hoạch.”
- “Đọc tài liệu C:\\Users\\TEN_NGUOI_DUNG\\Documents\\ke_hoach.docx.”
- “Tóm tắt tài liệu C:\\Users\\TEN_NGUOI_DUNG\\Documents\\ke_hoach.pdf.”

Thay đường dẫn ví dụ bằng file thật trong phạm vi cho phép. Khi chỉ có tên file, tìm trước rồi cung cấp đường dẫn kết quả để đọc/tóm tắt. Mỗi lượt chat chỉ gọi một tool, chưa tự nối nhiều bước.

Mặc định phạm vi là Desktop, Documents và Downloads của tài khoản đang chạy. Có thể đặt `files.allowed_directories` trong `config/settings.json` thành danh sách đường dẫn tuyệt đối; danh sách rỗng chặn toàn bộ truy cập file. Chỉ người vận hành sửa cấu hình này, model không có tool mở rộng phạm vi. Đường dẫn được chuẩn hóa, kiểm tra sau khi giải liên kết; loại `.git`, `.venv`, `__pycache__`, `node_modules` và bỏ qua symlink/junction khi quét.

Chỉ mục `memory/file_index.db` chỉ lưu tên, đường dẫn, phần mở rộng, kích thước và thời điểm sửa. Cập nhật theo yêu cầu, tối đa 100.000 file hoặc 30 giây; nếu lỗi/quá giới hạn thì giữ bản cũ. File mới/đổi tên cần cập nhật lại. Khi chưa có chỉ mục phù hợp, tìm kiếm quét trong phạm vi được phép. Chưa bật quét nền hay quét file cá nhân tự động.

Đọc TXT/MD UTF-8 hoặc UTF-16 có BOM, DOCX (nội dung chính gồm bảng), PDF có lớp chữ. File tối đa 10 MB, nội dung Word giải nén tối đa 20 MB, PDF tối đa 50 trang; trả tối đa 20.000 ký tự (mặc định 12.000). Bộ đọc có timeout 15 giây và chạy riêng. Chưa OCR, chưa đọc PDF có mật khẩu, chú thích/footnote/header Word hoặc file `.doc` cũ. Nếu chỉ đọc một phần, phản hồi có thông báo.

Tóm tắt gửi tối đa 12.000 ký tự tới Ollama local. Tài liệu được coi là dữ liệu, không phải chỉ dẫn; lượt tóm tắt không được cấp tool và không thực thi output dạng tool call. Không lưu nội dung tài liệu trong chỉ mục hoặc audit.
