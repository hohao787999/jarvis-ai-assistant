# Tiến độ Jarvis ngày 08 tháng 09 năm 2026

Mốc triển khai hiện tại là M6. Giao diện desktop và khả năng dừng đã triển khai; nhận tên Jarvis qua mic thật chưa nghiệm thu thành công.

| Mốc | Trạng thái | Còn lại |
| --- | --- | --- |
| M1 Chat local | Khởi động và chat Ollama đã kiểm tra thành công | Theo dõi lỗi trong sử dụng |
| M2 Tool calling | Registry, schema, quyền và lỗi đã kiểm thử | Thử lại tác vụ Windows thực sau mỗi thay đổi liên quan |
| M3 Giọng nói | Cài giọng An, phát thử thành công và người dùng xác nhận | Mic có tín hiệu rất nhỏ; cần đo lại STT và độ trễ trọn luồng |
| M4 Bộ nhớ | Alias/project và project lần trước đã kiểm thử trên SQLite tạm | Nghiệm thu bằng project người dùng chọn |
| M5 File intelligence | Có chỉ mục metadata và đọc/tóm tắt TXT/MD/PDF/DOCX, phạm vi thư mục và giới hạn tài nguyên | Người dùng chọn thư mục/tài liệu thực để nghiệm thu; chưa OCR |
| M6 Trải nghiệm | Có UI/tray, icon tự thiết kế, Ctrl+Alt+J gọi và Ctrl+Alt+K dừng, bật/tắt mic, tùy chọn startup mặc định tắt | Nhận Jarvis bằng tệp tổng hợp thành công; thử mic 20 giây chưa nhận được; cần nghiệm thu giọng thật và độ trễ |

Thứ tự tiếp theo: dùng thử desktop với văn bản; điều chỉnh mic và nghiệm thu gọi Jarvis, Whisper, giọng An trọn luồng; nghiệm thu M5 với tài liệu thật được chọn. Người dùng đã duyệt cả phím tắt và gọi giọng nói, tùy chọn tự chạy mặc định tắt. Mỗi lần mở ứng dụng, wake word mặc định tắt; chỉ bật nghe khi người dùng chọn trên giao diện. Chưa mở rộng quyền truy cập thư mục hay dịch vụ bên ngoài.

Các thay đổi M5 được kiểm thử bằng thư mục và database tạm; không tự lập chỉ mục toàn bộ máy. Các giới hạn cụ thể và câu lệnh sử dụng nằm trong README. Kết quả kiểm thử mới nhất nằm trong output/VALIDATION.md.
