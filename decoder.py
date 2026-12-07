"""Từ điểm các ô (detector.py) -> SBD, mã đề, đáp án 3 phần + danh sách cảnh báo.

Quy tắc cho mỗi nhóm ô loại trừ nhau (4 ô của 1 câu Phần I, 10 ô của 1 cột SBD,
2 ô Đúng/Sai của 1 ý Phần II, các ô của 1 cột ký tự Phần III):
  - nền = phân vị 25% điểm của cả vùng trên chính phiếu đó
  - ô "chắc chắn" : điểm >= max(FILL_MIN, nền + FILL_MARGIN)
                    và (điểm - nền) >= MULTI_RATIO * (điểm ô tối nhất - nền)
      1 ô  -> chọn ô đó;  >= 2 ô -> tô nhiều ô (ghi "*", cảnh báo)
  - không có ô chắc chắn: nếu đúng 1 ô vượt nền + WEAK_MARGIN và gấp WEAK_CONTRAST lần
      ô tối thứ hai -> nhận là tô mờ (cảnh báo); còn vết mờ khác -> để trống (cảnh báo)
  - ô "lệch tâm" không được nhận là tô mờ, chỉ cảnh báo: vành tại tâm dò được nhạt hơn
      VANH_LECH * trung vị vành của vùng, tức tâm thật nằm ngoài cửa sổ dò và lòng ô đo được
      đang dính viền in của ô (hàng 9 Phần III phiếu 0142 sau khi nắn lại)
Ký hiệu trong kết quả: "_" = ô/cột để trống, "*" = tô nhiều ô.
"""
import numpy as np
import config

TRONG, NHIEU = -1, -2

CHAC, MO, NHIEU_O, KHONG_CHAC = "chac", "mo", "nhieu", "khong_chac"


def _nen(*cac_mang):
    """Phân vị 25% của tất cả điểm trong vùng (đa số ô trên phiếu là ô trống)."""
    v = np.sort(np.concatenate([np.ravel(m) for m in cac_mang]))
    return float(v[int(len(v) * 0.25)])


def _lech_tam(vanh, *vung_tham_chieu):
    """Cờ lệch tâm cho từng ô của mảng vanh, so với trung vị vành của các vùng tham chiếu."""
    trung_vi = float(np.median(np.concatenate([np.ravel(v) for v in vung_tham_chieu])))
    return np.asarray(vanh) < config.VANH_LECH * trung_vi


def chon_o(diem, nen, lech=None):
    """diem: điểm các ô trong 1 nhóm loại trừ nhau; lech: cờ lệch tâm từng ô (tùy chọn).
    Trả về (chỉ_số | TRONG | NHIEU, trạng_thái | None, [chỉ số các ô cần đánh dấu])."""
    diem = np.asarray(diem, dtype=np.float64)
    nguong = max(config.FILL_MIN, nen + config.FILL_MARGIN)
    cao_nhat = diem.max()
    chac = [i for i, v in enumerate(diem)
            if v >= nguong and v - nen >= config.MULTI_RATIO * (cao_nhat - nen)]
    if len(chac) == 1:
        return chac[0], CHAC, chac
    if len(chac) > 1:
        return NHIEU, NHIEU_O, chac

    nghi = [i for i, v in enumerate(diem) if v >= nen + config.WEAK_MARGIN]
    if not nghi:
        return TRONG, None, []
    giam_dan = np.sort(diem)[::-1]
    thu_hai = giam_dan[1] if len(giam_dan) > 1 else 0.0
    if (len(nghi) == 1 and giam_dan[0] >= config.WEAK_CONTRAST * max(thu_hai, 0.01)
            and not (lech is not None and lech[nghi[0]])):
        return nghi[0], MO, nghi
    return TRONG, KHONG_CHAC, nghi


class _BoGiaiMa:
    def __init__(self, do):
        self.do = do
        self.canh_bao = []
        self.danh_dau = []
        self.chon = []
        self.ngoai_anh = {}

    def ngoai(self, vung):
        """Cờ "ô nằm ngoài phần ảnh gốc" của một vùng (mảng False nếu detector không có thông tin)."""
        v = self.do[vung]
        return v.get("ngoai", np.zeros(np.shape(v["diem"]), bool))

    def nhom(self, ten, diem, tam, nen, nhan, lech=None, ngoai=None):
        """Quyết định 1 nhóm, ghi cảnh báo/đánh dấu. Trả về ký tự kết quả.
        self.chon = chỉ số các ô được tính là đã tô (1 ô, hoặc nhiều ô nếu tô nhiều; vết mờ không tính).
        Nhóm có ô nằm ngoài ảnh (phiếu bị cắt) -> không đọc, trả "_" và đếm để cảnh báo gộp theo phần."""
        if ngoai is not None and np.any(ngoai):
            phan = ten.split(" câu")[0].split(" cột")[0]
            self.ngoai_anh[phan] = self.ngoai_anh.get(phan, 0) + 1
            self.chon = []
            return "_"
        k, trang_thai, cac_o = chon_o(diem, nen, lech)
        self.chon = list(cac_o) if trang_thai in (CHAC, MO, NHIEU_O) else []
        for i in cac_o:
            self.danh_dau.append((int(tam[i][0]), int(tam[i][1]), trang_thai))
        if trang_thai == NHIEU_O:
            self.canh_bao.append(f"{ten}: tô nhiều ô")
        elif trang_thai == MO:
            self.canh_bao.append(f"{ten}: tô mờ, đã nhận {nhan[k]}")
        elif trang_thai == KHONG_CHAC:
            self.canh_bao.append(f"{ten}: có vết mờ, không chắc -> để trống")
        if k == TRONG:
            return "_"
        if k == NHIEU:
            return "*"
        return nhan[k]

    def chuoi_so(self, ten, vung, so_cot):
        """SBD / mã đề: mỗi cột chọn 1 chữ số 0-9; bỏ cột trống ở 2 đầu."""
        sbd, ma_de = self.do["sbd"], self.do["ma_de"]
        d, t = self.do[vung]["diem"], self.do[vung]["tam"]
        nen = _nen(sbd["diem"], ma_de["diem"])
        lech = _lech_tam(self.do[vung]["vanh"], sbd["vanh"], ma_de["vanh"])
        ng = self.ngoai(vung)
        tho = "".join(self.nhom(f"{ten} cột {c + 1}", d[:, c], t[:, c], nen, "0123456789", lech[:, c], ng[:, c])
                      for c in range(so_cot))
        gon = tho.strip("_")
        if "_" in gon:
            self.canh_bao.append(f"{ten}: có cột trống ở giữa ({tho})")
        return gon

    def phan1(self):
        """Trả về (danh sách đáp án 'A'..'D' / '*' / '', danh sách chỉ số ô đã tô của từng câu)."""
        d, t, v = self.do["p1"]["diem"], self.do["p1"]["tam"], self.do["p1"]["vanh"]
        nen, lech, ng = _nen(d), _lech_tam(v, v), self.ngoai("p1")
        kq, chi_so = [], []
        for q in range(d.shape[0]):
            kq.append(self.nhom(f"Phần I câu {q + 1}", d[q], t[q], nen, "ABCD", lech[q], ng[q]).replace("_", ""))
            chi_so.append(self.chon)
        return kq, chi_so

    def phan2(self):
        """Trả về (chuỗi 'ĐS_*' 4 ý của từng câu, danh sách chỉ số ô đã tô của từng ý theo thứ tự
        câu 1a, 1b, 1c, 1d, câu 2a, ...; 0 = Đúng, 1 = Sai)."""
        d, t, v = self.do["p2"]["diem"], self.do["p2"]["tam"], self.do["p2"]["vanh"]
        nen, lech, ng = _nen(d), _lech_tam(v, v), self.ngoai("p2")
        kq, chi_so = [], []
        for q in range(d.shape[0]):
            s = ""
            for y in range(d.shape[1]):
                s += self.nhom(f"Phần II câu {q + 1}{'abcd'[y]}", d[q, y], t[q, y], nen, "ĐS",
                               lech[q, y], ng[q, y])
                chi_so.append(self.chon)
            kq.append("" if s == "_" * len(s) else s)
        return kq, chi_so

    def phan3(self):
        so, tru, phay = self.do["p3_so"], self.do["p3_tru"], self.do["p3_phay"]
        nen = _nen(so["diem"])
        lech_so = _lech_tam(so["vanh"], so["vanh"])
        lech_tru = _lech_tam(tru["vanh"], so["vanh"])
        lech_phay = _lech_tam(phay["vanh"], so["vanh"])
        ng_so, ng_tru, ng_phay = self.ngoai("p3_so"), self.ngoai("p3_tru"), self.ngoai("p3_phay")
        kq = []
        for q in range(so["diem"].shape[0]):
            ky_tu = ""
            for c in range(so["diem"].shape[1]):
                diem, tam, lech, ngoai, nhan = [], [], [], [], []
                for vung, co, ng, cac_cot, ky in ((tru, lech_tru, ng_tru, config.P3_MINUS_COLS, "-"),
                                                  (phay, lech_phay, ng_phay, config.P3_COMMA_COLS, ",")):
                    if c in cac_cot:
                        j = cac_cot.index(c)
                        diem.append(vung["diem"][q, j]); tam.append(vung["tam"][q, j])
                        lech.append(co[q, j]); ngoai.append(ng[q, j]); nhan.append(ky)
                diem += list(so["diem"][q, c]); tam += list(so["tam"][q, c])
                lech += list(lech_so[q, c]); ngoai += list(ng_so[q, c]); nhan += list("0123456789")
                ky_tu += self.nhom(f"Phần III câu {q + 1} cột {c + 1}", diem, tam, nen, nhan, lech, ngoai)
            gon = ky_tu.strip("_")
            if "_" in gon:
                self.canh_bao.append(f"Phần III câu {q + 1}: có cột trống ở giữa ({ky_tu})")
            kq.append(gon)
        return kq


def giai_ma(do):
    """do: kết quả detector.do_cac_o(). Trả về dict kết quả của 1 phiếu."""
    g = _BoGiaiMa(do)
    sbd = g.chuoi_so("SBD", "sbd", len(config.SBD_COLS_X))
    ma_de = g.chuoi_so("Mã đề", "ma_de", len(config.MA_DE_COLS_X))
    p1, chi_so_p1 = g.phan1()
    p2, chi_so_p2 = g.phan2()
    kq = {
        "sbd": sbd,
        "ma_de": ma_de,
        "phan1": p1,
        "phan2": p2,
        "phan3": g.phan3(),
        "chi_so": {"fc": chi_so_p1, "tf": chi_so_p2},
    }
    for phan, so_nhom in g.ngoai_anh.items():
        g.canh_bao.append(f"{phan}: {so_nhom} nhóm ô nằm ngoài ảnh (phiếu bị cắt) -> không đọc được")
    kq["canh_bao"] = g.canh_bao
    kq["danh_dau"] = g.danh_dau
    return kq
