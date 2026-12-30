[Tesse Translate](../README.md) / Kiến trúc

# Kiến trúc và luồng dữ liệu

![Kiến trúc ứng dụng Windows x64](architecture.svg)

[Sơ đồ SVG kích thước đầy đủ](architecture.svg) · [Hợp đồng HTTP](api.md) · [Cài đặt mô hình](operations.md)

Mũi tên xanh biểu thị trao đổi khi sử dụng. Mũi tên vàng nét đứt chỉ nguồn tài nguyên khi chuẩn bị mô hình. Sau khi cài đủ gói, người dùng có thể ngắt Internet và thực hiện toàn bộ ví dụ bên dưới.

## Từ lời nói đến bản dịch

Ví dụ trên Windows khi ô nhập đang trống, người dùng nói tiếng Pháp và chọn đích là tiếng Việt. Ba thao tác thu âm, dịch và nghe là ba yêu cầu riêng. Người dùng có thể sửa văn bản giữa hai bước đầu.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Trình duyệt
    participant A as app.py
    participant R as tesse-voice.exe
    participant M as engine.py
    participant T as tts.py
    U->>W: Bắt đầu và dừng thu
    W->>A: POST /api/voice?lang=auto
    A->>M: Kiểm tra WAV và tách PCM
    M->>R: PCM16 qua stdin
    R->>R: TinyLID chọn fr, TinyASR nhận dạng
    R-->>M: fr và văn bản UTF-8
    M-->>A: Kết quả nhận dạng
    A-->>W: JSON gồm source và text
    U->>W: Kiểm tra rồi bấm Dịch ngay
    W->>A: POST /api/translate
    A->>M: translate(text, fr, vi)
    M->>M: fr → en rồi en → vi
    M-->>A: Văn bản và đường dịch
    A-->>W: JSON gồm text, source, target, route
    W->>W: Cập nhật lịch sử cục bộ
    U->>W: Bấm loa bản dịch
    loop Từng đoạn văn bản
        W->>A: POST /api/tts
        A->>T: Văn bản, mã vi, giọng đã chọn
        T-->>A: WAV mono PCM16
        A-->>W: audio/wav
        W->>W: Phát theo tốc độ đã lưu
    end
```

Nếu không phát hiện tiếng nói ở chế độ tự nhận diện, giao diện giữ nguyên nội dung. Nếu ô nhập đã có chữ, kết quả mới được nối vào cuối. Khi ô trống, giao diện áp dụng mã ngôn ngữ nhận được và tránh để hai ô trùng ngôn ngữ.

## Các thành phần

| Thành phần | Trách nhiệm | Điểm vào |
|---|---|---|
| Giao diện | Thu bằng Web Audio, chia đoạn đọc, phát WAV, lưu lịch sử và theo dõi cài đặt | [web/app.js](../web/app.js) |
| HTTP | Phục vụ HTML/CSS/JS, kiểm tra yêu cầu, trả JSON hoặc WAV | [app.py](../app.py) |
| Dịch và giọng nói đầu vào | Nhận diện văn bản, tìm đường dịch, quản lý gói Argos, kiểm tra WAV, gọi ASR | [engine.py](../engine.py) |
| ASR Windows | Tiến trình Rust nhận một bản ghi mỗi lần gọi | [native/src/main.rs](../native/src/main.rs) |
| Tổng hợp giọng nói | Chọn mô hình và người nói, tạo sóng âm và mã hóa WAV | [tts.py](../tts.py), [speech_packs.py](../speech_packs.py) |

### Nhận dạng giọng nói

Trình duyệt chuyển bản thu về WAV mono PCM 16 bit, 16 kHz. Máy chủ kiểm tra số khung và độ dài thực trước khi gửi PCM thô cho Rust qua `stdin`. Tiến trình con có thời hạn 90 giây. Dòng đầu của `stdout` là mã ngôn ngữ, phần sau là văn bản UTF-8.

Trên Windows, tệp thực thi nhúng Silero VAD để phát hiện tiếng nói, TinyLID cho chế độ `auto` và năm gói TinyASR. Khi chỉ định ngôn ngữ, chương trình bỏ qua TinyLID. Trên nền tảng dùng thư viện Python, ứng dụng cần mã ngôn ngữ cụ thể, ghi WAV vào thư mục tạm rồi dọn sau xử lý. Bộ nhớ đệm giữ tối đa hai mô hình ASR Python.

### Định tuyến bản dịch

Mỗi thư mục `models/<nguồn>-<đích>/` hợp lệ tạo **một cạnh có hướng**. Tám gói mặc định nối tiếng Anh với bốn ngôn ngữ khác theo cả hai chiều.

```mermaid
flowchart LR
    VI["Tiếng Việt"] <--> EN["Tiếng Anh"]
    ZH["Tiếng Trung"] <--> EN
    EN <--> ES["Tiếng Tây Ban Nha"]
    EN <--> FR["Tiếng Pháp"]
```

1. Nếu nguồn là `auto`, `langdetect` chọn mã được hỗ trợ có xác suất từ 0,55. Cả `zh-cn` và `zh-tw` được ánh xạ về `zh`. Với câu ngắn hoặc không dấu, nên chọn nguồn thủ công.
2. `route` duyệt theo chiều rộng để chọn đường ít bước nhất. Nguồn trùng đích trả nguyên văn. Khi thiếu đường, máy chủ trả lỗi để người dùng quyết định cài thêm gói.
3. `one_step` giữ phân dòng, tách câu và chia tối đa 240 token đầu vào mỗi đoạn. Mỗi cặp dùng SentencePiece hoặc Moses/BPE tùy gói. CTranslate2 chạy CPU, dùng float32 riêng cho `es → en` để tránh lặp token trên một số CPU.
4. Kết quả mỗi bước là đầu vào của bước sau. Trường `route` trả về cho biết đường thực tế. Tám chiều trực tiếp và mười hai chiều qua tiếng Anh tạo thành hai mươi chiều dịch khác ngôn ngữ.

### Đọc văn bản

Giao diện gửi tối đa 75 đơn vị mã UTF-16 mỗi đoạn tiếng Trung hoặc 200 cho ngôn ngữ khác, ưu tiên ngắt ở dấu câu. API giới hạn 256 ký tự mỗi lần gọi. Chọn **Dừng** hủy yêu cầu phía trình duyệt và dừng phát. Phép tính đang chạy trên máy chủ có thể vẫn hoàn tất.

- `vi` dùng VieNeuTTS v3 Turbo với ONNX Runtime và codec MOSS trong `voice/vieneu/`. Biến `HF_HUB_OFFLINE` được bật khi nạp.
- `en`, `zh`, `es`, `fr` dùng sherpa-onnx với tám gói VITS trong `voice/vits/`. Hai giọng Trung dùng từ điển cục bộ. Các giọng Piper còn lại dùng eSpeak NG. SHARVARD chọn người nói số 1.
- Với VITS, `balance_speech` đo các khung 40 ms có tiếng, đưa RMS về gần −19 dBFS với hệ số khuếch đại tối đa 10 lần và giới hạn mềm đỉnh sóng. Mức trung bình của cả tệp có thể thấp hơn do khoảng nghỉ.
- Chỉ ngôn ngữ bổ sung ngoài năm mã mặc định mới thử dùng giọng do trình duyệt báo là cục bộ.

## Đồng thời, lưu trữ và kết nối

`ThreadingHTTPServer` nhận nhiều yêu cầu. Dịch, nhận dạng và bước thay thế thư mục mô hình dùng chung khóa của `engine.py`. TTS có khóa riêng. Bộ đệm LRU giữ tối đa bốn cặp dịch, bốn mô hình VITS và một mô hình VieNeuTTS. Lượt đầu có thể chậm hơn khi phải nạp mô hình.

| Dữ liệu | Vị trí và vòng đời |
|---|---|
| Văn bản, bản dịch | Trình duyệt lưu tối đa 100 mục lịch sử và 200 mục đánh dấu trong `tt-history` và `tt-saved`. Các lệnh gọi API trực tiếp không tạo lịch sử giao diện. |
| Tùy chọn giọng | `tt-speech` trong `localStorage` theo địa chỉ và cổng. Đổi từ `127.0.0.1` sang `localhost` sẽ thấy vùng lưu trữ khác. |
| Âm thanh | Windows truyền trong bộ nhớ. Nhánh Python dùng tệp tạm cho ASR. Giao diện thu hồi URL của WAV sau khi phát. |
| Mô hình | `TESSE_MODELS` có thể đổi nơi lưu gói dịch. `voice/` vẫn nằm cạnh mã nguồn hoặc EXE. |
| Trạng thái cài | Một tác vụ nền mỗi lần. `GET /api/status` trả tiến độ, giao diện kiểm tra khoảng 2,2 giây một lần. |

Máy chủ kiểm tra `Host` và `Origin` nếu có, đặt `Cache-Control: no-store` và giới hạn tài nguyên trang bằng CSP. API không có đăng nhập. Tiến trình cục bộ có thể gửi yêu cầu trực tiếp. Giữ máy chủ trên loopback và tránh chuyển tiếp cổng ra mạng. Ứng dụng chỉ cần truy cập kho mô hình ở bước chuẩn bị hoặc khi cài gói thiếu. Các tiện ích trình duyệt và chính sách của hệ điều hành nằm ngoài phạm vi này.
