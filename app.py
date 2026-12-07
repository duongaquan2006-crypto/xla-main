"""Giao diện cửa sổ để chấm phiếu, không cần gõ lệnh.
Chạy: python app.py
  1. Chọn file đáp án nếu muốn tính điểm (không bắt buộc) và thư mục kết quả
  2. Bấm "Chấm cả thư mục" (mọi ảnh trong thư mục ảnh, kể cả thư mục con)
     hoặc "Chọn ảnh lẻ và chấm..." (một hoặc vài ảnh)
  3. Bấm một dòng trong bảng để xem ảnh kiểm tra ở khung bên phải; bấm đúp để mở ảnh cỡ lớn
  4. "Mở CSV" / "Mở JSON" / "Mở thư mục kết quả" để xem file đã lưu
Dòng vàng = phiếu có cảnh báo cần xem lại, dòng đỏ = phiếu lỗi (không đọc được, sai mẫu...).
Dùng tkinter có sẵn trong Python; ảnh xem trước được OpenCV thu nhỏ và mã hoá PNG nên không cần Pillow.
"""
import base64
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2

import config
import grader
from image_io import doc_anh
from main import DUOI_ANH, cham_anh_le, cham_thu_muc

CAO_XEM_TRUOC = 560


def mo_file(duong_dan):
    """Mở file/thư mục bằng chương trình mặc định của Windows."""
    if os.path.exists(duong_dan):
        os.startfile(duong_dan)
    else:
        messagebox.showwarning("Không thấy", duong_dan)


def anh_tk(duong_dan, cao):
    """Đọc ảnh, thu nhỏ về chiều cao cao, trả về tk.PhotoImage (None nếu không đọc được)."""
    anh = doc_anh(duong_dan)
    if anh is None:
        return None
    ti_le = cao / anh.shape[0]
    anh = cv2.resize(anh, (max(1, int(anh.shape[1] * ti_le)), cao), interpolation=cv2.INTER_AREA)
    ok, png = cv2.imencode(".png", anh)
    return tk.PhotoImage(data=base64.b64encode(png.tobytes())) if ok else None


class UngDung(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chấm phiếu trắc nghiệm THPT 2025")
        self.geometry("1280x760")
        self.hang_doi = queue.Queue()
        self.ket_qua = {}
        self.dang_cham = False
        self.anh_dang_xem = None

        self.thu_muc_vao = tk.StringVar(value=config.INPUT_DIR)
        self.thu_muc_ra = tk.StringVar(value=config.OUTPUT_DIR)
        self.file_dap_an = tk.StringVar(
            value=config.DAP_AN_MAC_DINH if os.path.isfile(config.DAP_AN_MAC_DINH) else "")
        self.da_nan = tk.BooleanVar(value=False)

        self._tao_khung_chon()
        giua = ttk.PanedWindow(self, orient="horizontal")
        giua.pack(fill="both", expand=True, padx=8)
        giua.add(self._tao_bang(giua), weight=3)
        giua.add(self._tao_xem_truoc(giua), weight=2)
        self._tao_nhat_ky()
        self.after(100, self._doc_hang_doi)

    def _dong_chon(self, khung, hang, nhan, bien, chon_thu_muc):
        ttk.Label(khung, text=nhan).grid(row=hang, column=0, sticky="w", padx=4, pady=2)
        ttk.Entry(khung, textvariable=bien).grid(row=hang, column=1, sticky="ew", padx=4)

        def chon():
            if chon_thu_muc:
                p = filedialog.askdirectory(initialdir=bien.get() or config.BASE_DIR)
            else:
                p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("Tất cả", "*.*")])
            if p:
                bien.set(p)
        ttk.Button(khung, text="Chọn...", command=chon).grid(row=hang, column=2, padx=4)

    def _tao_khung_chon(self):
        khung = ttk.Frame(self, padding=8)
        khung.pack(fill="x")
        khung.columnconfigure(1, weight=1)
        self._dong_chon(khung, 0, "Thư mục ảnh phiếu:", self.thu_muc_vao, True)
        self._dong_chon(khung, 1, "File đáp án (không bắt buộc):", self.file_dap_an, False)
        self._dong_chon(khung, 2, "Thư mục kết quả:", self.thu_muc_ra, True)

        nut = ttk.Frame(khung)
        nut.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.nut_cham = ttk.Button(nut, text="Chấm cả thư mục", command=self._cham_thu_muc)
        self.nut_cham.pack(side="left")
        self.nut_anh_le = ttk.Button(nut, text="Chọn ảnh lẻ và chấm...", command=self._cham_anh_le)
        self.nut_anh_le.pack(side="left", padx=6)
        ttk.Checkbutton(nut, text="Ảnh đã nắn sẵn (warped_*.jpg)", variable=self.da_nan).pack(side="left", padx=6)
        ttk.Separator(nut, orient="vertical").pack(side="left", fill="y", padx=8)
        ra = self.thu_muc_ra
        ttk.Button(nut, text="Mở CSV",
                   command=lambda: mo_file(os.path.join(ra.get(), "ket_qua.csv"))).pack(side="left")
        ttk.Button(nut, text="Mở JSON",
                   command=lambda: mo_file(os.path.join(ra.get(), "output.json"))).pack(side="left", padx=6)
        ttk.Button(nut, text="Mở thư mục kết quả", command=lambda: mo_file(ra.get())).pack(side="left")

    def _tao_bang(self, cha):
        khung = ttk.Frame(cha)
        cot = ("file", "sbd", "ma_de", "diem", "p1", "p2", "p3", "canh_bao")
        tieu_de = ("File", "SBD", "Mã đề", "Điểm", "P.I đúng", "P.II đúng", "P.III đúng", "Cảnh báo / lỗi")
        rong = (190, 70, 55, 50, 60, 65, 70, 300)
        self.bang = ttk.Treeview(khung, columns=cot, show="headings")
        for c, t, w in zip(cot, tieu_de, rong):
            self.bang.heading(c, text=t)
            self.bang.column(c, width=w, anchor="w" if c in ("file", "canh_bao") else "center")
        self.bang.tag_configure("canh_bao", background="#fff2cc")
        self.bang.tag_configure("loi", background="#f8cbad")
        cuon = ttk.Scrollbar(khung, orient="vertical", command=self.bang.yview)
        self.bang.configure(yscrollcommand=cuon.set)
        self.bang.pack(side="left", fill="both", expand=True)
        cuon.pack(side="right", fill="y")
        self.bang.bind("<<TreeviewSelect>>", self._xem_truoc)
        self.bang.bind("<Double-1>", self._mo_anh_kiem_tra)
        return khung

    def _tao_xem_truoc(self, cha):
        khung = ttk.LabelFrame(cha, text="Ảnh kiểm tra (chọn một dòng)", padding=4)
        self.nhan_anh = ttk.Label(khung, anchor="center", text="Chưa có ảnh")
        self.nhan_anh.pack(fill="both", expand=True)
        return khung

    def _tao_nhat_ky(self):
        khung = ttk.LabelFrame(self, text="Nhật ký", padding=4)
        khung.pack(fill="x", padx=8, pady=8)
        self.nhat_ky = tk.Text(khung, height=8, wrap="word", state="disabled")
        self.nhat_ky.pack(fill="both", expand=True)

    def _ghi(self, dong):
        self.nhat_ky.configure(state="normal")
        self.nhat_ky.insert("end", dong + "\n")
        self.nhat_ky.see("end")
        self.nhat_ky.configure(state="disabled")

    def _chuan_bi(self):
        """Đọc đáp án, xoá kết quả cũ. Trả về (True, đáp_án | None) hoặc (False, None) nếu lỗi."""
        if self.dang_cham:
            return False, None
        dap_an = None
        if self.file_dap_an.get().strip():
            try:
                dap_an = grader.doc_dap_an(self.file_dap_an.get().strip())
            except (OSError, ValueError) as e:
                messagebox.showerror("Lỗi file đáp án", str(e))
                return False, None
        self.bang.delete(*self.bang.get_children())
        self.ket_qua.clear()
        self.nhan_anh.configure(image="", text="Chưa có ảnh")
        self.anh_dang_xem = None
        self.nhat_ky.configure(state="normal")
        self.nhat_ky.delete("1.0", "end")
        self.nhat_ky.configure(state="disabled")
        if dap_an:
            self._ghi(f"Dùng đáp án: {self.file_dap_an.get()} ({len(dap_an)} mã đề)")
        else:
            self._ghi("Không có file đáp án -> chỉ đọc phiếu, không tính điểm")
        return True, dap_an

    def _chay(self, ham, *tham_so):
        self.dang_cham = True
        self.nut_cham.configure(state="disabled", text="Đang chấm...")
        self.nut_anh_le.configure(state="disabled")
        threading.Thread(target=self._luong_cham, args=(ham,) + tham_so, daemon=True).start()

    def _cham_thu_muc(self):
        ok, dap_an = self._chuan_bi()
        if ok:
            self._chay(cham_thu_muc, self.thu_muc_vao.get(), self.thu_muc_ra.get(), self.da_nan.get(), dap_an)

    def _cham_anh_le(self):
        if self.dang_cham:
            return
        mau = " ".join(f"*{d} *{d.upper()}" for d in DUOI_ANH)
        cac_file = filedialog.askopenfilenames(title="Chọn ảnh phiếu", initialdir=self.thu_muc_vao.get(),
                                               filetypes=[("Ảnh phiếu", mau), ("Tất cả", "*.*")])
        if not cac_file:
            return
        ok, dap_an = self._chuan_bi()
        if ok:
            self._chay(cham_anh_le, list(cac_file), self.thu_muc_ra.get(), dap_an)

    def _luong_cham(self, ham, *tham_so):
        """Chạy ở luồng riêng để cửa sổ không bị treo; chỉ gửi dữ liệu qua hàng đợi."""
        try:
            ket_qua, loi, _ = ham(*tham_so, in_ra=lambda s: self.hang_doi.put(("log", s)))
            self.hang_doi.put(("xong", (ket_qua, loi)))
        except Exception as e:
            self.hang_doi.put(("loi", f"{type(e).__name__}: {e}"))

    def _doc_hang_doi(self):
        try:
            while True:
                loai, du_lieu = self.hang_doi.get_nowait()
                if loai == "log":
                    self._ghi(du_lieu)
                elif loai == "xong":
                    self._hien_ket_qua(*du_lieu)
                    self._ket_thuc()
                else:
                    self._ghi(f"LỖI: {du_lieu}")
                    messagebox.showerror("Lỗi", du_lieu)
                    self._ket_thuc()
        except queue.Empty:
            pass
        self.after(100, self._doc_hang_doi)

    def _ket_thuc(self):
        self.dang_cham = False
        self.nut_cham.configure(state="normal", text="Chấm cả thư mục")
        self.nut_anh_le.configure(state="normal")

    def _hien_ket_qua(self, ket_qua, loi):
        for r in ket_qua:
            kq, d = r["kq"], r["diem"] or {}
            id_dong = self.bang.insert("", "end", values=(
                r["file"], kq["sbd"] or "?", kq["ma_de"] or "?", d.get("tong_diem", ""),
                d.get("dung_p1", ""), d.get("dung_p2", ""), d.get("dung_p3", ""),
                "; ".join(kq["canh_bao"])), tags=("canh_bao",) if kq["canh_bao"] else ())
            self.ket_qua[id_dong] = r
        for ten, ly_do in loi:
            self.bang.insert("", "end", values=(ten, "", "", "", "", "", "", f"LỖI: {ly_do}"), tags=("loi",))
        dau_tien = self.bang.get_children()
        if dau_tien:
            self.bang.selection_set(dau_tien[0])

    def _xem_truoc(self, _event):
        chon = self.bang.focus() or (self.bang.selection() or [""])[0]
        if chon not in self.ket_qua:
            self.nhan_anh.configure(image="", text="Phiếu lỗi: không có ảnh kiểm tra")
            self.anh_dang_xem = None
            return
        cao = max(200, min(CAO_XEM_TRUOC, self.nhan_anh.winfo_height() - 8))
        self.anh_dang_xem = anh_tk(self.ket_qua[chon]["anh_kiem_tra"], cao)
        if self.anh_dang_xem is None:
            self.nhan_anh.configure(image="", text="Không đọc được ảnh kiểm tra")
        else:
            self.nhan_anh.configure(image=self.anh_dang_xem, text="")

    def _mo_anh_kiem_tra(self, _event):
        chon = self.bang.focus()
        if chon in self.ket_qua:
            mo_file(self.ket_qua[chon]["anh_kiem_tra"])


if __name__ == "__main__":
    UngDung().mainloop()
