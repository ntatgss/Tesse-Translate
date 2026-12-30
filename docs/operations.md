[Tesse Translate](../README.md) / Vận hành

# Cài đặt và vận hành

Chọn cách chạy theo bộ tệp đang có. Bản tải mã nguồn từ GitHub chưa có mô hình. Nếu đã có ZIP portable do người phát triển đóng gói, có thể chạy ngay sau khi giải nén.

## Windows x64 từ mã nguồn

1. Cài Python 3.12 x64 kèm Python Launcher, Git, Rust stable x64 MSVC, Visual Studio Build Tools có C++ và Windows SDK. Rust cần hỗ trợ edition 2024. Kiểm tra bằng `py -3.12 --version`, `git --version` và `cargo --version`.
2. Tải [mã nguồn](https://github.com/ntatgss/Tesse-Translate) vào thư mục ngắn có quyền ghi. Ví dụ `D:\Tesse-Translate`. Chừa dung lượng cho môi trường Python, tệp nén và mô hình sau giải nén.
3. Chạy `.\setup-windows.bat` tại thư mục dự án. Script tạo `.venv`, cài thư viện, tải giọng đọc, chuẩn bị gói dịch và biên dịch trình nhận dạng nếu thiếu. Giữ kết nối mạng cho đến khi hoàn tất.
4. Vào [giao diện](http://127.0.0.1:8765). Dùng `Ctrl+C` trong cửa sổ máy chủ để dừng. Những lần sau dùng `.\start-windows.bat`.

<a id="text-only"></a>
## Chỉ dịch văn bản trên Windows

Để thử Việt ↔ Anh mà chưa cần Rust, micro hoặc TTS, chạy trong thư mục mã nguồn. Các lệnh này tạo môi trường Python và tải riêng hai chiều dịch. Có thể chạy lại bộ cài đầy đủ sau đó.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "ctranslate2>=4.6,<5" "sentencepiece>=0.2,<0.3" langdetect==1.0.9 sacremoses==0.2.0 subword-nmt==0.3.8
.\.venv\Scripts\python.exe app.py --prepare vi
.\.venv\Scripts\python.exe app.py
```

Để có tám gói dịch mặc định, dùng `--prepare vi zh es fr` thay cho `--prepare vi`. Lệnh chuẩn bị sẽ thoát khi xong, sau đó chạy `app.py` để mở giao diện.

## Windows portable

Giải nén toàn bộ `TesseTranslate-win-x64.zip` vào thư mục ngắn, ví dụ `D:\Tesse`. Mở `TesseTranslate.exe` và giữ nguyên cấu trúc bên dưới. Không cần cài Python, Rust hoặc giọng Windows trên máy nhận.

```text
TesseTranslate/
├── TesseTranslate.exe
├── _internal/              Thư viện và giao diện
├── models/                 Gói dịch theo chiều
└── voice/
    ├── tesse-voice.exe     TinyASR, TinyLID và Silero VAD
    ├── vieneu/             Giọng Việt, codec và tệp ONNX
    └── vits/               Giọng Anh, Trung, Tây Ban Nha và Pháp
```

Nếu cổng mặc định đã được dùng, chạy `.\TesseTranslate.exe --port 8766 --no-browser` rồi vào `http://127.0.0.1:8766`. Lịch sử và tùy chọn được lưu theo cổng. Khi nâng cấp, giải nén sang thư mục mới và giữ bản cũ đến khi kiểm tra xong. Sao chép các gói dịch bổ sung cần giữ từ `models/` cũ.

## Linux, WSL2 và macOS

Đây là đường chạy từ mã nguồn, khác bản Windows đã đóng gói. Dùng Python 3.12 có `venv`. Trên Ubuntu, có thể cần cài `python3-venv`. Tạo bản sao dự án riêng cho Linux để tránh dùng chung `.venv` với Windows.

```bash
git clone https://github.com/ntatgss/Tesse-Translate.git
cd Tesse-Translate
bash setup.sh --voice
bash start.sh --no-browser
```

Mở địa chỉ máy chủ in ra trong terminal. Tùy chọn `--voice` dùng `tinyasr==0.2.0` cho Linux x86-64 hoặc macOS ARM64 khi có wheel tương thích. Chọn nguồn cụ thể khi nói. Bỏ `--voice` để bỏ bước ASR. Script vẫn chuẩn bị TTS và dịch. Các nền tảng này cần kiểm tra tương thích thư viện riêng.

## Kiểm tra ngoại tuyến

Sau khi cài đầy đủ trên Windows, ngắt Internet nếu thuận tiện và mở lại ứng dụng. Trong một cửa sổ PowerShell khác, chạy

```powershell
$s = Invoke-RestMethod 'http://127.0.0.1:8765/api/status'
$s.runtime
$s.installed.Count
$s.voice
$s.voiceAuto
$s.tts.choices.PSObject.Properties | ForEach-Object {
    "{0}  {1}" -f $_.Name, $_.Value.Count
}
```

Mong đợi `runtime` và `voiceAuto` là `True`, ít nhất tám chiều dịch, STT gồm `vi en zh es fr`, 25 giọng Việt và hai giọng cho mỗi mã còn lại. Trạng thái cho biết tệp có mặt. Hãy kiểm tra thêm bằng một lượt dịch, một bản thu và **Nghe thử** để xác nhận mô hình nạp được.

## Cài thêm ngôn ngữ dịch

Vào **Models**, chọn **Tải gói** và xác nhận. Ứng dụng lần lượt cài hai chiều với tiếng Anh. Nếu muốn chuyển gói từ máy khác, đặt đúng các tệp Argos trong `models/` rồi bấm tải gói. Ví dụ với tiếng Trung

```text
models/translate-en_zh-1_9.argosmodel
models/translate-zh_en-1_9.argosmodel
```

Đây là ví dụ tên tệp. Dùng đúng phiên bản của gói thực tế. Ứng dụng nhận cả `.zip` và `.argosmodel`, ưu tiên phiên bản số mới nhất tìm được trên máy cho từng chiều còn thiếu. Nếu gói tại chỗ bị hỏng, hãy chuyển nó ra khỏi thư mục trước khi thử lại. Dùng `$env:TESSE_MODELS = 'D:\TesseModels'` trước khi mở ứng dụng để đổi nơi tìm và cài gói dịch.

## Xử lý sự cố

| Hiện tượng | Kiểm tra và khắc phục |
|---|---|
| `WinError 10013` khi tải | Kết nối có thể bị môi trường chạy hoặc chính sách mạng chặn. Mở trực tiếp bản EXE trong thư mục đã giải nén. Nếu mạng vẫn bị hạn chế, dùng hai gói Argos cục bộ như trên. |
| Không nhận diện được nguồn | Chọn thủ công ngôn ngữ, nhất là với câu ngắn, tên riêng hoặc chữ không dấu. |
| Thiếu một chiều dịch | Kiểm tra `installed` và `install.error`. Chạy lại thao tác cài để bổ sung chiều còn thiếu. |
| Micro bị mờ hoặc không thu | Chọn ngôn ngữ có trong `voice`, kiểm tra quyền micro cho địa chỉ đang mở và tệp `voice/tesse-voice.exe`. Thử bản ghi dưới 60 giây. |
| Giọng không có trong danh sách | Kiểm tra `tts.choices`. Với bản portable, giải nén lại đầy đủ. Với mã nguồn, chạy `.\.venv\Scripts\python.exe prepare_tts.py` khi có mạng rồi khởi động lại. |
| Đọc lần đầu chậm | Mô hình nạp khi được gọi lần đầu. Thử lại cùng giọng với một câu ngắn. |
| Lịch sử trống sau khi đổi địa chỉ | Trở về đúng trình duyệt, hồ sơ, tên máy và cổng trước đó. |
| Giao diện mất kết nối | Kiểm tra terminal máy chủ, cổng đã chọn và `/api/status`. Sau khi nâng cấp, tải lại trang bằng F5. |

Phiên bản này xử lý bản ghi theo lượt và văn bản thuần. Chưa hỗ trợ phiên dịch liên tục, OCR hoặc giữ bố cục PDF.
