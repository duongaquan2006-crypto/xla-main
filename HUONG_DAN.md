# Hướng dẫn cài đặt và sử dụng

Hệ thống chấm phiếu trắc nghiệm mẫu THPT 2025 (Đề 1, Project Xử lý ảnh 2025.2).

## 1. Cài đặt

1. Cài Python 3.10 trở lên từ python.org. Khi cài, tích "Add python.exe to PATH".
2. Mở PowerShell trong thư mục dự án và chạy:
   ```
   pip install -r requirements.txt
   ```
   Chỉ cần `opencv-python` và `numpy`. Giao diện dùng tkinter có sẵn trong Python.
3. Nếu dòng chữ tiếng Việt hiện lỗi font trong PowerShell, chạy trước: `$env:PYTHONIOENCODING="utf-8"`.

## 2. Sử dụng

### Giao diện cửa sổ

```
python app.py
```

1. (Không bắt buộc) chọn **file đáp án** nếu muốn tính điểm, và chọn **thư mục kết quả**.
2. Bấm **Chấm cả thư mục** để chấm mọi ảnh trong thư mục ảnh, kể cả thư mục con. Hoặc bấm **Chọn ảnh lẻ và chấm...** để chọn một hay vài ảnh.
3. Bảng kết quả:
   - dòng vàng = phiếu có cảnh báo cần xem lại;
   - dòng đỏ = phiếu lỗi, kèm lý do.

   Bấm một dòng để xem ảnh đã chấm ở khung bên phải; bấm đúp để mở ảnh cỡ lớn.
4. Dùng các nút **Mở CSV**, **Mở JSON** và **Mở thư mục kết quả** để xem file đã lưu.

### Dòng lệnh

```
python main.py                         chấm ảnh trong thư mục input/
python main.py D:\anh_phieu            chấm ảnh trong thư mục khác
python main.py D:\anh --dap-an D:\dap_an.csv
python main.py output --da-nan         chấm lại ảnh đã nắn output\warped_*.jpg
python xem_warp.py D:\anh\phieu.jpg    xem từng bước nắn phiếu (output\hoc_warp\)
```

Có thể đổi thư mục vào/ra bằng biến môi trường `OMR_INPUT_DIR` và `OMR_OUTPUT_DIR`.

Định dạng ảnh nhận: `.jpg .jpeg .png .bmp .tif .tiff`, đuôi viết hoa hay thường đều được. Ảnh có thể đặt ở thư mục con.

## 3. Kết quả

Các file được ghi vào `output/`, hoặc vào thư mục kết quả đã chọn:

| File | Nội dung |
|---|---|
| `output.json` | Kết quả theo mẫu của đề, mỗi phiếu một object. Phiếu lỗi cũng có object, lý do ghi trong `err`. |
| `ket_qua.csv` | Bảng tổng hợp mở bằng Excel: SBD, mã đề, điểm, đáp án từng câu, cảnh báo. |
| `kiem_tra/<tên>.jpg` | Ảnh phiếu đã nắn, có khoanh các ô đã đọc. |
| `warped_<tên>.jpg` | Ảnh phiếu đã nắn thẳng về 1000×1400. |

### Định dạng `output.json`

```json
{
    "org": "đường dẫn ảnh gốc",
    "out": "đường dẫn ảnh kết quả (kiem_tra/...)",
    "warn": "các cảnh báo, nối bằng \"; \"",
    "err": ["lỗi nếu không chấm được"],
    "res": {
        "fc": {"1": [0], "2": [], "3": [1, 3]},
        "tf": {"1": [0], "2": [1]},
        "dg": {"1": "-0,5", "2": ""}
    },
    "sbd": "350114",
    "mdt": "903"
}
```

- `fc` là Phần I, câu 1–40. Giá trị là các ô đã tô: 0=A, 1=B, 2=C, 3=D. `[]` là bỏ trống; nhiều số là tô nhiều ô.
- `tf` là Phần II, khoá 1–32 theo thứ tự câu 1 ý a, b, c, d, rồi câu 2 ý a, …. `[0]` là Đúng, `[1]` là Sai.
- `dg` là Phần III, câu 1–6. Giá trị là đáp số đúng như thí sinh tô.

### Màu trên ảnh kiểm tra

| Màu | Ý nghĩa |
|---|---|
| Xanh lá | Ô tô rõ, đã nhận |
| Cam | Ô tô mờ nhưng vẫn nhận (có cảnh báo) |
| Đỏ | Tô nhiều ô trong một câu (không tính) |
| Tím | Vết mờ hoặc bẩn, không chắc nên để trống (có cảnh báo) |

Trong CSV: `_` là ô hoặc cột để trống, `*` là tô nhiều ô.

### File đáp án (để tính điểm)

Lưu CSV từ Excel bằng "CSV UTF-8". Mỗi dòng là một câu:

```
ma_de,phan,cau,dap_an,diem
913,1,1,D,
913,2,1,ĐSSĐ,
913,3,1,"1,5",0.5
```

- Phần 1: A/B/C/D.
- Phần 2: 4 ký tự Đ/S cho ý a–d.
- Phần 3: đáp số.
- Cột `diem` có thể để trống; khi đó dùng điểm mặc định của mẫu 2025. Phần II luôn tính theo số ý đúng.

Câu nào không có trong file đáp án thì không chấm. Mẫu: `dap_an_mau.csv`.

## 4. Cách hệ thống xử lý ảnh

1. **Nắn phiếu** (`warp.py`):
   - Tìm các vạch đen định vị ở cột phải. Ghép chúng với 38 vạch chuẩn theo vị trí dọc, nên phiếu bị cắt hoặc mất vài vạch vẫn nắn được nếu còn ít nhất 15 vạch.
   - Dùng biến đổi đồng dạng (xoay, tỉ lệ, dịch), sau đó chỉnh affine thêm bằng 9 khung bảng.
   - Khung được tìm theo hai cách: ngưỡng Otsu, hoặc đường kẻ dài (ngưỡng thích nghi + phép mở hình thái) cho ảnh có nền xám hay nét mờ.
   - Có thử thêm tỉ lệ ngang khác tỉ lệ dọc. Phép affine chỉ được nhận khi gần với ma trận đơn vị.
   - Thử 4 chiều xoay (0°, 180°, 90°) và chọn chiều khớp nhiều khung và vạch nhất.
   - Nếu ảnh gốc không tìm được vạch, thử lại trên ảnh đã **tiền xử lý**: lọc trung vị khử nhiễu và CLAHE tăng tương phản (`preprocess.py`).
2. **Đo ô** (`detector.py`):
   - Với mỗi ô, dò tâm thật trong phạm vi vài pixel quanh toạ độ chuẩn để bù sai số nắn.
   - Đo độ tối trung bình trong lòng ô.
   - Ô nằm ngoài phần ảnh gốc (phiếu bị cắt) được đánh dấu là không đọc được.
3. **Quyết định** (`decoder.py`):
   - So sánh tương đối trên chính phiếu đó (nền = phân vị 25% độ tối các ô), không dùng ngưỡng cố định. Vì vậy hệ thống đọc được cả bút chì đậm, tô nhạt và ảnh in chấm lưới.
   - Ghi cảnh báo khi tô nhiều ô, tô mờ, có vết bẩn hoặc có cột trống ở giữa.
4. **Chấm điểm và xuất kết quả**: `grader.py`, `exporter.py`.

## 5. Đánh giá độ chính xác

```
python danh_gia.py ket-qua [output\ket_qua.csv] [test\dap_an_chuan.csv]
python danh_gia.py ben-vung [thư_mục_ảnh] [--so-anh 20] [--dap-an-chuan test\dap_an_chuan.csv]
```

- **`ket-qua`** so kết quả với đáp án chuẩn đã soát bằng mắt.
  - `test/dap_an_chuan.csv` có cùng các cột với `ket_qua.csv`. Để tạo nó: chép các dòng cần soát từ `ket_qua.csv`, rồi sửa những ô đọc sai sau khi xem ảnh `kiem_tra/`.
  - Kết quả là tỉ lệ nắn được, tỉ lệ đúng SBD, mã đề, từng phần, và số phiếu đúng hoàn toàn. Chi tiết từng phiếu ghi vào `danh_gia.csv`.
- **`ben-vung`** tạo các bản biến đổi của mỗi ảnh rồi so với kết quả chuẩn:
  - xoay 90°/180°, nghiêng ±5°;
  - mờ, nhiễu, tối, sáng;
  - nén JPEG chất lượng thấp;
  - cắt 10% phía trên, cắt 15% phía dưới.

  Kết quả là bảng độ chính xác theo từng điều kiện, ghi vào `output/danh_gia_ben_vung.csv`.

### Kết quả đo được (2026-12-08)

**Trên tập test của đề (156 ảnh trong `input/`):**
- Nắn được **144/156**. Trong 12 ảnh lỗi:
  - 7 ảnh **không phải mẫu phiếu 2025** và được báo đúng: mẫu 120 câu (0050, 0083, 0104, 0123), mẫu đảo Phần II/III (0051, 0085), và 0015.
  - 5 ảnh không thấy đủ vạch định vị: 0052, 0053, 0094, 0095, 0137.
- 9 phiếu có kết quả chuẩn đã soát (0142–0150), khi chạy từ ảnh gốc: **đúng 9/9** SBD, mã đề và đáp số Phần III.
- 97 ảnh khớp đủ 9/9 khung bảng, trung bình khoảng 2 cảnh báo mỗi phiếu.
- 14 ảnh chụp bằng điện thoại không khớp được khung nào, do giấy cong, nền xám hoặc nét kẻ mờ. Những ảnh này có nhiều cảnh báo và cần xem lại bằng tay (xem mục giới hạn bên dưới).

**Độ bền** (`danh_gia.py ben-vung` trên 9 phiếu chuẩn, so với kết quả đọc từ ảnh gốc, đơn vị %):

| Điều kiện | Nắn được | SBD | Mã đề | P.I | P.II (ý) | P.III | Phiếu đúng hết |
|---|---|---|---|---|---|---|---|
| Ảnh gốc | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Xoay 90° / 180° | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Nghiêng ±5° | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Mờ Gauss | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Nhiễu Gauss σ=15 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Nén JPEG chất lượng 25 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Cắt 10% phía trên | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Tối (×0,6) | 100 | 100 | 100 | 96,7 | 96,2 | 96,3 | 66,7 |
| Sáng (+50) | 100 | 88,9 | 88,9 | 94,4 | 95,1 | 100 | 88,9 |
| Cắt 15% phía dưới | 100 | 100 | 100 | 100 | 100 | 74,1 | 55,6 |

Khi cắt 15% phía dưới, phần lớn Phần III mất theo. Hệ thống không đoán mà báo "N nhóm ô nằm ngoài ảnh".

### Giới hạn đã biết
- **Ảnh chụp giấy cong hoặc méo cục bộ:** phép nắn là affine toàn cục (xoay, tỉ lệ, xiên), nên không sửa được giấy cong. Phía xa cột vạch có thể lệch 7–14 px và đọc sai. Nên quét phẳng, hoặc chụp thẳng góc với phiếu đặt phẳng.
- **Ảnh rất sáng hoặc rất tối với nét tô nhạt:** nét bút chì nhạt có thể bị nhận là ô trống (có cảnh báo "vết mờ, không chắc").
- **Mẫu phiếu khác 2025:** chỉ báo lỗi, không chấm.

## 6. Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Không ghép được vạch định vị ở mọi chiều xoay` | Ảnh quá mờ hoặc quá tối, chụp quá xa, hoặc cột vạch đen bên phải bị che hay cắt mất nhiều | Chụp hoặc quét lại: đủ sáng, phiếu chiếm gần hết khung hình, không che cột vạch bên phải |
| `Không đúng mẫu phiếu 2025 (...)` | Phiếu mẫu khác (ví dụ mẫu 120 câu, mẫu đảo Phần II/III) | Hệ thống chỉ chấm mẫu phiếu THPT 2025 |
| `Chỉ khớp N/38 vạch định vị` | Phiếu bị cắt hoặc che một phần | Kiểm tra ảnh kiểm tra; những câu nằm ngoài ảnh sẽ có cảnh báo "nằm ngoài ảnh" |
| `Chỉ khớp N/9 khung bảng` | Ảnh nhoè, nhăn hoặc có bóng | Xem kỹ ảnh kiểm tra; độ chính xác vị trí có thể giảm |
| `tô nhiều ô` / `tô mờ` / `có vết mờ, không chắc` | Thí sinh tô nhiều ô, tô nhạt hoặc tẩy chưa sạch | Xem ảnh kiểm tra để quyết định bằng tay |
| `có cột trống ở giữa` | SBD hoặc đáp số Phần III bị bỏ một cột ở giữa | Xem ảnh kiểm tra |
| SBD `0123` hiện thành `123` trong Excel | Excel tự đổi cột thành số | Dùng Data > From Text/CSV và đặt cột `sbd`, `ma_de` kiểu Text |
| Lỗi đọc ảnh khi đường dẫn có dấu tiếng Việt | Hàm `cv2.imread` không đọc được đường dẫn có dấu | Dự án đã dùng `image_io.py` để tránh lỗi này; nếu tự viết thêm code, hãy dùng `doc_anh`/`ghi_anh` |
| `OpenBLAS error: Memory allocation failed` | Máy hết RAM | Đóng bớt ứng dụng, chạy `$env:OPENBLAS_NUM_THREADS="1"` hoặc tăng bộ nhớ ảo (pagefile) |
| `ModuleNotFoundError: cv2` | Chưa cài thư viện | `pip install -r requirements.txt` |

## 7. Cấu trúc mã nguồn

| File | Vai trò |
|---|---|
| `main.py` | Chấm hàng loạt bằng dòng lệnh; các hàm `cham_thu_muc` và `cham_anh_le` được giao diện dùng lại |
| `app.py` | Giao diện tkinter |
| `warp.py` | Tìm vạch, nắn phiếu |
| `preprocess.py` | Tiền xử lý: lọc trung vị và CLAHE |
| `detector.py` | Đo độ tối từng ô |
| `decoder.py` | Quyết định đáp án và tạo cảnh báo |
| `grader.py` | Chấm điểm theo file đáp án |
| `exporter.py` | Xuất CSV, JSON và ảnh kiểm tra |
| `danh_gia.py` | Đánh giá độ chính xác |
| `xem_warp.py` | Xem từng bước nắn phiếu |
| `config.py` | Toạ độ chuẩn và các tham số |
| `image_io.py` | Đọc và ghi ảnh khi đường dẫn có tiếng Việt |
