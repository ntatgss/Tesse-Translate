[Tesse Translate](../README.md) / API

# API HTTP cục bộ

Chạy ứng dụng trước, sau đó mở cửa sổ PowerShell khác. Thay cổng nếu đã dùng `--port`. Các ví dụ gửi JSON dạng byte UTF-8 để giữ nguyên dấu trên Windows.

```powershell
$base = 'http://127.0.0.1:8765'
function Invoke-TesseJson {
    param([string]$Path, [hashtable]$Data, [string]$OutputFile)
    $request = @{
        Uri = "$base$Path"
        Method = 'Post'
        ContentType = 'application/json; charset=utf-8'
        Body = [Text.Encoding]::UTF8.GetBytes(($Data | ConvertTo-Json -Compress))
    }
    if ($OutputFile) { $request.OutFile = $OutputFile }
    Invoke-RestMethod @request
}
```

| Phương thức | Đường dẫn | Đầu vào | Thành công |
|---|---|---|---|
| GET | `/api/status` | Không có | 200, JSON trạng thái |
| POST | `/api/translate` | JSON | 200, JSON bản dịch |
| POST | `/api/voice?lang=vi` | WAV nhị phân | 200, JSON phiên âm |
| POST | `/api/tts` | JSON | 200, `audio/wav` |
| POST | `/api/install` | JSON | 202, tác vụ đã được nhận |

Máy chủ yêu cầu `Host` khớp `127.0.0.1` hoặc `localhost` cùng cổng. Nếu có `Origin`, giá trị phải là một trong hai địa chỉ HTTP cục bộ tương ứng. Mỗi POST cần `Content-Length` từ 1 byte đến 26 MiB. Giới hạn từng chức năng có thể nhỏ hơn.

## 1. Kiểm tra tính năng khả dụng

```powershell
$status = Invoke-RestMethod "$base/api/status"
$status.installed | ConvertTo-Json
$status.tts.choices.zh
$status.install
```

| Trường | Ý nghĩa |
|---|---|
| `runtime` | Máy chủ tìm thấy CTranslate2, SentencePiece và langdetect. Kiểm tra thêm `installed` để biết chiều dịch. |
| `languages` | Bảng mã ngôn ngữ mà giao diện biết, gồm cả ngôn ngữ chưa cài. |
| `installed` | Danh sách cặp có hướng, ví dụ `[["fr","en"],["en","vi"]]`. |
| `voice`, `voiceAuto` | Mã STT khả dụng và cờ nhận diện ngôn ngữ nói tự động. |
| `tts.languages` | Tên giọng mặc định theo từng mã có gói. |
| `tts.choices` | Mỗi mã có danh sách `name`, `gender` và thêm `region` với tiếng Việt. |
| `tts.voices`, `tts.default` | Danh sách và giọng mặc định tiếng Việt cho giao diện cũ. |
| `install` | `running`, `message` và `error` của lượt cài. |

## 2. Dịch văn bản

```powershell
Invoke-TesseJson '/api/translate' @{
    source = 'auto'
    target = 'vi'
    text = 'Bonjour, merci beaucoup pour votre aide.'
}
```

Ví dụ phản hồi với gói mặc định trên Windows

```json
{
  "text": "Xin chào, cảm ơn rất nhiều vì đã giúp đỡ.",
  "source": "fr",
  "target": "vi",
  "route": ["fr", "en", "vi"]
}
```

Cả ba trường đều bắt buộc và phải là chuỗi. Chỉ `source` được nhận `auto`. `text` phải có nội dung và dài tối đa 12.000 ký tự. Nếu nguồn trùng đích, `route` chỉ có một phần tử.

## 3. Nhận dạng một bản ghi

Chuẩn bị `input.wav` mono PCM 16 bit, 16.000 Hz, dài hơn 0 và tối đa 60 giây. Gửi nguyên tệp có tiêu đề WAV trong thân yêu cầu.

```powershell
Invoke-RestMethod -Uri "$base/api/voice?lang=vi" -Method Post -ContentType 'audio/wav' -InFile '.\input.wav'
```

```json
{"source":"vi","text":"Xin chào, rất vui được gặp bạn."}
```

Chỉ dùng `lang=auto` khi `voiceAuto` là `true`. Nếu không phát hiện tiếng nói ở chế độ này, kết quả có thể là `{"source":null,"text":""}`. Không gửi Base64, multipart hay WAV do TTS tạo trực tiếp nếu chưa đổi về 16 kHz.

## 4. Tổng hợp giọng nói

```powershell
Invoke-TesseJson '/api/tts' @{
    lang = 'zh'
    voice = 'Chaowen'
    text = '你好，很高兴认识你。'
} '.\hello-zh.wav'
```

`text` dài từ 1 đến 256 ký tự và không được chỉ gồm khoảng trắng. Bỏ `lang` để dùng `vi`. Bỏ `voice` để dùng mặc định của ngôn ngữ. Nếu chỉ định, lấy đúng tên trong `tts.choices` của ngôn ngữ đó. Kết quả là WAV mono PCM 16 bit. Đọc tần số mẫu từ tiêu đề WAV vì mỗi mô hình có thể dùng tần số khác nhau. Tốc độ phát được điều chỉnh ở trình duyệt.

## 5. Cài gói dịch

Lệnh sau yêu cầu cài thêm tiếng Đức. Thao tác có thể tải mô hình và ghi xuống đĩa. Chỉ chạy khi cần.

```powershell
Invoke-TesseJson '/api/install' @{ languages = @('de') }
do {
    Start-Sleep -Seconds 2
    $state = Invoke-RestMethod "$base/api/status"
    $state.install.message
} while ($state.install.running)
if ($state.install.error) { throw $state.install.error }
$state.installed | ConvertTo-Json
```

`languages` nhận danh sách từ 1 đến 5 mã. Máy chủ bỏ qua `en` và lần lượt cài hai chiều với tiếng Anh cho các mã khác. `202 {"ok":true}` chỉ xác nhận đã bắt đầu. Nếu một chiều lỗi, chiều đã cài thành công vẫn còn. Kiểm tra `install.error` và cả hai cặp trong `installed`.

## Khi yêu cầu thất bại

Các lỗi do ứng dụng trả về có dạng `{"error":"Giọng đọc không hợp lệ."}`, kể cả khi endpoint bình thường trả WAV.

| Mã | Cách xử lý |
|---|---|
| 400 | Kiểm tra dữ liệu, ngôn ngữ, giọng, kích thước, định dạng WAV, đường dịch hoặc lượt cài đang chạy. |
| 403 | Kiểm tra tên máy, cổng và nguồn trang gọi API. |
| 404 | Kiểm tra chính xác đường dẫn và phương thức GET hoặc POST. |
| 500 | Thử đoạn ngắn hơn, kiểm tra mô hình và thư viện theo [hướng dẫn vận hành](operations.md). |
