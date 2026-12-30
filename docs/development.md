[Tesse Translate](../README.md) / Phát triển

# Phát triển, kiểm thử và đóng gói

## Bản đồ mã nguồn

| Đường dẫn | Khi cần thay đổi |
|---|---|
| [app.py](../app.py) | CLI, kiểm tra HTTP, tài nguyên web và tiến độ cài |
| [engine.py](../engine.py) | Danh mục ngôn ngữ, định tuyến, tokenizer, gói dịch, kiểm tra WAV |
| [web/](../web/) | Giao diện thu âm, dịch, nghe, lịch sử và cài gói |
| [build_voice.py](../build_voice.py), [native/](../native/) | Chuẩn bị tài nguyên và biên dịch tiến trình nhận dạng Windows |
| [prepare_tts.py](../prepare_tts.py), [speech_packs.py](../speech_packs.py) | Tải mô hình, kiểm tra mã băm, khai báo giọng và số người nói |
| [tts.py](../tts.py) | Danh sách giọng thực tế, bộ đệm, mức âm thanh và WAV |
| [build_windows.py](../build_windows.py) | PyInstaller, sao chép tài nguyên và thử bản EXE |
| [tests/](../tests/) | Kiểm thử lõi, API, STT và TTS |

## Kiểm thử nhanh trên Windows

Dùng Python 3.12 x64. Nếu đã chạy bộ cài đầy đủ, dùng lại `.venv` và bỏ qua hai lệnh đầu. Các bài kiểm thử đơn vị dùng tệp tạm và mô hình giả lập, không cần tải trọng số. Node.js chỉ dùng ở đây để kiểm tra cú pháp JavaScript.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check web/app.js
```

- [test_core.py](../tests/test_core.py) kiểm tra đường dịch, cài gói cục bộ, tokenizer, lỗi tải và giới hạn nguồn HTTP.
- [test_voice.py](../tests/test_voice.py) kiểm tra WAV, giới hạn 60 giây, chế độ tự nhận diện và im lặng.
- [test_tts.py](../tests/test_tts.py) kiểm tra lựa chọn giọng, ID người nói, WAV, mức âm và đỉnh tín hiệu.

## Chuẩn bị mô hình và chạy riêng từng bước

Dùng [môi trường Windows đầy đủ](operations.md) với Git, Rust và bộ công cụ C++. Các lệnh dưới đây giúp tách lỗi tải gói khỏi lỗi suy luận.

```powershell
.\.venv\Scripts\python.exe app.py --prepare vi zh es fr
.\.venv\Scripts\python.exe build_voice.py
.\.venv\Scripts\python.exe prepare_tts.py
.\.venv\Scripts\python.exe app.py --port 8765 --no-browser
```

`build_voice.py` tải thư viện TinyASR theo revision đã ghim vào `build/tinyasr`. Sau khi giải nén dữ liệu vào `build/voice-data`, script chạy Cargo với `--locked --offline`. Cần hoàn tất bước chuẩn bị trước khi build crate Rust vì `native/Cargo.toml` dùng phụ thuộc theo đường dẫn và Rust nhúng tệp bằng `include_bytes!`.

`prepare_tts.py` chuẩn bị cả VITS và VieNeuTTS. Để chỉ chuẩn bị VITS, chạy `.\.venv\Scripts\python.exe speech_packs.py`. Bản sherpa-onnx 1.13.8 trong [requirements.txt](../requirements.txt) có bộ xử lý eSpeak NG mà các gói Piper của dự án sử dụng. Khi nâng phiên bản, thử lại cả tám giọng.

## Build Windows x64

Đóng bản EXE đang dùng thư mục đích. Tại thư mục dự án, chạy

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.18.0
.\.venv\Scripts\python.exe build_windows.py
```

1. Script chuẩn bị bộ nhận dạng Rust, tài nguyên giọng đọc và các cặp dịch. Cần mạng nếu thiếu tài nguyên.
2. PyInstaller tạo ứng dụng dạng thư mục trong vùng tạm. Script sao chép `voice/` và tám gói mặc định. Kiểm tra trước nội dung `voice/` vì toàn bộ thư mục sẽ được đóng gói.
3. Script mở EXE bằng cổng tạm, kiểm tra giao diện, WAV im lặng cho năm mã và `auto`, một giọng Việt, tám giọng VITS và các câu dịch. Bản thử chạy từ thư mục đóng gói và bỏ biến `TESSE_MODELS`.
4. Nếu kiểm tra đạt, script cập nhật `dist/TesseTranslate/` và tạo `dist/TesseTranslate-win-x64.zip` từ thư mục tạm. Các gói dịch bổ sung có sẵn ở thư mục đích được giữ lại, còn ZIP dùng bộ gói dịch mặc định.

Trước khi phân phối, giải nén ZIP vào một thư mục mới và chạy lại [kiểm tra ngoại tuyến](operations.md). Xác nhận tiếng Trung không nhỏ bất thường, thử đổi giới tính giọng rồi tải lại trang và kiểm tra cả hai nút loa. Kiểm tra im lặng trong script build không đánh giá độ chính xác nhận dạng giọng nói thực.

## Thêm một giọng VITS

1. Kiểm tra nguồn, điều kiện sử dụng, tần số mẫu và ID người nói. Với mô hình nhiều người nói, đối chiếu `speaker_id_map` trong tệp cấu hình.
2. Thêm `Pack` vào `PACKS` với tên giọng duy nhất, mã ngôn ngữ, giới tính, thư mục, tên gói, SHA-256 và `sid`. Giọng khả dụng đầu tiên trong mỗi ngôn ngữ là mặc định. Kiểm tra `Pack.model` và `Pack.ready` nếu bố cục gói thay đổi.
3. Chạy `speech_packs.py` và khởi động lại máy chủ vì `tts.settings()` được lưu trong bộ nhớ đệm. Gọi [API đọc](api.md) với tên giọng chính xác. Nếu thêm mã ngôn ngữ mới, cập nhật cả danh sách ngôn ngữ và câu nghe thử trong giao diện.
4. Bổ sung kiểm thử và cập nhật bảng giọng trong README trước khi build.

## Nguồn tài nguyên và phiên bản

| Thành phần | Nguồn và cách kiểm tra |
|---|---|
| Dịch | [CTranslate2](https://opennmt.net/CTranslate2/), [Argos Translate](https://github.com/argosopentech/argos-translate), [danh mục gói](https://github.com/argosopentech/argospm-index). Ứng dụng kiểm tra metadata, cặp mã, mô hình và tokenizer. Phiên bản gói trực tuyến có thể thay đổi. |
| STT | [TinyASR Rust tại revision đã ghim](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84), [TinyASR](https://huggingface.co/TelegramMessenger/TinyASR), [Silero VAD](https://github.com/snakers4/silero-vad) và [wrapper Python tùy chọn](https://pypi.org/project/tinyasr/0.2.0/). |
| Tiếng Việt | [VieNeuTTS](https://github.com/bonelag/VieNeuTTS), [mô hình v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), [codec MOSS](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX). Revision và kiểm tra kích thước, mã băm trong `prepare_tts.py`. |
| Các giọng VITS | [Kho gói sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models). SHA-256 của từng tệp nén nằm trong `speech_packs.py`. |

Kiểm tra `LICENSE`, `NOTICE`, `MODEL_CARD` và điều kiện của từng mô hình trước khi phân phối lại. Giữ [thông báo Silero](../native/Silero-LICENSE.txt) cùng mã nguồn. Khi đóng góp, không đưa bản thu, khóa truy cập, môi trường ảo, mô hình hoặc đầu ra build vào Git.
