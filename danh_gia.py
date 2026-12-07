"""Đánh giá độ chính xác của hệ thống chấm phiếu.

Hai chế độ:

1) So với đáp án chuẩn (kết quả đọc đúng do người soát bằng mắt):
       python danh_gia.py ket-qua [output\\ket_qua.csv] [test\\dap_an_chuan.csv]
   - dap_an_chuan.csv có cùng các cột với ket_qua.csv: file, sbd, ma_de, P1_1..P1_40, P2_1..P2_8,
     P3_1..P3_6 (các cột khác bỏ qua). Cách tạo: chạy main.py, chép các dòng cần soát từ ket_qua.csv
     sang, mở ảnh kiem_tra/ từng phiếu và sửa ô nào đọc sai. Phiếu không nắn được cũng nên có dòng
     (điền đúng nội dung phiếu) để được tính là lỗi.
   - Giá trị: "_" = để trống, "*" = tô nhiều ô, như ket_qua.csv. Phiếu khớp theo cột file
     (đường dẫn tương đối), không thấy thì khớp theo tên file.
   - Lưu bằng "CSV UTF-8" và đặt cột sbd, ma_de kiểu Text, nếu không Excel bỏ số 0 đầu.
   - In bảng tổng hợp và ghi danh_gia.csv (từng phiếu) cạnh ket_qua.csv.

2) Độ bền với điều kiện ảnh:
       python danh_gia.py ben-vung [thư_mục_ảnh] [--so-anh 20] [--dap-an-chuan test\\dap_an_chuan.csv]
   - Với mỗi ảnh gốc: tạo các bản biến đổi (xoay, nghiêng ±5°, mờ, nhiễu, tối/sáng, nén JPEG,
     cắt 10–15%), chạy toàn bộ quy trình và so với kết quả chuẩn của phiếu đó (dòng trong
     dap_an_chuan.csv nếu có, không có thì lấy kết quả đọc từ ảnh gốc).
   - Ghi danh_gia_ben_vung.csv vào config.OUTPUT_DIR: mỗi điều kiện một dòng (tỉ lệ nắn được,
     tỉ lệ đúng SBD, mã đề, từng phần).
   - Ảnh xử lý tuần tự từng cái (máy ít RAM vẫn chạy được, nhưng mất vài giây mỗi ảnh).
"""
import csv
import os
import sys

import cv2
import numpy as np

import config
import decoder
import detector
from image_io import doc_anh
from main import liet_ke_anh, nan_phieu

COT_P1 = [f"P1_{i}" for i in range(1, 41)]
COT_P2 = [f"P2_{i}" for i in range(1, 9)]
COT_P3 = [f"P3_{i}" for i in range(1, 7)]


def _chuan(gia_tri):
    """Chuẩn hoá một ô để so sánh: bỏ khoảng trắng, Đ -> D, ô rỗng -> "_"."""
    s = str(gia_tri or "").strip().upper().replace("Đ", "D").replace(" ", "").replace(".", ",")
    return s or "_"


def hang_tu_kq(kq):
    """Kết quả decoder.giai_ma -> dict cùng khoá với các cột của ket_qua.csv."""
    hang = {"sbd": kq["sbd"], "ma_de": kq["ma_de"]}
    hang.update(zip(COT_P1, kq["phan1"]))
    hang.update(zip(COT_P2, kq["phan2"]))
    hang.update(zip(COT_P3, kq["phan3"]))
    return hang


def so_sanh(doc_duoc, chuan):
    """So một phiếu. doc_duoc = None khi phiếu không nắn được (mọi mục tính là sai).
    Trả về dict số mục đúng / tổng theo từng loại. Phần II tính theo từng ý (4 ý mỗi câu)."""
    doc_duoc = doc_duoc or {}
    kq = {"sbd": 0, "ma_de": 0, "p1": 0, "p2": 0, "p3": 0,
          "tong_p1": len(COT_P1), "tong_p2": 4 * len(COT_P2), "tong_p3": len(COT_P3)}
    if not doc_duoc:
        return kq
    kq["sbd"] = int(_chuan(doc_duoc.get("sbd")) == _chuan(chuan.get("sbd")))
    kq["ma_de"] = int(_chuan(doc_duoc.get("ma_de")) == _chuan(chuan.get("ma_de")))
    kq["p1"] = sum(_chuan(doc_duoc.get(c)) == _chuan(chuan.get(c)) for c in COT_P1)
    for c in COT_P2:
        a = _chuan(doc_duoc.get(c)).ljust(4, "_")
        b = _chuan(chuan.get(c)).ljust(4, "_")
        kq["p2"] += sum(x == y for x, y in zip(a[:4], b[:4]))
    kq["p3"] = sum(_chuan(doc_duoc.get(c)) == _chuan(chuan.get(c)) for c in COT_P3)
    return kq


def _doc_csv(duong_dan):
    with open(duong_dan, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _khoa(ten):
    return os.path.normcase(ten.replace("/", os.sep).strip())


def _tim(bang, ten):
    """Tìm dòng của phiếu ten trong bang (dict khoá -> dòng), theo đường dẫn rồi theo tên file."""
    if _khoa(ten) in bang:
        return bang[_khoa(ten)]
    theo_ten = {os.path.basename(k): v for k, v in bang.items()}
    return theo_ten.get(os.path.basename(_khoa(ten)))


def _tong_hop(cac_dong):
    """Cộng dồn danh sách kết quả so_sanh (kèm khoá "nan_duoc") thành các tỉ lệ %."""
    n = len(cac_dong)
    if n == 0:
        return {}
    tong = {k: sum(d[k] for d in cac_dong) for k in cac_dong[0]}
    pt = lambda a, b: round(100.0 * a / b, 2) if b else ""
    return {"so_phieu": n, "nan_duoc_%": pt(tong["nan_duoc"], n),
            "sbd_dung_%": pt(tong["sbd"], n), "ma_de_dung_%": pt(tong["ma_de"], n),
            "p1_dung_%": pt(tong["p1"], tong["tong_p1"]), "p2_y_dung_%": pt(tong["p2"], tong["tong_p2"]),
            "p3_dung_%": pt(tong["p3"], tong["tong_p3"]),
            "phieu_dung_het_%": pt(tong["dung_het"], n)}


def _ghi_csv(duong_dan, cac_dong):
    if not cac_dong:
        return
    with open(duong_dan, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(cac_dong[0]))
        w.writeheader()
        w.writerows(cac_dong)


def _in_bang(tieu_de, tong):
    print(f"\n{tieu_de}")
    for k, v in tong.items():
        print(f"  {k:<18} {v}")


def danh_gia_ket_qua(file_ket_qua, file_chuan):
    """Chế độ 1: so ket_qua.csv với dap_an_chuan.csv."""
    doc = {_khoa(d["file"]): d for d in _doc_csv(file_ket_qua)}
    chuan = _doc_csv(file_chuan)
    tung_phieu, cac_dong = [], []
    for c in chuan:
        d = _tim(doc, c["file"])
        s = so_sanh(d, c)
        s["nan_duoc"] = int(d is not None)
        s["dung_het"] = int(d is not None and s["sbd"] and s["ma_de"] and s["p1"] == s["tong_p1"]
                            and s["p2"] == s["tong_p2"] and s["p3"] == s["tong_p3"])
        cac_dong.append(s)
        sai = [k for k in COT_P1 + COT_P2 + COT_P3 + ["sbd", "ma_de"]
               if d is not None and _chuan(d.get(k)) != _chuan(c.get(k))]
        tung_phieu.append({"file": c["file"], "nan_duoc": s["nan_duoc"], "sbd": s["sbd"], "ma_de": s["ma_de"],
                           "p1": f"{s['p1']}/{s['tong_p1']}", "p2": f"{s['p2']}/{s['tong_p2']}",
                           "p3": f"{s['p3']}/{s['tong_p3']}", "muc_sai": " ".join(sai)})
    ra = os.path.join(os.path.dirname(os.path.abspath(file_ket_qua)), "danh_gia.csv")
    _ghi_csv(ra, tung_phieu)
    _in_bang(f"Độ chính xác trên {len(chuan)} phiếu đã soát:", _tong_hop(cac_dong))
    for p in tung_phieu:
        if p["muc_sai"] or not p["nan_duoc"]:
            print(f"  ✗ {p['file']}: " + (p["muc_sai"] if p["nan_duoc"] else "không nắn được"))
    print(f"\nChi tiết từng phiếu: {ra}")


def _xoay_nghieng(img, goc):
    """Xoay một góc nhỏ quanh tâm, nới khung ảnh để không mất góc phiếu, nền trắng."""
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), goc, 1.0)
    c, s = abs(M[0, 0]), abs(M[0, 1])
    nw, nh = int(h * s + w * c), int(h * c + w * s)
    M[0, 2] += nw / 2 - w / 2
    M[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(img, M, (nw, nh), borderValue=(255, 255, 255))


def _nhieu(img, sigma):
    """Nhiễu Gauss cố định hạt giống; dùng int16 thay vì float64 để đỡ tốn RAM với ảnh lớn."""
    cv2.setRNGSeed(0)
    nhieu = np.empty((img.shape[0], img.size // img.shape[0]), np.int16)
    cv2.randn(nhieu, 0, sigma)
    return np.clip(img.astype(np.int16) + nhieu.reshape(img.shape), 0, 255).astype(np.uint8)


def _jpeg(img, chat_luong):
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, chat_luong])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def _mo(img):
    k = max(3, int(img.shape[1] * 0.004) | 1)
    return cv2.GaussianBlur(img, (k, k), 0)


DIEU_KIEN = [
    ("ảnh gốc", lambda a: a),
    ("xoay 90°", lambda a: cv2.rotate(a, cv2.ROTATE_90_CLOCKWISE)),
    ("xoay 180°", lambda a: cv2.rotate(a, cv2.ROTATE_180)),
    ("nghiêng +5°", lambda a: _xoay_nghieng(a, 5)),
    ("nghiêng -5°", lambda a: _xoay_nghieng(a, -5)),
    ("mờ (Gauss ~0.4% bề ngang)", _mo),
    ("nhiễu Gauss σ=15", lambda a: _nhieu(a, 15)),
    ("tối (×0.6)", lambda a: cv2.convertScaleAbs(a, alpha=0.6)),
    ("sáng (+50)", lambda a: cv2.add(a, np.full_like(a, 50))),
    ("nén JPEG chất lượng 25", lambda a: _jpeg(a, 25)),
    ("cắt 10% phía trên", lambda a: a[int(a.shape[0] * 0.10):]),
    ("cắt 15% phía dưới", lambda a: a[:int(a.shape[0] * 0.85)]),
]


def doc_phieu(img):
    """Chạy toàn bộ quy trình trên 1 ảnh. Trả về dict hàng (hang_tu_kq) hoặc None nếu không nắn được."""
    warped, info = nan_phieu(img)
    if warped is None:
        return None
    return hang_tu_kq(decoder.giai_ma(detector.do_cac_o(warped, info.get("vung_anh"))))


def danh_gia_ben_vung(thu_muc, so_anh=20, file_chuan=None):
    """Chế độ 2: đọc từng ảnh dưới các điều kiện trong DIEU_KIEN và so với kết quả chuẩn."""
    chuan_csv = {_khoa(d["file"]): d for d in _doc_csv(file_chuan)} if file_chuan else {}
    files = liet_ke_anh(thu_muc, bo_qua=[config.OUTPUT_DIR])
    if chuan_csv:
        files = [f for f in files if _tim(chuan_csv, f) is not None]
    files = files[:so_anh]
    theo_dk = {ten: [] for ten, _ in DIEU_KIEN}
    for f in files:
        img = doc_anh(os.path.join(thu_muc, f))
        if img is None:
            continue
        chuan = _tim(chuan_csv, f) if chuan_csv else doc_phieu(img)
        if chuan is None:
            print(f"  bỏ qua {f}: ảnh gốc không nắn được nên không có kết quả để so")
            continue
        dong = []
        for ten, bien_doi in DIEU_KIEN:
            d = doc_phieu(bien_doi(img))
            s = so_sanh(d, chuan)
            s["nan_duoc"] = int(d is not None)
            s["dung_het"] = int(d is not None and s["sbd"] and s["ma_de"] and s["p1"] == s["tong_p1"]
                                and s["p2"] == s["tong_p2"] and s["p3"] == s["tong_p3"])
            theo_dk[ten].append(s)
            dong.append("✓" if s["dung_het"] else ("✗" if d is None else "~"))
        print(f"  {f}: {' '.join(dong)}")
    bang = [{"dieu_kien": ten, **_tong_hop(ds)} for ten, ds in theo_dk.items() if ds]
    if not bang:
        print("Không có ảnh nào để đánh giá.")
        return
    ra = os.path.join(config.OUTPUT_DIR, "danh_gia_ben_vung.csv")
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    _ghi_csv(ra, bang)
    print("\nKý hiệu từng ảnh: ✓ đúng hết, ~ nắn được nhưng có mục sai, ✗ không nắn được "
          "(theo thứ tự điều kiện bên dưới)")
    print(f"\n{'Điều kiện':<28}{'nắn được':>9}{'SBD':>8}{'mã đề':>8}{'P.I':>8}{'P.II':>8}{'P.III':>8}{'đúng hết':>10}")
    for b in bang:
        print(f"{b['dieu_kien']:<28}{b['nan_duoc_%']:>9}{b['sbd_dung_%']:>8}{b['ma_de_dung_%']:>8}"
              f"{b['p1_dung_%']:>8}{b['p2_y_dung_%']:>8}{b['p3_dung_%']:>8}{b['phieu_dung_het_%']:>10}")
    print(f"\n(%; {bang[0]['so_phieu']} phiếu) Đã ghi: {ra}")


def main(argv):
    if not argv or argv[0] not in ("ket-qua", "ben-vung"):
        print(__doc__)
        return 1
    if argv[0] == "ket-qua":
        file_kq = argv[1] if len(argv) > 1 else os.path.join(config.OUTPUT_DIR, "ket_qua.csv")
        file_chuan = argv[2] if len(argv) > 2 else os.path.join(config.BASE_DIR, "test", "dap_an_chuan.csv")
        for p in (file_kq, file_chuan):
            if not os.path.isfile(p):
                print(f"Không thấy file: {p}")
                return 1
        danh_gia_ket_qua(file_kq, file_chuan)
        return 0
    con_lai, so_anh, file_chuan = [], 20, None
    i = 1
    while i < len(argv):
        if argv[i] == "--so-anh" and i + 1 < len(argv):
            so_anh, i = int(argv[i + 1]), i + 1
        elif argv[i] == "--dap-an-chuan" and i + 1 < len(argv):
            file_chuan, i = argv[i + 1], i + 1
        else:
            con_lai.append(argv[i])
        i += 1
    thu_muc = con_lai[0] if con_lai else config.INPUT_DIR
    if not os.path.isdir(thu_muc):
        print(f"Không thấy thư mục ảnh: {thu_muc}")
        return 1
    danh_gia_ben_vung(thu_muc, so_anh, file_chuan)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
