# Tối ưu phản hồi Jarvis — 17/09/2026

Bản mã: 1.0.2. Model giữ nguyên qwen3:4b-q4_K_M; không tải model hoặc dùng dịch vụ trả phí. Ollama hiện tải toàn bộ khoảng 3,30 GB model lên RTX 3050 Laptop GPU, context 4096. Số đo chỉ đại diện cho máy và các lượt thử này.

## Nguyên nhân và sửa đổi

Qwen3 mặc định sinh reasoning trước cả các yêu cầu đơn giản. Lần nạp model đầu trong phép thử mất 8,968 giây. Khi đã nạp, suy luận vẫn làm chậm việc tạo JSON phản hồi hoặc chọn công cụ.

`llm.think` mặc định `auto`: tắt reasoning cho yêu cầu thông thường, giữ reasoning khi phát hiện yêu cầu phân tích/chứng minh/so sánh/chi tiết hoặc tham chiếu mơ hồ tới dự án, tệp, thư mục, ứng dụng. Có thể đặt true để luôn suy luận hoặc false để luôn dùng chế độ nhanh. Chính sách auto là heuristic, không bảo đảm hiểu đúng mọi câu mơ hồ.

Cả luồng streaming và không streaming dùng cùng chính sách. Giữ nguyên model, nhiệt độ 0, JSON, schema, cơ chế xác nhận, giọng An và phạm vi truy cập. Model khác Qwen3 không bị gửi tham số think không phù hợp. Config cũ thiếu trường think dùng auto mặc định.

## Đo với prompt đầy đủ, không thực thi công cụ

| Tình huống | Suy luận luôn bật | Tự động (lượt nghiệm thu) | Kết quả |
| --- | ---: | ---: | --- |
| Xin chào | 5,269 giây | 2,243 giây | JSON message hợp lệ |
| Xem Git D:\AI_Assistant | 3,805 giây | 0,680 giây | git_status đúng tham số |
| Đọc trang hiện tại | 6,739 giây | 0,505 giây | browser_read đúng |
| Mở dự án đó | 7,103 giây | 4,640 giây | Hỏi lại tên dự án |

Lượt tắt reasoning hoàn toàn thất bại ở câu mơ hồ (model đoán dự án), nên không dùng làm chính sách cuối. Dữ liệu đầy đủ nằm trong LATENCY_2026-09-17.json và LATENCY_AUTO_2026-09-17.json. So sánh dùng model đã nạp, không tính thời gian thực thi Git/browser hay phát âm. Build có chạy đồng thời nên số đo có thể chịu tải nền; chưa đo phân vị p95 hoặc nhiều lần lặp. Đây là 4 tình huống kiểm tra có mục tiêu, không phải chứng minh độ chính xác tổng quát.

133/133 kiểm thử tự động đạt. Chưa thử mic/loa thật. Thời gian tới chữ đầu của API không đồng nghĩa thời gian UI hiển thị hoặc loa phát: ứng dụng vẫn chờ JSON đầy đủ trước khi đọc để tránh mất Unicode và đọc nhầm tool arguments.

## Sử dụng

Bộ cài dự kiến: release/Jarvis-Setup-1.0.2.exe. Chỉ coi build thành công khi smoke test worker/config và Inno hoàn tất. Bản cài mới giữ config và bộ nhớ hiện có. Thay đổi chỉ có hiệu lực trên bản đang dùng sau khi cài cập nhật; chưa cài ở thời điểm viết báo cáo này.

Lượt đầu sau khi model bị dỡ khỏi RAM/VRAM vẫn có thể chậm vì nạp model. keep_alive giữ 15 phút để tránh chiếm GPU vô thời hạn. Không tự thay driver GPU, quyền khởi động Windows hoặc dịch vụ Ollama.

Kiểm tra bản exe cuối: lời chào hoàn tất trong 3,251 giây tính cả khởi động worker, prompt và LLM, tắt âm thanh. 44 module trong exe khớp mã nguồn hiện tại. Dữ liệu: PACKAGED_LATENCY_2026-09-17.json. Đây là phép đo bản đóng gói trong staging, chưa phải bản đang cài trong LocalAppData.

Build cuối 1.0.2 đã hoàn tất, smoke test worker/config đạt, Inno thành công và biên nhận SHA-256 khớp bộ cài. Chưa cài đè bản hiện tại.

## Đã cài theo xác nhận của người dùng

17/09/2026: Cài thành công 1.0.2 tại %LOCALAPPDATA%\Programs\Jarvis. Windows ghi nhận DisplayVersion 1.0.2; không cần khởi động lại Windows. SHA-256 exe khớp bản đóng gói đã kiểm thử. Hai tệp cấu hình/bộ nhớ giữ nguyên hash trước và sau cập nhật, có sao lưu tại temp/upgrade-1.0.2-dc24cf04ea874da5a1a75ac5b5adfdde.

Kiểm tra trên bản đã cài, tắt âm thanh: lượt đầu khi model chưa nạp mất 9,959 giây; lượt kế tiếp 2,320 giây. Cả hai trả phản hồi thành công. Đã mở giao diện Jarvis để người dùng sử dụng. Dữ liệu đo: INSTALLED_1.0.2_VERIFICATION.json. Các ghi chú chưa cài phía trên mô tả giai đoạn trước cập nhật.
