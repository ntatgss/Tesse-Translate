# Tesse Translate

Dịch văn bản, nhận dạng giọng nói và đọc bản dịch ngay trên máy. Bản Windows x64 xử lý trên CPU, dùng trình duyệt làm giao diện và hỗ trợ **5 ngôn ngữ, 20 chiều dịch, 33 giọng đọc** khi cài đủ gói mặc định.

**Kho này chứa mã nguồn và tài liệu.** Mô hình, môi trường Python, tệp EXE và bản ZIP được tạo trên máy khi cài đặt hoặc build. Lần thiết lập đầu cần Internet. Sau đó, năm ngôn ngữ mặc định hoạt động ngoại tuyến, không cần khóa API hay giọng Windows.

[Hướng dẫn cài đặt và vận hành](docs/operations.md) · [Kiến trúc](docs/architecture.md) · [API cục bộ](docs/api.md) · [Phát triển và build](docs/development.md)

## Chạy nhanh trên Windows

Cài [Python 3.12 x64](https://www.python.org/downloads/) kèm Python Launcher, Git, [Rust stable MSVC](https://rustup.rs/) và Visual Studio Build Tools với **Desktop development with C++** cùng Windows SDK. Mở PowerShell ở thư mục có quyền ghi.

```powershell
git clone https://github.com/ntatgss/Tesse-Translate.git
Set-Location Tesse-Translate
.\setup-windows.bat
```

Khi cài xong, trình duyệt mở [127.0.0.1:8765](http://127.0.0.1:8765). Giữ cửa sổ máy chủ đang chạy. Dùng `Ctrl+C` để dừng và `.\start-windows.bat` để mở lại. Nếu chỉ cần dịch văn bản, xem [cách cài tối thiểu](docs/operations.md#text-only).

## Thử một lượt dịch

1. Chọn **Tự nhận diện** ở ô nguồn và **Tiếng Việt** ở ô đích. Nhập *Bonjour, merci beaucoup pour votre aide.* hoặc bấm micro để nói rồi bấm lần nữa để dừng.
2. Kiểm tra văn bản và bấm **Dịch ngay** hoặc `Ctrl+Enter`. Với tám gói mặc định, ứng dụng dịch từ tiếng Pháp qua tiếng Anh sang tiếng Việt. Chất lượng có thể giảm khi qua ngôn ngữ trung gian.
3. Bấm loa ở ô nguồn hoặc bản dịch. Trong **Giọng đọc**, chọn ngôn ngữ, giọng và tốc độ rồi bấm **Nghe thử**. Trình duyệt nhớ giọng riêng của từng ngôn ngữ.

| Ngôn ngữ | Mã | Giọng đọc ngoại tuyến | Mặc định |
|---|---|---|---|
| Việt | `vi` | 25 giọng VieNeuTTS, ba miền | Mai Anh |
| Anh Mỹ | `en` | Lessac (nữ), Ryan (nam) | Lessac |
| Trung phổ thông | `zh` | MeloTTS (nữ), Chaowen (nam) | MeloTTS |
| Tây Ban Nha | `es` | SHARVARD (nữ), DaveFX (nam) | DaveFX |
| Pháp | `fr` | SIWIS (nữ), Tom (nam) | SIWIS |

Một lượt thu tối đa **60 giây**. Một lần dịch tối đa **12.000 ký tự**. Bấm **Models** để kiểm tra gói hiện có. Cài thêm gói dịch không tự bổ sung giọng đọc hoặc nhận dạng tiếng nói.

## Kiến trúc

[![Sơ đồ Windows với giao diện trình duyệt, API Python, TinyASR, CTranslate2 và hai bộ đọc ngoại tuyến](docs/architecture.svg)](docs/architecture.svg)

Máy chủ chỉ lắng nghe trên `127.0.0.1`. Trình duyệt lưu lịch sử, bản dịch đánh dấu và tùy chọn giọng trong `localStorage`. Khi dùng máy chung, hãy xóa lịch sử và các bản đã lưu sau khi làm việc. Xem [luồng dữ liệu và giới hạn riêng tư](docs/architecture.md).

## Tài liệu theo nhu cầu

| Công việc | Tài liệu |
|---|---|
| Dùng bản portable, chạy WSL2, cài thêm ngôn ngữ, xử lý WinError 10013 | [Cài đặt và vận hành](docs/operations.md) |
| Hiểu cách xử lý âm thanh, định tuyến bản dịch và nạp mô hình | [Kiến trúc và sơ đồ tuần tự](docs/architecture.md) |
| Gọi thử năm endpoint, lưu WAV và đọc lỗi | [API HTTP cục bộ](docs/api.md) |
| Chạy kiểm thử, đóng gói Windows và tìm nguồn mô hình | [Hướng dẫn phát triển](docs/development.md) |
