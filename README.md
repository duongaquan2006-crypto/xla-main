# Chấm phiếu trắc nghiệm THPT 2025 bằng xử lý ảnh

Project Xử lý ảnh 2025.2, Đề 1. Hệ thống nhận ảnh chụp hoặc ảnh quét phiếu trả lời mẫu THPT 2025 và:

- **Nắn phiếu**: phiếu nghiêng, xoay 90°/180° hoặc bị cắt một phần vẫn nắn được nhờ 38 vạch định vị và 9 khung bảng.
- **Đọc phiếu**: SBD, mã đề, Phần I (trắc nghiệm 4 lựa chọn), Phần II (đúng/sai), Phần III (trả lời ngắn).
- **Báo cảnh báo**: tô nhiều ô, tô mờ, vết bẩn, phiếu bị cắt, sai mẫu phiếu.
- **Xuất kết quả**: `output.json` theo mẫu của đề, `ket_qua.csv`, và ảnh đã khoanh các ô đọc được.
- **Chấm điểm** theo file đáp án (không bắt buộc).
- **Giao diện** tkinter để chọn ảnh, xem trước kết quả và mở CSV/JSON.
- **Đánh giá độ chính xác**: so với đáp án chuẩn và thử dưới nhiều điều kiện ảnh.

```
pip install -r requirements.txt
python app.py                 giao diện
python main.py <thư_mục_ảnh>  dòng lệnh
```

Xem hướng dẫn đầy đủ (cài đặt, sử dụng, định dạng file, xử lý lỗi) trong [HUONG_DAN.md](HUONG_DAN.md).
