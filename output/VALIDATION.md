# Kết quả kiểm tra ngày 07 tháng 09 năm 2026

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
