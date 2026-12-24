# Mô phỏng trao đổi thông tin Ô tô – Trung tâm giám sát

## Cài đặt
Chỉ cần Python 3.9+ (không cần thư viện ngoài).

## Chạy (mỗi lệnh một cửa sổ terminal)
    python server.py
    python monitor.py TRUNGTAM          # bảng dữ liệu thời gian thực
    python monitor.py CUUHO --alerts    # bên đăng ký cảnh báo thứ hai
    python car.py XE01

Chạy nhiều máy: đặt biến `VM_HOST=<IP máy server>` trên máy client, mở cổng TCP 5000, 5002 và UDP 5001.

## Kịch bản demo
1. Trên cửa sổ xe: `bd thay dầu` (TCP), `rpc 120` (RPC), `cb Động cơ quá nhiệt` (Pub/Sub).
2. Tạm thời: `python send.py XE01 "Giảm tốc độ"`.
3. Tắt xe (`q`), gửi `python send.py XE01 "Về gara" --persist`, mở lại xe: nhận được thông báo.
4. Tắt CUUHO, phát cảnh báo, mở lại CUUHO: nhận cảnh báo đã lỡ.
5. Tắt rồi mở lại server: xe và monitor tự kết nối lại.

Kiểm thử tự động (tắt server trước, lệnh này xoá `center.db`): `python test_demo.py`

## Cấu trúc
| File | Vai trò |
|---|---|
| server.py | TCP, UDP, XML-RPC, hàng đợi SQLite, Pub/Sub |
| car.py | Ô tô: cảm biến, bảo dưỡng, gọi RPC |
| monitor.py | Giám sát, đăng ký cảnh báo |
| send.py | Gửi thông báo tạm thời/bền vững |

## Giới hạn
Không có xác thực/mã hoá; tên client phải khác nhau; dữ liệu cảm biến chỉ giữ 600 mẫu trong RAM.
Hàng đợi bảo đảm giao ít nhất một lần (có thể nhận trùng nếu mất kết nối trước khi xác nhận).
