# Tiến độ Jarvis ngày 08 tháng 09 năm 2026

Mốc triển khai hiện tại là M5. Lõi, bộ nhớ và chức năng TTS đã có kiểm thử; không coi việc hoàn thành mã nguồn là nghiệm thu toàn bộ trải nghiệm trên máy.

| Mốc | Trạng thái | Còn lại |
| --- | --- | --- |
| M1 Chat local | Khởi động và chat Ollama đã kiểm tra thành công | Theo dõi lỗi trong sử dụng |
| M2 Tool calling | Registry, schema, quyền và lỗi đã kiểm thử | Thử lại tác vụ Windows thực sau mỗi thay đổi liên quan |
| M3 Giọng nói | Cài giọng An, phát thử thành công và người dùng xác nhận | Mic có tín hiệu rất nhỏ; cần đo lại STT và độ trễ trọn luồng |
| M4 Bộ nhớ | Alias/project và project lần trước đã kiểm thử trên SQLite tạm | Nghiệm thu bằng project người dùng chọn |
| M5 File intelligence | Có chỉ mục metadata và đọc/tóm tắt TXT/MD/PDF/DOCX, phạm vi thư mục và giới hạn tài nguyên | Người dùng chọn thư mục/tài liệu thực để nghiệm thu; chưa OCR |
| M6 Trải nghiệm | Chưa triển khai | UI/tray, nút dừng độc lập, bật/tắt mic; wake word sau khi voice ổn định |

Thứ tự tiếp theo: nghiệm thu M5 với tài liệu thật được chọn; xử lý chất lượng mic và thử giọng nói trọn luồng; sau đó triển khai UI/tray và khả năng dừng cho M6. Không bật nghe liên tục hoặc chạy cùng Windows trước khi người dùng duyệt.

Các thay đổi M5 được kiểm thử bằng thư mục và database tạm; không tự lập chỉ mục toàn bộ máy. Các giới hạn cụ thể và câu lệnh sử dụng nằm trong README. Kết quả kiểm thử mới nhất nằm trong output/VALIDATION.md.
