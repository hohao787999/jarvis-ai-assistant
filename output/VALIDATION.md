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

## M7 trình duyệt ngày 08 tháng 09 năm 2026

- 77 kiểm thử tự động đạt; pip check không có xung đột thư viện.
- Edge thật với trang mẫu: mở, nhập theo nhãn, bấm theo tên, đọc kết quả và chặn liên kết ngoài phạm vi đều đạt.
- Đọc bài Wikipedia người dùng chọn qua named pipe và Edge riêng: thành công, 46.316 ký tự qua nhiều đoạn; không tự gửi/sửa nội dung Wikipedia.
- Lượt đầu kiểm tra toàn luồng phát hiện Ollama không chạy. Sau khởi động lại Ollama đã cài, model đề xuất browser_open, đối chiếu/xác nhận chính xác URL người dùng đã cấp, worker mở Edge và trả nội dung thành công.
- Dừng phiên thật kết thúc toàn bộ tiến trình Edge do phiên thử tạo trong 0,149 giây ở lượt đo; đây không phải cam kết thời gian mọi tình huống.
- Kiểm thử xác nhận bị từ chối không gọi trình duyệt, URL ngoài phạm vi/sai giao thức, URL đã đổi, mục tiêu trùng, trường mật khẩu/tệp, chế độ chỉ đọc, phân trang, chặn mã tùy ý và phân biệt thao tác đã xong với lỗi đọc kết quả.
- Chỉ vi.wikipedia.org được cấp quyền cho ứng dụng; quyền Git được ghi nhận cho D:\AI_Assistant nhưng chưa đăng ký công cụ Git. Chưa triển khai semantic search, vision, IoT hoặc luồng tự động nhiều bước.

## Cập nhật 4 hạng mục cải tiến ngày 08 tháng 09 năm 2026

- **87 kiểm thử tự động đạt** (`python -X utf8 -B -m unittest discover -s tests -v`); pip check sạch sẽ.
- **Hạng mục 1 (Mic & Giọng nói):** Bổ sung đo năng lượng RMS/Peak và Auto-Gain an toàn (tối đa 10x, trần 0.99 chống clipping); hỗ trợ ngưỡng nhận diện wake word linh hoạt (Confidence 0.40) và biến thể phát âm trong `wake_listener.ps1`; Whisper kiểm tra âm thanh rỗng trước khi chuyển văn bản.
- **Hạng mục 2 (Git Tools):** Đăng ký `tools/git_tools.py` với `git_status`, `git_log`, `git_branch`, `git_diff` (mức `SAFE`) và `git_commit` (mức `CONFIRM`); giới hạn chặt chẽ trong `git.allowed_repositories` (`D:\AI_Assistant`), ngăn chặn path traversal.
- **Hạng mục 3 (Tài liệu & OCR):** Mở rộng đọc `.json`, `.csv`, `.log`; tích hợp WinRT OCR offline qua `Windows.Media.Ocr` cho ảnh và PDF scan không có text layer.
- **Hạng mục 4 (Mở rộng Trình duyệt):** Bổ sung `browser_inspect` quét nút/liên kết/ô nhập thực tế và `browser_navigate` (`back`, `forward`, `reload`) an toàn trên phiên Edge riêng.

## Cập nhật Gói Tối ưu Độ trễ ngày 08 tháng 09 năm 2026

- **89 kiểm thử tự động đạt** (`python -X utf8 -B -m unittest discover -s tests -v`); 100% cú pháp sạch.
- **Tối ưu Mic với VAD:** Tích hợp `InputStream` chunk 100ms trong `voice/microphone.py`, tự động ngắt ghi âm sau 0.8s im lặng khi dứt lời; có fallback an toàn cho mock tests.
- **Tối ưu Ollama Keep-Alive & Client Pooling:** Cấu hình `keep_alive="15m"` trong `config/settings.json` và `brain/llm.py` để giữ model trên VRAM GPU RTX 3050; tái sử dụng singleton client giúp giảm độ trễ socket.
- **Streaming TTS & Sentence Buffer:** Bổ sung `StreamingSentenceExtractor` và `StreamingSpeaker` trong `voice/text_to_speech.py`, tích hợp vào `brain/agent.py` và `voice/pipeline.py` để phát âm thanh câu đầu tiên ngay khi sinh ra.



## 10/09/2026 — Khắc phục audit

129/129 bài kiểm thử đạt; pip check không báo xung đột. Git external diff không chạy trong repository giả lập; Edge inspect/fill qua placeholder thành công; fetch trì hoãn vẫn được xử lý lúc broker rảnh. Jarvis.exe xử lý toán qua pipe và đọc cấu hình browser bên ngoài _internal. Đối chiếu bytecode 44 module đóng gói với nguồn: không khác biệt. Chi tiết, thay đổi hành vi và giới hạn: FIXES_JARVIS_2026-09-10.md.

## 17/09/2026 — Tối ưu phản hồi 1.0.2

133 kiểm thử tự động đạt, pip check không báo xung đột. Thử chế độ tắt suy luận hoàn toàn phát hiện đoán sai ở yêu cầu mơ hồ; bản cuối chuyển sang auto, giữ suy luận cho nhóm này và phân tích phức tạp. Bốn tình huống nghiệm thu auto đều đúng cấu trúc và hành vi kỳ vọng; không thực thi công cụ, không bật mic/loa. Xem PERFORMANCE_2026-09-17.md và LATENCY_AUTO_2026-09-17.json. Không suy rộng kết quả bốn mẫu thành bảo đảm độ chính xác tổng quát.
