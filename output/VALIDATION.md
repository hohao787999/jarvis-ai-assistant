# Kết quả kiểm tra ngày 07 tháng 09 năm 2026

## Cập nhật ngày 08 tháng 09 năm 2026

### M6 desktop

- 66 kiểm thử tự động đạt; pip check không có xung đột thư viện.
- Lượt chat văn bản qua Controller → worker → Ollama thật trả lời “Chào bạn!”, success true, tiến trình thoát 0; không dùng mic hoặc loa.
- Đã mở UI thực, kiểm tra khay, hiện cửa sổ và dừng qua WM_HOTKEY gửi riêng tới luồng phím tắt của ứng dụng; không giả lập bàn phím vào ứng dụng khác. Không có lỗi callback Tk.
- Có kiểm thử từ chối xác nhận cũ, bỏ kết quả cũ, không bật mic từ callback wake sau Dừng, cleanup ghi âm, cấu hình startup không tự ghi Registry và callback quyền trong worker.
- Kiểm tra thêm tiến trình thật đang chờ 30 giây bằng dữ liệu giả lập: Dừng kết thúc trong 0,006 giây, tệp ghi âm giả được xóa và xác nhận cũ bị từ chối. Con số này là một lượt đo, không phải cam kết độ trễ mọi tình huống.
- Bộ nhận Windows System.Speech nhận Hey Jarvis từ tệp TTS David tổng hợp. Mic thật được phép thử tối đa 20 giây, kết quả chưa nhận Jarvis và mic đã tắt. Chưa nghiệm thu chất lượng wake word/Whisper trên giọng thật.
- Startup thực tế vẫn tắt; chưa thử đăng nhập lại Windows. Kiểm tra phím tắt bằng thông điệp nội bộ không thay thế hoàn toàn thao tác bàn phím thật của người dùng.
- Icon PNG/ICO tự vẽ từ mã ở ui/assets.py. UI chạy công việc ở tiến trình riêng; Dừng không đóng ứng dụng người dùng đã mở qua công cụ.

### M5 và giọng An

- 58 kiểm thử tự động đạt sau tích hợp giọng An và M5.
- Giọng An được cài từ Windows, phát thử bằng Jarvis thành công và người dùng xác nhận nghe được. Mic còn có tín hiệu rất nhỏ; chưa nghiệm thu STT.
- M5 kiểm tra đọc TXT/MD, nội dung chính DOCX gồm bảng, PDF có lớp chữ; chặn ngoài phạm vi, file quá lớn, báo cắt nội dung và timeout. PDF không có chữ báo chưa hỗ trợ OCR.
- Chỉ mục kiểm thử tính nguyên tử khi cập nhật lỗi, thay đổi thư mục cho phép, file bị xóa, file mới và việc chỉ lưu metadata.
- Tóm tắt không có quyền gọi tool; output dạng tool call bị từ chối. Đã tóm tắt thành công tài liệu mẫu qua Ollama local thực tế.
- Chữ ký mọi công cụ khớp schema. Dữ liệu thử nằm trong thư mục và database tạm; không tự quét tài liệu cá nhân.

## Kết quả nền ngày 07 tháng 09

- 36 kiểm thử tự động đạt: `python -X utf8 -B -m unittest discover -s tests -v`.
- Nạp registry/schema thành công; mọi tên tham số và tham số bắt buộc khớp chữ ký hàm thực thi.
- Phân tích cú pháp toàn bộ mã Python dự án thành công.
- Khởi động `main.py` và nhập `exit`: mã thoát 0.
- Gọi Ollama local bằng client mới: trả JSON `{"type":"message","content":"OK"}` hợp lệ.
- SHA-256 database cá nhân giống bản sao lưu trước thay đổi. Bộ kiểm thử memory dùng SQLite trong thư mục tạm riêng.
- Mic và loa chỉ kiểm thử giả lập theo lựa chọn của người dùng. Chưa xác nhận chất lượng Whisper, giọng SAPI tiếng Việt đã cài, độ trễ hoặc tác vụ mở app trên thiết bị thực sau sửa.
- Tài liệu Word được xuất bằng Word cài sẵn do runtime thiếu LibreOffice trên Windows; PDF được chuyển thành PNG để kiểm tra bố cục. Bản gốc trong Downloads không bị ghi đè.

Các lỗi phát hiện và đã sửa trong quá trình kiểm thử gồm quyền CONFIRM bị bỏ qua, registry không nạp được, tham số lệch schema, trạng thái thất bại bị báo thành công và lỗi xuất tiếng Việt khi terminal không dùng UTF-8.

Chạy và kiểm tra mic/loa theo README. Việc vượt qua bộ kiểm thử không phải cam kết mọi tình huống đều không có lỗi.
