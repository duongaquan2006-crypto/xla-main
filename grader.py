"""Chấm điểm kết quả giải mã (decoder.py) theo file đáp án.

File đáp án là CSV (lưu từ Excel bằng "CSV UTF-8"), mỗi dòng 1 câu:
    ma_de,phan,cau,dap_an,diem
    913,1,1,D,
    913,2,1,ĐSSĐ,
    913,3,1,"1,5",0.5
  - phan 1: dap_an là A/B/C/D
  - phan 2: dap_an là 4 ký tự cho ý a-d, Đ (hoặc D) = Đúng, S = Sai
  - phan 3: dap_an là đáp số như thí sinh tô, vd -2 / 1,5 / 140
  - cột diem không bắt buộc; để trống thì dùng điểm mặc định trong config.py
    (Phần II luôn tính theo số ý đúng: config.DIEM_P2_THEO_SO_Y_DUNG)
Câu nào không có trong file đáp án thì không chấm.
"""
import csv
import config

SO_CAU = {1: 40, 2: 8, 3: 6}


def khoa_ma_de(ma_de):
    """'013' và '13' (Excel hay bỏ số 0 đầu) coi là cùng một mã đề."""
    ma_de = str(ma_de).strip()
    return str(int(ma_de)) if ma_de.isdigit() else ma_de


def _chuan_hoa_p2(s):
    return s.strip().upper().replace("Đ", "D")


def _chuan_hoa_p3(s):
    return s.strip().replace(" ", "").replace(".", ",")


def _cung_dap_so(a, b):
    """So đáp số Phần III: giống chuỗi, hoặc cùng giá trị số (1,50 = 1,5)."""
    a, b = _chuan_hoa_p3(a), _chuan_hoa_p3(b)
    if not a or not b or "_" in a or "*" in a:
        return False
    if a == b:
        return True
    try:
        return float(a.replace(",", ".")) == float(b.replace(",", "."))
    except ValueError:
        return False


def doc_dap_an(duong_dan):
    """Trả về {mã_đề: {1: {câu: (đáp_án, điểm)}, 2: {câu: (đáp_án, None)}, 3: {câu: (đáp_án, điểm)}}}.
    Sai định dạng -> ValueError có ghi rõ dòng nào."""
    dap_an = {}
    with open(duong_dan, newline="", encoding="utf-8-sig") as f:
        doc = csv.DictReader(f)
        thieu = {"ma_de", "phan", "cau", "dap_an"} - set(doc.fieldnames or [])
        if thieu:
            raise ValueError(f"{duong_dan}: thiếu cột {', '.join(sorted(thieu))}")
        for so_dong, dong in enumerate(doc, start=2):
            if not any((v or "").strip() for v in dong.values()):
                continue
            noi = f"{duong_dan} dòng {so_dong}"
            try:
                phan, cau = int(dong["phan"]), int(dong["cau"])
            except (TypeError, ValueError):
                raise ValueError(f"{noi}: cột phan/cau phải là số")
            if phan not in SO_CAU or not 1 <= cau <= SO_CAU[phan]:
                raise ValueError(f"{noi}: phần {phan} câu {cau} không có trên phiếu")
            da = (dong["dap_an"] or "").strip()
            if phan == 1:
                da = da.upper()
                if da not in ("A", "B", "C", "D"):
                    raise ValueError(f"{noi}: đáp án Phần I phải là A/B/C/D, đang là '{da}'")
            elif phan == 2:
                da = _chuan_hoa_p2(da)
                if len(da) != 4 or set(da) - {"D", "S"}:
                    raise ValueError(f"{noi}: đáp án Phần II phải gồm 4 ký tự Đ/S, đang là '{da}'")
            else:
                da = _chuan_hoa_p3(da)
                if not 1 <= len(da) <= 4 or set(da) - set("-,0123456789"):
                    raise ValueError(f"{noi}: đáp án Phần III phải là đáp số tối đa 4 ký tự, đang là '{da}'")

            diem = None
            if phan != 2:
                o_diem = (dong.get("diem") or "").strip().replace(",", ".")
                try:
                    diem = float(o_diem) if o_diem else (config.DIEM_P1 if phan == 1 else config.DIEM_P3)
                except ValueError:
                    raise ValueError(f"{noi}: cột diem phải là số, đang là '{o_diem}'")
            ma = khoa_ma_de(dong["ma_de"])
            dap_an.setdefault(ma, {1: {}, 2: {}, 3: {}})[phan][cau] = (da, diem)
    if not dap_an:
        raise ValueError(f"{duong_dan}: không có dòng đáp án nào")
    return dap_an


def cham(kq, dap_an):
    """kq: kết quả decoder.giai_ma(). Trả về (dict điểm, None) hoặc (None, lý_do_không_chấm)."""
    ma = khoa_ma_de(kq["ma_de"]) if kq["ma_de"] else ""
    if ma not in dap_an:
        return None, f"Không có đáp án cho mã đề '{kq['ma_de'] or '?'}' -> chưa chấm"
    da = dap_an[ma]

    d1 = sum(diem for cau, (dung, diem) in da[1].items() if kq["phan1"][cau - 1] == dung)
    dung1 = sum(1 for cau, (dung, _) in da[1].items() if kq["phan1"][cau - 1] == dung)

    d2, y_dung2 = 0.0, 0
    for cau, (dung, _) in da[2].items():
        tra_loi = _chuan_hoa_p2(kq["phan2"][cau - 1])
        so_y = sum(1 for a, b in zip(tra_loi, dung) if a == b)
        y_dung2 += so_y
        d2 += config.DIEM_P2_THEO_SO_Y_DUNG.get(so_y, 0.0)

    d3 = sum(diem for cau, (dung, diem) in da[3].items() if _cung_dap_so(kq["phan3"][cau - 1], dung))
    dung3 = sum(1 for cau, (dung, _) in da[3].items() if _cung_dap_so(kq["phan3"][cau - 1], dung))

    return {
        "diem_p1": round(d1, 2), "diem_p2": round(d2, 2), "diem_p3": round(d3, 2),
        "tong_diem": round(d1 + d2 + d3, 2),
        "dung_p1": f"{dung1}/{len(da[1])}", "dung_p2": f"{y_dung2}/{4 * len(da[2])} ý",
        "dung_p3": f"{dung3}/{len(da[3])}",
    }, None
