# Lab 11 — RESTful Order Management & OpenAPI Simulator

## Thông tin bài nộp

- Sinh viên: **Lê Hồng Thái**
- Mã sinh viên: **N23DCCN054**
- Email trường: **n23dccn054@student.ptithcm.edu.vn**
- Đơn vị: Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông – Phân viện TP. Hồ Chí Minh
- Môn học: **INT1405 – Hệ thống Phân tán**

**Đề Lecture 11, slide 38–39, tab Group 2 – Midterm Exam Labs.** Xây dựng API quản lý đơn hàng theo Richardson Level 2+, dùng URI tài nguyên và HTTP verbs, JWT Bearer, liên kết HATEOAS cho Pay/Cancel/Ship và contract OpenAPI 3.0.

## Cài đặt và chạy

Từ thư mục chứa app.py, dùng Python 3.10 trở lên.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Mở **http://127.0.0.1:5111**. Trên Windows tạo môi trường bằng `py -m venv .venv` và thay `.venv/bin/python` bằng `.venv\Scripts\python.exe`. Dừng bằng Ctrl+C.

## Kịch bản chạy

1. Bấm **GET danh sách** trước khi lấy JWT. API trả **401**.
2. Chọn **Editor** và bấm **Lấy JWT**. Nhập mặt hàng và số lượng, bấm **POST đơn mới**. API trả **201** và đơn **PENDING**.
3. Sửa số lượng bằng **PUT cập nhật**. API trả **200**. Bấm **Pay** để chuyển sang **PAID**, sau đó bấm **Ship** để chuyển sang **SHIPPED**.
4. Tạo đơn khác, bấm **Cancel**, rồi **DELETE** để thấy **204**. Nếu gọi DELETE trên đơn đã thanh toán qua API, server trả **409**.
5. Bấm **Lấy JWT** với tài khoản **Viewer chỉ đọc**. GET vẫn thành công. Bấm **POST đơn mới** để thấy **403**.
6. Mở [OpenAPI YAML](openapi.yaml) trên giao diện hoặc ở `/openapi.yaml`. Nhật ký bên phải và terminal đều hiển thị method, URI và status code.

## API và thiết kế

| Tài nguyên | Thao tác |
|---|---|
| `POST /demo/token` | Cấp JWT demo 15 phút. Tài khoản editor là `lab-demo` / `orders-demo`, tài khoản viewer là `lab-viewer` / `orders-viewer`. |
| `GET /api/v1/orders`, `POST /api/v1/orders` | Liệt kê hoặc tạo đơn mới. Tạo thành công trả 201 và header Location. |
| `GET /api/v1/orders/{order_id}`, `PUT`, `DELETE` | Đọc, ghi lại thông tin đơn hoặc xóa. PUT được phép khi PENDING. DELETE được phép khi PENDING hoặc CANCELLED. |
| `POST /api/v1/orders/{order_id}/pay`, `/cancel`, `/ship` | Chuyển trạng thái theo liên kết `_links` mà API trả về. |

```text
PENDING --pay--> PAID --ship--> SHIPPED
PENDING --cancel--> CANCELLED
```

Flask kiểm tra access token trước khi vào route API. PyJWT xác thực chữ ký HS256, thời hạn, issuer và audience. API trả 401 khi thiếu hoặc sai token, 403 khi viewer gọi thao tác ghi, 400 khi dữ liệu sai, 404 khi đơn không tồn tại và 409 khi chuyển trạng thái không hợp lệ. UI lấy link và method từ `_links` của đơn để thực hiện các thao tác được phép.

Đơn hàng giữ trong RAM. Khóa ký sinh ngẫu nhiên lúc khởi động và JWT cũ hết hiệu lực sau khi chạy lại. Frontend giữ token trong bộ nhớ trang. Nhật ký chỉ ghi method, đường dẫn và status. Chế độ demo dùng tài khoản mẫu trên localhost.

## Minh chứng

- [Ảnh chụp thực nghiệm](evidence/demo.png)
- [Trace HTTP](evidence/http-trace.json)
- [Nhật ký console](evidence/console.txt)
