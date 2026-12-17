# Kiểm tra Jarvis ngày 10 tháng 09 năm 2026

Đã kiểm tra mã hiện có, bộ kiểm thử, cấu hình đóng gói/cập nhật, nhật ký phát triển và nhật ký bản cài. Không sửa mã ứng dụng, không chạy bộ cài, không bật mic/loa hay chụp màn hình cá nhân. Các ca tái hiện bổ sung dùng mock, kho Git tạm và trang HTML giả lập trong Edge headless.

## Kết quả tổng quát

- `python -m unittest discover -s tests -q`: 119 ca, 118 đạt, 1 thất bại tại `test_run_agent_fast_paths`.
- `python -m pip check`: không có xung đột phụ thuộc được pip phát hiện.
- Tại lúc kiểm tra tiến trình, không thấy Jarvis/Ollama chạy. Không tự khởi động để thay đổi hiện trạng. Chat cần LLM sẽ lỗi kết nối nếu Ollama vẫn tắt.
- Nhật ký bản cài có `LLM response rejected` lúc 17:41:40 ngày 08/09; nhật ký phát triển có lỗi kết nối Ollama trước đó. Đây là bằng chứng lịch sử, không phải khẳng định ứng dụng đang crash ngày 10/09.
- Mã có nhiều thay đổi chưa commit và các thư mục build/dist/release. Kết luận áp dụng cho nội dung đã đọc, không chỉ commit cuối. Chưa chứng minh bản EXE đang cài đồng nhất với toàn bộ mã nguồn hiện tại.
- Không thể bảo đảm đã phát hiện mọi lỗi tương lai. Những mục chưa tái hiện thực tế được ghi rõ là rủi ro có điều kiện.

## Danh sách sửa đề xuất

### 1 P1 Bộ cập nhật chọn tệp không xác thực và nhầm phiên bản

**Đã tái hiện bằng tệp giả, không chạy tệp.** `find_latest_installer` chấp nhận tệp văn bản tên `Jarvis-Setup-0.1.0.exe`; `check_update` báo có bản mới chỉ vì thời gian sửa mới hơn. Không kiểm tra phiên bản, chữ ký, hash hoặc nguồn phát hành trước khi chọn/chạy. Downloads cũng nằm trong nguồn tìm kiếm.

Nguồn: [ui/updater.py](D:/AI_Assistant/ui/updater.py:30), [ui/updater.py](D:/AI_Assistant/ui/updater.py:62), [ui/updater.py](D:/AI_Assistant/ui/updater.py:116).

Hệ quả: cài nhầm bản cũ, tệp giả hoặc chương trình khác nếu người dùng xác nhận thông báo cập nhật chung. Đề xuất dùng manifest phiên bản, nguồn cố định, xác thực tính toàn vẹn/nguồn gốc, hiển thị đúng phiên bản và từ chối downgrade mặc định.

### 2 P1 Git chỉ đọc vẫn có thể chạy chương trình ngoài

**Đã tái hiện trong repository tạm.** Đặt `diff.external` trỏ đến helper chỉ in `AUDIT_EXTERNAL_DIFF_EXECUTED`; gọi `git_diff` trả chính dòng đó. Công cụ đăng ký SAFE nhưng Git đọc cấu hình và chạy helper. `shell=False` ở Python không ngăn Git tự gọi chương trình khác.

Nguồn: [tools/git_tools.py](D:/AI_Assistant/tools/git_tools.py:55), [tools/git_tools.py](D:/AI_Assistant/tools/git_tools.py:120), [brain/tool_registry.py](D:/AI_Assistant/brain/tool_registry.py:44).

Đề xuất vô hiệu external diff/textconv/fsmonitor/hooks không được duyệt, kiểm soát biến môi trường Git, kiểm tra repo/worktree thực và bảo đảm giới hạn output. Không dùng repository cá nhân để thử helper.

### 3 P1 Bộ cài có thể ghi đè cấu hình và đóng tiến trình quá rộng

**Xác định từ mã; chưa chạy nâng cấp phá hủy để thử.** Bộ cài chép toàn bộ `dist/Jarvis/*` với `ignoreversion`, gồm `config/settings.json`. Build luôn copy cấu hình phát triển vào dist. Vì vậy cập nhật có thể thay lựa chọn giọng, danh sách website hoặc phạm vi file đã lưu. Nếu dist chứa dữ liệu sinh trong lúc chạy, quy tắc wildcard cũng đưa dữ liệu đó vào bộ cài. `taskkill /f /im Jarvis.exe` đóng mọi tiến trình cùng tên, không giới hạn đường dẫn hoặc phiên.

Nguồn: [installer/Jarvis.iss](D:/AI_Assistant/installer/Jarvis.iss:33), [installer/Jarvis.iss](D:/AI_Assistant/installer/Jarvis.iss:50), [build_app.ps1](D:/AI_Assistant/build_app.ps1).

Đề xuất tách dữ liệu người dùng khỏi nội dung cài đặt, migration có backup, chỉ phân phối file được khai báo, giữ cấu hình hiện có và đóng đúng phiên thuộc ứng dụng.

### 4 P1 Bản đóng gói có hai nguồn cấu hình quyền khác nhau

**Xác định từ đường dẫn mã và cấu trúc bản cài; chưa thay cấu hình cá nhân để thử.** `paths.py` chọn cấu hình cạnh `Jarvis.exe`, nhưng browser/git tự tạo đường dẫn từ `__file__`. Với cấu trúc PyInstaller onedir hiện tại, các module nằm dưới `_internal`, nên chúng đọc bản cấu hình đóng gói thay vì cấu hình người dùng bên ngoài.

Nguồn: [paths.py](D:/AI_Assistant/paths.py:13), [tools/browser_engine.py](D:/AI_Assistant/tools/browser_engine.py:6), [tools/git_tools.py](D:/AI_Assistant/tools/git_tools.py:6), [Jarvis.spec](D:/AI_Assistant/Jarvis.spec).

Hệ quả có điều kiện: sửa/tắt quyền trong cấu hình ngoài nhưng browser/git không áp dụng, hoặc báo thiếu quyền dù đã cấp. Đề xuất tất cả module dùng chung bộ phân giải cấu hình và thêm kiểm thử bản EXE với hai cấu hình khác nhau.

### 5 P2 Đọc tiếng Việt theo luồng mất câu hoặc đọc sai Unicode

**Đã tái hiện, không phát loa.** Khi JSON bị chia ngay sau khóa `content`, extractor không phát câu nào. Chuỗi JSON chứa `Xin ch\u00e0o b\u1ea1n.` bị chuyển thành `Xin chu00e0o bu1ea1n.`. Đây là cách chia token và escape hợp lệ, không phải input bất thường.

Nguồn: [voice/text_to_speech.py](D:/AI_Assistant/voice/text_to_speech.py:134).

Đề xuất bộ giải mã JSON tăng dần xử lý trạng thái đầy đủ, kiểm thử mọi vị trí chia token, escape Unicode và báo lỗi TTS thay vì bỏ qua giá trị trả về. Giới hạn: lỗi không đồng nghĩa mọi câu nói đều sai; có nhánh fallback trong worker.

### 6 P2 Toán tiếng Việt và một kỳ vọng kiểm thử cùng sai

**Đã tái hiện.** `solve_vietnamese_math('1 tỉ 250k bình phương bằng bao nhiêu')` trả `None`: regex loại mất số đứng trước “bình phương”, dẫn đến rơi về LLM. Dạng “bình phương của 1 tỉ 250k” trả đúng.

`1 tỉ 250k = 1.000.250.000`; bình phương đúng là **1.000.500.062.500.000.000**, trong khi test đòi `1.562.500.000.000`. Không sửa mã để khớp giá trị kỳ vọng sai.

Nguồn: [tools/math_tools.py](D:/AI_Assistant/tools/math_tools.py:172), [tests/test_realtime_features.py](D:/AI_Assistant/tests/test_realtime_features.py:56).

Đề xuất hỗ trợ cả hai thứ tự câu, chuẩn hóa đơn vị và sửa oracle kiểm thử bằng số nguyên chính xác; không dựa vào Ollama để kiểm thử fast path.

### 7 P2 Trình duyệt tìm thấy ô nhưng không thao tác được

**Đã tái hiện trên HTML giả lập.** `<input placeholder="Search">` được `browser_inspect` trả về `inputs=['Search']`, nhưng `browser_fill(label='Search')` báo không tìm thấy. Inspect lấy placeholder/name còn fill chỉ dùng `get_by_label`; hai cơ chế định danh không khớp.

Nguồn: [tools/browser_engine.py](D:/AI_Assistant/tools/browser_engine.py:80), [tools/browser_engine.py](D:/AI_Assistant/tools/browser_engine.py:178).

Đề xuất trả định danh mục tiêu có loại rõ ràng từ bước inspect và dùng lại cùng chiến lược định vị; vẫn từ chối mục tiêu trùng hoặc trang đã đổi.

### 8 P2 Kiểm tra schema bỏ lọt kiểu boolean

**Đã tái hiện.** `validate_arguments('git_diff', {'staged':'false'})` và `{'staged':{'bad':True}}` đều hợp lệ. Trong Git tool, các giá trị này đều truthy và chọn `--staged`, trái với ý định chuỗi “false”.

Nguồn: [brain/tool_validator.py](D:/AI_Assistant/brain/tool_validator.py:17), [tools/git_tools.py](D:/AI_Assistant/tools/git_tools.py:120).

Đề xuất kiểm tra `type(value) is bool` và từ chối mọi kiểu schema chưa hỗ trợ; thêm giới hạn chuỗi và kiểm thử contract giữa registry/validator/tool.

### 9 P2 Lỗi OCR bị báo thành màn hình không có chữ

**Đã tái hiện nhánh lỗi OCR bằng mock.** PowerShell/OCR thất bại bị `run_ocr` đổi thành chuỗi rỗng. `inspect_screen` diễn giải rỗng thành thành công và “không chứa văn bản hoặc thông báo lỗi nào rõ ràng”. Chưa chụp màn hình cá nhân để thử.

Nguồn: [tools/document_parser.py](D:/AI_Assistant/tools/document_parser.py:18), [tools/screen_tools.py](D:/AI_Assistant/tools/screen_tools.py:35).

Đề xuất trả trạng thái phân biệt OCR thất bại, hết thời gian, không hỗ trợ ngôn ngữ và không có chữ; không đưa ra kết luận về nội dung màn hình nếu OCR lỗi.

### 10 P2 Thông báo build thất bại tự phát sinh NameError

**Đã tái hiện qua mock GUI/luồng build, không build hoặc cài ứng dụng.** Callback `root.after` giữ biến `exc` của khối `except`; khi callback chạy, Python đã giải phóng biến. Kết quả: `NameError: cannot access free variable 'exc'...`, làm mất thông báo lỗi ban đầu.

Nguồn: [ui/app.py](D:/AI_Assistant/ui/app.py:378).

Đề xuất chốt nội dung lỗi vào biến mặc định của callback hoặc gửi sự kiện qua queue UI; thêm kiểm thử callback được thực thi sau khi khối except kết thúc.

### 11 P2 Trình duyệt và nút Dừng có nguy cơ chậm khi chờ

**Rủi ro xác định từ kiến trúc; chưa tái hiện trên mọi website.** Vòng nhận named pipe dùng `listener.accept()` chặn cùng luồng chạy Playwright sync. Trong lúc chờ lệnh tiếp, callback route của các yêu cầu trang phát sinh muộn không được bơm đều. Ngoài ra, `_start` chạy `BrowserService.start()` trên luồng Tk và có thể chờ 5 giây, kể cả yêu cầu không liên quan trình duyệt.

Nguồn: [ui/browser_session.py](D:/AI_Assistant/ui/browser_session.py:85), [ui/browser_session.py](D:/AI_Assistant/ui/browser_session.py:40), [ui/app.py](D:/AI_Assistant/ui/app.py:294).

Đề xuất tách nhận IPC khỏi vòng sự kiện trình duyệt; khởi tạo service ngoài luồng UI, có timeout bao trùm cả kết nối và handshake. Thử trang có fetch trễ, popup, lỗi driver và nút Dừng trong khi khởi tạo.

### 12 P2 Một kiểm thử dùng bộ nhớ thật

**Xác định trực tiếp từ mã kiểm thử.** `test_teach_and_memory` gọi `save_memory/search/delete` với database mặc định, không thay bằng SQLite tạm. Khóa cố định là `test_framework_preference`; test có thể ghi đè/xóa khóa cùng tên đã có, hoặc để sót dữ liệu nếu fail giữa chừng. Bộ 119 ca đã chạy trước khi phát hiện điểm này; không có bằng chứng dữ liệu cá nhân bị mất, và chưa có snapshot trước lượt test để kết luận khác.

Nguồn: [tests/test_realtime_features.py](D:/AI_Assistant/tests/test_realtime_features.py:33), [memory/database.py](D:/AI_Assistant/memory/database.py:11).

Đề xuất fixture SQLite tạm cho toàn bộ test, cấm kết nối database thật trong test và cleanup bằng finally. Không nên tiếp tục chạy lại toàn bộ suite trên dữ liệu thật trước khi cô lập.

### 13 P2 Có hai cơ chế tự chạy Windows không đồng bộ

**Rủi ro có điều kiện.** Installer tạo shortcut trong Startup folder; checkbox trong app chỉ đọc/ghi HKCU Run. Nếu bật từ installer rồi tắt trong app, shortcut vẫn tồn tại, ứng dụng vẫn tự chạy. Nếu bật cả hai, có thể khởi động hai lần và xuất hiện thông báo phiên trùng.

Nguồn: [installer/Jarvis.iss](D:/AI_Assistant/installer/Jarvis.iss:44), [ui/startup.py](D:/AI_Assistant/ui/startup.py:23).

Đề xuất một cơ chế duy nhất hoặc đồng bộ/xóa đúng cả hai vị trí do Jarvis sở hữu.

### 14 P2 Build có thể báo thành công sau khi công cụ thất bại

**Rủi ro xác định từ script; chưa cố ý làm hỏng bản build.** `build_app.ps1` đặt ErrorActionPreference nhưng không kiểm tra `$LASTEXITCODE` sau pip/PyInstaller/ISCC. Không phải mọi lỗi của chương trình native đều trở thành terminating error. Script có thể tiếp tục với dist/installer cũ và in thông báo thành công; updater sau đó chọn tệp theo mtime.

Nguồn: [build_app.ps1](D:/AI_Assistant/build_app.ps1), [ui/updater.py](D:/AI_Assistant/ui/updater.py:144).

Đề xuất fail-fast sau từng native command, build trong thư mục staging, xác minh đúng artifact mới và kiểm tra smoke test bản EXE trước khi xuất bản.

## Thứ tự xử lý đề xuất

1. Duyệt nhóm 1–4 trước để bảo vệ cập nhật, quyền Git và cấu hình bản cài.
2. Cô lập test ở mục 12 trước lượt regression tiếp theo; sửa nhóm 5–10.
3. Hoàn thiện các tình huống chờ/khởi động/build ở mục 11, 13, 14 và nghiệm thu bản EXE thực tế.

Các file tái hiện ở `temp/audit_2026_09_10.py`, `temp/audit_git_browser.py`, `temp/audit_update_callback.py`; chỉ dùng dữ liệu giả. Báo cáo này là kết quả kiểm tra, không phải bản sửa đã được áp dụng.

## Trạng thái sau khi người dùng duyệt sửa

Xem [kết quả khắc phục ngày 10/09/2026](FIXES_JARVIS_2026-09-10.md). Nội dung audit phía trên được giữ làm bằng chứng trước sửa, không phải trạng thái mã hiện tại.
