"""Đo độ tối của từng ô tô trên ảnh phiếu ĐÃ NẮN (1000x1400).

Không dùng ngưỡng đen cố định: phiếu quét có loại tô đen kín, loại xám nhạt (0142),
loại chấm lưới halftone (0149, 0150), loại có số in sẵn trong ô SBD (0148).
Nên ở đây chỉ đo điểm (0 = trắng, 1 = đen kín); việc quyết định ô nào được tô
do decoder.py làm bằng cách so sánh tương đối.

Cách đo một ô:
  1. Dò tâm thật quanh tọa độ chuẩn (±n px, n theo vùng trong config.BUBBLE_SEARCH):
     chọn vị trí mà vành viền vòng tròn tối nhất so với lòng ô -> bù sai số nắn 1–4 px.
  2. Điểm = độ tối trung bình trong hình tròn bán kính BUBBLE_INNER_R tại tâm đó.
"""
import math
import cv2
import numpy as np
import config


def _kernel_tron(r_trong, r_ngoai):
    """Kernel trung bình trên vành khăn r_trong <= d <= r_ngoai (r_trong = 0 -> hình tròn)."""
    R = int(math.ceil(r_ngoai))
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    d = np.sqrt(xx ** 2 + yy ** 2)
    k = ((d >= r_trong) & (d <= r_ngoai)).astype(np.float32)
    return k / k.sum()


def ban_do_do_toi(warped):
    """Trả về (bản_đồ_lòng_ô, bản_đồ_vành): mỗi pixel = độ tối trung bình
    của hình tròn / vành khăn có tâm tại pixel đó."""
    xam = warped.sum(axis=2, dtype=np.uint16) // 3
    toi = (255 - xam).astype(np.float32) / 255.0
    long_o = cv2.filter2D(toi, -1, _kernel_tron(0, config.BUBBLE_INNER_R), borderType=cv2.BORDER_REPLICATE)
    vanh = cv2.filter2D(toi, -1, _kernel_tron(*config.BUBBLE_RING_R), borderType=cv2.BORDER_REPLICATE)
    return long_o, vanh


def _do_cac_diem(long_o, vanh, toa_do, do_rong_do):
    """toa_do: mảng (..., 2) tọa độ chuẩn (x, y).
    Trả về (điểm (...), tâm_thật (..., 2), độ_tối_vành (...)).
    độ_tối_vành tại tâm đã chọn: tâm đúng thì vành trùng viền in của ô nên tối;
    vành nhạt bất thường nghĩa là tâm thật nằm ngoài cửa sổ dò, lòng ô đo được đang dính viền ô."""
    H, W = long_o.shape
    s = do_rong_do
    pts = np.asarray(toa_do, dtype=np.float64).reshape(-1, 2)
    diem = np.zeros(len(pts), dtype=np.float32)
    tam = np.zeros((len(pts), 2), dtype=np.int32)
    do_vanh = np.zeros(len(pts), dtype=np.float32)
    for i, (x, y) in enumerate(pts):
        cx = min(max(int(round(x)), s), W - 1 - s)
        cy = min(max(int(round(y)), s), H - 1 - s)
        cua_so = vanh[cy - s:cy + s + 1, cx - s:cx + s + 1] - long_o[cy - s:cy + s + 1, cx - s:cx + s + 1]
        dy, dx = np.unravel_index(int(np.argmax(cua_so)), cua_so.shape)
        tx, ty = cx + dx - s, cy + dy - s
        diem[i] = long_o[ty, tx]
        tam[i] = (tx, ty)
        do_vanh[i] = vanh[ty, tx]
    hinh = np.asarray(toa_do).shape[:-1]
    return diem.reshape(hinh), tam.reshape(hinh + (2,)), do_vanh.reshape(hinh)


def _luoi(cac_x, cac_y):
    """Lưới tọa độ (len(cac_y), len(cac_x), 2)."""
    return np.array([[(x, y) for x in cac_x] for y in cac_y], dtype=np.float64)


def do_cac_o(warped, vung_anh=None):
    """Đo toàn bộ ô tô trên phiếu đã nắn.
    vung_anh: mặt nạ (255 = có dữ liệu ảnh gốc) do warp_paper trả về; None = toàn bộ hợp lệ.
    Trả về dict: tên vùng -> {"diem": mảng điểm, "tam": tâm thật (x, y) của từng ô,
                              "vanh": độ tối vành tại tâm đó,
                              "ngoai": True nếu ô nằm ngoài phần ảnh gốc (phiếu bị cắt)}
      sbd     (10 hàng, 6 cột)     ma_de   (10 hàng, 3 cột)
      p1      (40 câu, 4 ô A-D)    p2      (8 câu, 4 ý a-d, 2 ô Đúng/Sai)
      p3_so   (6 câu, 4 cột, 10 chữ số 0-9)
      p3_tru  (6 câu, số cột có "-")   p3_phay (6 câu, số cột có ",")"""
    long_o, vanh = ban_do_do_toi(warped)
    S = config.BUBBLE_SEARCH
    hop_le = None
    if vung_anh is not None:
        r = int(math.ceil(config.BUBBLE_RING_R[1]))
        hop_le = cv2.erode(vung_anh, np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0

    def do(toa_do, vung):
        d, t, b = _do_cac_diem(long_o, vanh, toa_do, S[vung])
        if hop_le is None:
            ngoai = np.zeros(d.shape, bool)
        else:
            ngoai = ~hop_le[t[..., 1], t[..., 0]]
        return {"diem": d, "tam": t, "vanh": b, "ngoai": ngoai}

    kq = {
        "sbd": do(_luoi(config.SBD_COLS_X, config.SBD_ROWS_Y), "sbd"),
        "ma_de": do(_luoi(config.MA_DE_COLS_X, config.SBD_ROWS_Y), "sbd"),
    }

    p1 = np.zeros((40, 4, 2))
    for khoi, cac_x in enumerate(config.P1_COLS_X):
        for hang, y in enumerate(config.P1_ROWS_Y):
            p1[khoi * 10 + hang] = [(x, y) for x in cac_x]
    kq["p1"] = do(p1, "p1")

    p2 = np.zeros((8, 4, 2, 2))
    for khoi, cac_x in enumerate(config.P2_COLS_X):
        for phu in range(2):
            for y_idx, y in enumerate(config.P2_ROWS_Y):
                p2[khoi * 2 + phu, y_idx] = [(cac_x[phu * 2], y), (cac_x[phu * 2 + 1], y)]
    kq["p2"] = do(p2, "p2")

    p3_so = np.zeros((6, 4, 10, 2))
    p3_tru = np.zeros((6, len(config.P3_MINUS_COLS), 2))
    p3_phay = np.zeros((6, len(config.P3_COMMA_COLS), 2))
    for cau, cac_x in enumerate(config.P3_COLS_X):
        for cot, x in enumerate(cac_x):
            p3_so[cau, cot] = [(x, y) for y in config.P3_DIGIT_ROWS_Y]
        p3_tru[cau] = [(cac_x[c], config.P3_MINUS_Y) for c in config.P3_MINUS_COLS]
        p3_phay[cau] = [(cac_x[c], config.P3_COMMA_Y) for c in config.P3_COMMA_COLS]
    kq["p3_so"] = do(p3_so, "p3")
    kq["p3_tru"] = do(p3_tru, "p3")
    kq["p3_phay"] = do(p3_phay, "p3")
    return kq
