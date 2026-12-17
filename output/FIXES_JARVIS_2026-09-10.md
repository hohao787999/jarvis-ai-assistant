# Kết quả sửa lỗi Jarvis — 10/09/2026

Phạm vi: 14 mục trong AUDIT_JARVIS_2026-09-10.md, đã được người dùng duyệt. Các thay đổi có sẵn trong workspace được giữ lại. Không bật mic, phát loa, chụp màn hình thật hoặc mở rộng quyền website/repository trong lượt sửa này.

| Mục | Thay đổi | Bằng chứng |
| --- | --- | --- |
| 1. Cập nhật | Chỉ nhận bộ cài từ release của D:\AI_Assistant có biên nhận build riêng trong config; kiểm tra phiên bản, định dạng EXE và SHA-256. Chặn hạ phiên bản, bỏ quét Downloads và so sánh mtime. Mở trình cài đặt có giao diện, bỏ taskkill và script cmd ghép chuỗi. | Kiểm thử bộ cài giả, sửa nội dung sau build, hạ phiên bản, build lỗi và không thực thi tệp ngoài nguồn được chọn. |
| 2. Git | Chỉ đúng repository được cấp quyền; chặn gitdir ngoài phạm vi. Tắt external diff, textconv, fsmonitor, hooks, ký commit và các clean/process filter đã cấu hình; lọc biến môi trường GIT. | Repository tạm có diff.external: chỉ trả diff, không chạy helper. Kiểm thử quyền repository con và staged. |
| 3. Bộ cài | Payload chỉ EXE và _internal; config gốc chỉ tạo nếu chưa có và không xóa khi gỡ. Không đóng mọi tiến trình tên Jarvis; dùng cơ chế đóng ứng dụng của Inno Setup. | Đọc cấu hình installer, biên dịch Inno thành công. Chưa thử nâng cấp trên dữ liệu bản cài thật. |
| 4. Đường dẫn frozen | Git, trình duyệt và mic/worker dùng đường dẫn chung ngoài _internal cho dữ liệu thay đổi. Khôi phục pipe stdin/stdout cho executable Windows không có console. | Jarvis.exe xử lý toán thành công; broker đọc cấu hình browser.enabled bên ngoài _internal trong bản thử riêng. |
| 5. TTS JSON | Dùng bộ giải mã JSON chuẩn, xử lý Unicode và surrogate pair, không mất nội dung ở ranh giới chunk. Không đọc tool arguments hoặc JSON chưa hoàn chỉnh. Không tự chuyển sang giọng không đúng; thông báo lỗi/timeout và dọn hàng đợi. | Thử mọi vị trí chia chunk, đổi thứ tự trường, tiếng Việt và emoji; toàn bộ phát âm dùng mock. |
| 6. Toán | Hỗ trợ bình phương/lập phương đặt trước hoặc sau số; sửa đáp án kiểm thử sai. Giữ chính xác số nguyên lớn bằng Decimal; giới hạn độ phức tạp biểu thức. | 1 tỉ 250k bình phương = 1.000.500.062.500.000.000; thử số nguyên vượt độ chính xác float. |
| 7. Ô nhập trình duyệt | Cùng hỗ trợ label, placeholder và name; hợp nhất mục tiêu, từ chối nếu không duy nhất. Giữ xác nhận, đối chiếu URL và chặn trường nhạy cảm. | Edge headless với ô placeholder Search: inspect rồi fill thành công. |
| 8. Schema | Boolean phải đúng True/False; không nhận chuỗi, số, null hoặc object; kiểu chưa hỗ trợ bị từ chối. Kiểm tra độ dài chuỗi. | Các bài hồi quy boolean và bộ kiểm thử schema. |
| 9. OCR | Lỗi tiến trình/timeout được báo lỗi riêng, kết quả rỗng thành công vẫn được phân biệt. | Mock OCR mã lỗi, timeout, OCR rỗng và screen OCR lỗi. |
| 10. Callback build | Chuyển thông báo qua queue để Tk xử lý ở luồng giao diện; không giữ biến exception đã bị Python xóa; luôn trả lại trạng thái nút cập nhật. | Mô phỏng build lỗi và xử lý sự kiện trì hoãn. |
| 11. Broker trình duyệt | Nhận IPC ở thread riêng, tiếp tục bơm sự kiện Playwright khi rảnh. Tk không chờ READY 5 giây; caller có timeout, hủy yêu cầu chưa gửi khi quá hạn. | Trang giả lập có fetch sau 300 ms chạy khi không có lệnh mới. Đo một lượt start khoảng 0,010 giây, không phải cam kết hiệu năng. |
| 12. Dữ liệu test | Bài teach/memory tạo SQLite riêng và dọn sau mỗi bài; không dùng DB người dùng. | Toàn bộ suite chạy với fixture riêng. Không khẳng định phục hồi giá trị đã bị lần audit trước ghi/xóa nếu trước đó có trùng khóa. |
| 13. Startup | Installer và UI cùng dùng HKCU Run/JarvisPersonalAssistant. Nhận diện shortcut Startup cũ đúng đích; chỉ xóa/migrate khi người dùng thao tác checkbox. | Mock kiểm tra đọc không ghi, nhận diện shortcut và tắt startup. Không thay lựa chọn startup thật trong lượt sửa. |
| 14. Build | Kiểm tra mã thoát từng lệnh native, thư mục đóng gói mới mỗi lượt, kiểm tra exe/config trước Inno, chỉ ghi biên nhận sau build thành công. Không tự pip install khi cập nhật. | Build + smoke test bắt buộc; đối chiếu bytecode 44 module đóng gói với nguồn: không khác biệt. |

## Nghiệm thu

- 129/129 kiểm thử tự động đạt; `pip check`: No broken requirements found.
- Git và Edge headless dùng repository/trang giả lập, không thao tác website hoặc tài khoản cá nhân.
- Jarvis.exe thử chạy worker qua pipe, không phát âm, trả đúng phép tính; browser broker dùng đúng cấu hình ngoài _internal.
- Bộ cài mới: `D:\AI_Assistant\release\Jarvis-Setup-1.0.1.exe`. Chưa ghi đè ứng dụng đang cài trong LocalAppData.
- Giọng An, mic và wake word vẫn cần nghiệm thu sử dụng thật riêng; kết quả mock không thay thế nghiệm thu âm thanh.

## Giới hạn và thay đổi hành vi cần biết

- TTS chờ JSON hoàn chỉnh rồi xếp các câu để đọc. Cách này sửa lỗi Unicode, chunk và tránh đọc nhầm tool arguments, nhưng câu đầu có thể phát muộn hơn cách đọc JSON chưa hoàn chỉnh.
- Biên nhận SHA-256 xác minh tính toàn vẹn so với lần build cục bộ, không phải chữ ký nhà phát hành. Workspace D:\AI_Assistant là nguồn tin cậy đã được người dùng cấp quyền; chưa có kênh cập nhật Internet có chữ ký.
- Cập nhật mở cửa sổ Inno Setup để thể hiện tiến trình/lỗi. Không còn hứa tự đóng và tự khởi động lại sau vài giây; người dùng hoàn tất trong trình cài đặt.
- Các bài kiểm thử và rà soát giảm rủi ro đã phát hiện; không bảo đảm phần mềm sẽ không có lỗi mới trong mọi tình huống tương lai.
