# 💕 Love Counter App

Ứng dụng desktop đếm số ngày yêu nhau, lấy cảm hứng từ app "inLove". Hiển thị avatar,
tuổi, cung hoàng đạo của cả hai, vòng đếm số ngày yêu, quản lý ngày kỷ niệm và tự
động gửi thông báo khi tới sinh nhật / ngày kỷ niệm.

## Tính năng chính

- Vòng đếm số ngày yêu (từ ngày bắt đầu do bạn nhập).
- Avatar tròn, ảnh nền tùy chỉnh cho cả hai người.
- Tự tính tuổi và cung hoàng đạo từ ngày sinh.
- Menu dạng biểu tượng ☰ (giống app di động) thay cho thanh menu truyền thống:
  - **Cài đặt**: tên, ngày sinh, ngày bắt đầu yêu, ảnh đại diện, ảnh nền.
  - **Ngày kỷ niệm**: thêm / sửa / xóa các ngày kỷ niệm tùy ý.
- Thông báo đẩy khi tới sinh nhật hoặc ngày kỷ niệm, lặp lại mỗi giờ trong suốt ngày đó.
- Chạy nền với biểu tượng khay hệ thống (system tray): đóng cửa sổ (nút X) không tắt
  app, chỉ ẩn xuống khay để tiếp tục nhắc nhở đúng giờ. Chỉ thoát hẳn khi chọn
  **Thoát** trong menu ☰ (hoặc menu chuột phải trên tray icon).

## Yêu cầu hệ thống

- Python 3.9 trở lên.
- Hệ điều hành: Windows, macOS, hoặc Linux (có desktop environment để hiện cửa sổ / tray icon).

## Cài đặt

1. Tải file `love_counter_app7.py` và `requirements.txt` về cùng một thư mục.

2. (Khuyến khích) Tạo môi trường ảo:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```

3. Cài các thư viện cần thiết:

   ```bash
   pip install -r requirements.txt
   ```

4. Riêng `tkinter` **không** cài qua `pip` — nó có sẵn trong Python trên Windows/macOS.
   Trên Linux (Ubuntu/Debian), nếu chạy báo lỗi thiếu `tkinter`, cài bằng:

   ```bash
   sudo apt install python3-tk
   ```

## Chạy ứng dụng

```bash
python3 love_counter_app7.py
```

Lần đầu chạy, app hiện giá trị mặc định — bấm vào biểu tượng ☰ ở góc trên-trái để
mở **Cài đặt** và nhập thông tin của hai bạn.

## Cấu trúc dữ liệu lưu trữ

App tự tạo thư mục `love_app_assets/` cạnh file `.py` để lưu:

- `config.json` — toàn bộ cấu hình (tên, ngày sinh, ngày bắt đầu, danh sách ngày kỷ
  niệm, đường dẫn ảnh...).
- Các ảnh avatar / ảnh nền được sao chép vào đây khi bạn chọn qua hộp thoại **Cài đặt**.

Muốn reset lại từ đầu, chỉ cần xóa thư mục `love_app_assets/`.

## Sử dụng menu ☰

- **Cài đặt**: đổi tên, ngày sinh hai người, ngày bắt đầu yêu, ảnh đại diện, ảnh nền.
- **Ngày kỷ niệm**: bấm **Thêm** để tạo mới (nhập tên sự kiện + ngày dạng `dd/mm/yyyy`),
  chọn 1 dòng rồi bấm **Sửa** / **Xóa** để chỉnh sửa, nhớ bấm **Lưu** để ghi lại.
- **Thoát**: đóng hẳn ứng dụng (dừng cả tray icon nếu đang chạy nền).

## Thông báo & chạy nền (tray icon)

- Cần cài `plyer` để có thông báo đẩy qua hệ thống (đã có trong `requirements.txt`).
  Nếu không cài, app tự chuyển sang dùng `notify-send` (Linux) hoặc popup trong app.
- Cần cài `pystray` để app chạy nền + hiện icon trên khay hệ thống khi đóng cửa sổ.
  Nếu không cài, bấm nút X sẽ đóng app như bình thường (không chạy nền được).
- Thông báo cho 1 sự kiện (sinh nhật/ngày kỷ niệm) sẽ lặp lại mỗi giờ trong suốt
  ngày hôm đó, miễn là app vẫn đang chạy (kể cả đang ẩn trong tray).

### Ghi chú theo hệ điều hành

| Hệ điều hành | Thông báo (plyer)                                  | Tray icon (pystray)                         |
|---|---|---|
| Windows | Hoạt động tốt sẵn | Hoạt động tốt sẵn |
| macOS | Hoạt động tốt sẵn | Hoạt động tốt sẵn |
| Linux | Cần gói `dbus-python`, hoặc app tự fallback sang lệnh `notify-send` có sẵn trên hầu hết desktop | Phụ thuộc desktop environment — GNOME mặc định **không** hiện tray icon trừ khi cài thêm extension "AppIndicator and KStatusNotifierItem Support"; KDE/XFCE thường hỗ trợ sẵn |

Nếu muốn dùng đúng `plyer` qua dbus trên Linux thay vì `notify-send`:

```bash
sudo apt install python3-dbus
# hoặc trong virtualenv:
pip install dbus-python
```

## Sự cố thường gặp

- **Không thấy tray icon sau khi đóng cửa sổ (Linux/GNOME)**: cài extension
  AppIndicator hoặc chuyển sang desktop environment khác (KDE, XFCE...) — đây là
  giới hạn của GNOME chứ không phải lỗi app.
- **App báo lỗi định dạng ngày**: luôn nhập theo `dd/mm/yyyy`, ví dụ `14/02/2024`.
- **Ảnh không hiển thị**: kiểm tra file ảnh còn tồn tại đúng đường dẫn đã chọn (nếu
  bạn di chuyển/xóa ảnh gốc sau khi chọn trong Cài đặt, ảnh vẫn dùng được vì app đã
  copy vào `love_app_assets/`).
- **Muốn app tự khởi động cùng máy** (để luôn có mặt và nhắc nhở đúng giờ mà không
  cần mở tay): thêm app vào mục khởi động của hệ điều hành (Startup folder trên
  Windows, LaunchAgent trên macOS, hoặc `systemd`/`crontab @reboot` trên Linux).
