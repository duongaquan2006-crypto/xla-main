"""Chạy file này để XEM từng bước của warp.py trên 1 phiếu.
    python xem_warp.py                      (phiếu mặc định TEN_ANH trong config.INPUT_DIR)
    python xem_warp.py D:\\anh\\PhieuQG.0148.jpg
Kết quả lưu vào output/hoc_warp/ :
  A_cac_vach.jpg      - mọi vạch tìm được (chấm đỏ)
  B_38_vach.jpg       - các vạch cột phải đã ghép với vạch chuẩn, mỗi nhóm một màu, số = thứ tự vạch chuẩn
  C_buoc1.jpg         - ảnh sau bước 1 (chỉ xoay + phóng to đều + dịch)
  D_khung.jpg         - khung tìm được (xanh lá) so với khung chuẩn (xanh dương)
  E_ket_qua.jpg       - ảnh cuối sau bước 2
Các bước lấy trực tiếp từ warp_paper(debug=True) nên luôn khớp với thuật toán thật.
"""
import os
import sys
import cv2
import numpy as np
import config
from image_io import doc_anh, ghi_anh
from main import chon_chieu
from warp import find_marks

TEN_ANH = "PhieuQG.0148.jpg"
duong_dan = sys.argv[1] if len(sys.argv) > 1 else os.path.join(config.INPUT_DIR, TEN_ANH)
OUT = os.path.join(config.OUTPUT_DIR, "hoc_warp")
os.makedirs(OUT, exist_ok=True)

img = doc_anh(duong_dan)
if img is None:
    sys.exit(f"Không đọc được ảnh: {duong_dan}")
W, H = config.STANDARD_WIDTH, config.STANDARD_HEIGHT

thu, warped, info = chon_chieu(img, debug=True)
if warped is not None:
    img = thu
    print(f"Chiều phiếu: {info['chieu']}")
else:
    info = "; ".join(info) or "không tìm thấy vạch định vị"

day = max(2, img.shape[1] // 400)

marks = find_marks(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
a = img.copy()
for x, y in marks:
    cv2.circle(a, (int(x), int(y)), 4 * day, (0, 0, 255), -1)
ghi_anh(os.path.join(OUT, "A_cac_vach.jpg"), a)
print(f"A. Tìm được {len(marks)} vạch (kể cả vạch hàng dưới, vạch tiêu đề)")

if warped is None:
    sys.exit(f"B. warp_paper báo lỗi: {info}")
ct = info["chi_tiet"]

col = ct["vach_cot_phai"]
chuan_y = np.float64(config.MARK_DST)[:, 1]
nhom_cua = np.repeat(np.arange(len(config.MARK_GROUP_SIZES)), config.MARK_GROUP_SIZES)
mau = [(255, 0, 0), (0, 160, 0), (0, 0, 255), (200, 0, 200)]
b = img.copy()
for (x, y), (_, yc) in zip(col, ct["vach_chuan"]):
    i = int(np.abs(chuan_y - yc).argmin())
    m = mau[nhom_cua[i]]
    cv2.circle(b, (int(x), int(y)), 5 * day, m, -1)
    cv2.putText(b, str(i), (int(x) - 40 * day, int(y) + 4 * day), cv2.FONT_HERSHEY_SIMPLEX, 0.5 * day, m, day)
ghi_anh(os.path.join(OUT, "B_38_vach.jpg"), b)
print(f"B. Ghép được {len(col)}/38 vạch{' (trên ảnh đã tiền xử lý CLAHE)' if info['tien_xu_ly'] else ''}: "
      "xanh dương = SBD, xanh lá = Phần I, đỏ = Phần II, tím = Phần III; số = thứ tự vạch chuẩn")

M1 = ct["M1"]
goc = np.degrees(np.arctan2(M1[1, 0], M1[0, 0]))
ti_le = np.hypot(M1[0, 0], M1[1, 0])
print(f"C. Bước 1: xoay {goc:+.2f}°, phóng/thu {ti_le:.3f} lần, "
      f"dịch ({M1[0, 2]:.0f}, {M1[1, 2]:.0f}) px; RANSAC giữ {ct['so_vach_ransac']}/{len(col)} vạch")
print("   Ma trận M1 =\n", np.round(M1, 4))
coarse = cv2.warpAffine(img, M1, (W, H), borderValue=(255, 255, 255))
ghi_anh(os.path.join(OUT, "C_buoc1.jpg"), coarse)

box_src, box_dst = ct["box_src"], ct["box_dst"]
d = coarse.copy()
for (x, y, w, h) in config.BOX_DST:
    cv2.rectangle(d, (x, y), (x + w, y + h), (255, 0, 0), 2)
for k in range(0, len(box_src), 4):
    p1, p3 = box_src[k], box_src[k + 2]
    cv2.rectangle(d, (int(p1[0]), int(p1[1])), (int(p3[0]), int(p3[1])), (0, 200, 0), 1)
ghi_anh(os.path.join(OUT, "D_khung.jpg"), d)
lech = np.hypot(*(box_src - box_dst).T).mean() if len(box_src) else 0
print(f"D. Khớp {len(box_src) // 4}/9 khung; góc khung lệch trung bình {lech:.1f} px so với chuẩn (trước bước 2)")

M2 = ct["M2"]
print("E. Ma trận M2 (bước 2, gần ma trận đơn vị vì chỉ chỉnh nhỏ) =\n", np.round(M2, 4))
if len(box_src):
    sau = np.hypot(*(cv2.transform(box_src[None], M2)[0] - box_dst).T).mean()
    print(f"   Sau bước 2, góc khung lệch trung bình còn {sau:.1f} px")
ghi_anh(os.path.join(OUT, "E_ket_qua.jpg"), warped)
print(f"Xem ảnh trong: {OUT}")
