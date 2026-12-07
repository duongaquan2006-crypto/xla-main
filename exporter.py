"""Xuất kết quả: file CSV tổng hợp (mở được bằng Excel), file JSON theo mẫu output.json
của đề bài, và ảnh kiểm tra từng phiếu.

Định dạng JSON (danh sách, mỗi phiếu một object):
  org   đường dẫn ảnh gốc;  out  đường dẫn ảnh kết quả đã đánh dấu
  warn  chuỗi các cảnh báo nối bằng "; ";  err  danh sách lỗi (không nắn được phiếu, ...)
  res.fc  Phần I, khóa "1".."40": danh sách chỉ số ô đã tô (0=A, 1=B, 2=C, 3=D); tô nhiều ô -> nhiều chỉ số
  res.tf  Phần II, khóa "1".."32" = câu 1 ý a, b, c, d, câu 2 ý a, ...: [0] = Đúng, [1] = Sai
  res.dg  Phần III, khóa "1".."6": chuỗi đáp số như thí sinh tô, vd "-0,5"
  sbd, mdt  số báo danh, mã đề thi
Phiếu lỗi vẫn có object: res đủ khóa nhưng rỗng, err ghi lý do.
"""
import csv
import json
import cv2
import decoder

SO_CAU_FC, SO_Y_TF, SO_CAU_DG = 40, 32, 6

MAU = {
    decoder.CHAC: (0, 170, 0),
    decoder.MO: (0, 140, 255),
    decoder.NHIEU_O: (0, 0, 255),
    decoder.KHONG_CHAC: (255, 0, 255),
}


COT_DIEM = ["tong_diem", "diem_p1", "diem_p2", "diem_p3", "dung_p1", "dung_p2", "dung_p3"]


def cac_cot(so_cau_p1=40, so_cau_p2=8, so_cau_p3=6):
    return (["file", "sbd", "ma_de"] + COT_DIEM + ["chieu", "goc_xoay", "so_khung_khop"]
            + [f"P1_{i}" for i in range(1, so_cau_p1 + 1)]
            + [f"P2_{i}" for i in range(1, so_cau_p2 + 1)]
            + [f"P3_{i}" for i in range(1, so_cau_p3 + 1)]
            + ["so_canh_bao", "canh_bao"])


def dong_csv(ten_file, info, kq, diem=None):
    """Ghép thông tin nắn phiếu + kết quả giải mã (+ điểm nếu đã chấm) thành 1 dòng CSV."""
    diem = diem or {}
    return ([ten_file, kq["sbd"], kq["ma_de"]] + [diem.get(c, "") for c in COT_DIEM]
            + [info.get("chieu", ""), info.get("goc_xoay", ""), info.get("so_khung_khop", "")]
            + kq["phan1"] + kq["phan2"] + kq["phan3"]
            + [len(kq["canh_bao"]), "; ".join(kq["canh_bao"])])


def ghi_csv(duong_dan, cac_dong):
    """utf-8-sig để Excel hiển thị đúng tiếng Việt.
    Lưu ý: mở thẳng bằng Excel thì SBD '0123' sẽ hiện thành 123; muốn giữ số 0 đầu
    thì dùng Data > From Text/CSV và đặt cột sbd, ma_de kiểu Text."""
    with open(duong_dan, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cac_cot())
        w.writerows(cac_dong)


def du_lieu_json(duong_dan_goc, duong_dan_ket_qua="", kq=None, loi=()):
    """Một object JSON theo mẫu output.json. kq = None khi phiếu lỗi (không nắn được, ...)."""
    fc = {str(i + 1): [] for i in range(SO_CAU_FC)}
    tf = {str(i + 1): [] for i in range(SO_Y_TF)}
    dg = {str(i + 1): "" for i in range(SO_CAU_DG)}
    if kq is not None:
        for i, chon in enumerate(kq["chi_so"]["fc"][:SO_CAU_FC]):
            fc[str(i + 1)] = [int(c) for c in chon]
        for i, chon in enumerate(kq["chi_so"]["tf"][:SO_Y_TF]):
            tf[str(i + 1)] = [int(c) for c in chon]
        for i, dap_so in enumerate(kq["phan3"][:SO_CAU_DG]):
            dg[str(i + 1)] = dap_so
    return {
        "org": duong_dan_goc.replace("\\", "/"),
        "out": duong_dan_ket_qua.replace("\\", "/"),
        "warn": "; ".join(kq["canh_bao"]) if kq else "",
        "err": list(loi),
        "res": {"fc": fc, "tf": tf, "dg": dg},
        "sbd": kq["sbd"] if kq else "",
        "mdt": kq["ma_de"] if kq else "",
    }


def ghi_json(duong_dan, cac_phieu):
    """Ghi danh sách object JSON (utf-8, giữ nguyên tiếng Việt)."""
    with open(duong_dan, "w", encoding="utf-8") as f:
        json.dump(cac_phieu, f, ensure_ascii=False, indent=4)


def ve_ket_qua(warped, kq, diem=None):
    """Vẽ vòng tròn quanh các ô đã nhận / nghi ngờ và in SBD, mã đề, điểm lên góc ảnh."""
    anh = warped.copy()
    for x, y, trang_thai in kq["danh_dau"]:
        cv2.circle(anh, (x, y), 10, MAU[trang_thai], 2)
    dong_dau = f"SBD {kq['sbd'] or '?'}  MA DE {kq['ma_de'] or '?'}"
    if diem:
        dong_dau += f"  DIEM {diem['tong_diem']}"
    cv2.putText(anh, dong_dau, (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    if kq["canh_bao"]:
        cv2.putText(anh, f"{len(kq['canh_bao'])} canh bao - xem file CSV", (20, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    return anh
