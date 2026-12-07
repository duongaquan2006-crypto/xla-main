"""Chấm hàng loạt: nắn phiếu -> đo ô -> giải mã -> chấm điểm -> xuất CSV.

Chạy:  python main.py                          (đọc ảnh trong config.INPUT_DIR)
       python main.py D:\\anh_phieu             (đọc ảnh trong thư mục chỉ định)
       python main.py output --da-nan           (chấm lại các ảnh warped_*.jpg đã nắn, bỏ bước nắn)
       python main.py D:\\anh --dap-an D:\\dap_an.csv
File đáp án: nếu không truyền --dap-an thì tự dùng dap_an.csv cạnh code (nếu có);
không có đáp án thì vẫn đọc phiếu, chỉ không tính điểm. Định dạng: xem grader.py.
Kết quả trong config.OUTPUT_DIR:
  warped_<tên>.jpg       ảnh đã nắn
  kiem_tra/<tên>.jpg     ảnh đánh dấu các ô đã nhận (xanh), tô mờ (cam), tô nhiều (đỏ), bỏ qua (tím)
  ket_qua.csv            bảng kết quả tất cả phiếu thành công
  output.json            kết quả theo mẫu của đề (cả phiếu lỗi, có lý do trong "err")
Giao diện cửa sổ: python app.py.  Đánh giá độ chính xác: python danh_gia.py (xem file đó)
"""
import os
import sys
import cv2
import config
import decoder
import detector
import exporter
import grader
from image_io import doc_anh, ghi_anh
from warp import warp_paper

CAC_CHIEU_XOAY = [
    (None, "giữ nguyên"),
    (cv2.ROTATE_180, "xoay 180°"),
    (cv2.ROTATE_90_CLOCKWISE, "xoay 90° thuận"),
    (cv2.ROTATE_90_COUNTERCLOCKWISE, "xoay 90° ngược"),
]
DUOI_ANH = ('.jpg', '.png', '.jpeg', '.bmp', '.tif', '.tiff')


def _diem_chieu(info):
    """Độ tin cậy của một lần nắn: ưu tiên số khung bảng khớp, rồi số vạch khớp."""
    return info["so_khung_khop"], info["so_vach_khop"]


def chon_chieu(img, debug=False):
    """Thử các chiều xoay và chọn chiều nắn tốt nhất.
    Không lấy chiều đầu tiên nắn được: ô tô đậm xếp thành cột trông giống vạch định vị, nên ở chiều
    sai vẫn có thể ghép được khoảng 20 vạch, nhưng khi đó gần như không khớp khung bảng nào.
    Chiều có ít nhất 7/9 khung và 30 vạch khớp thì nhận ngay, không thử tiếp.
    Trả về (ảnh_đã_xoay, ảnh_đã_nắn, info) hoặc (None, None, danh_sách_lý_do_lỗi)."""
    tot, cac_ly_do = None, []
    for chieu, ten in CAC_CHIEU_XOAY:
        thu = img if chieu is None else cv2.rotate(img, chieu)
        warped, info = warp_paper(thu, debug=debug)
        if warped is None:
            if not info.startswith("Ảnh nằm ngang"):
                cac_ly_do.append(info)
            continue
        info["chieu"] = ten
        if tot is None or _diem_chieu(info) > _diem_chieu(tot[2]):
            tot = (thu, warped, info)
        if info["so_khung_khop"] >= 7 and info["so_vach_khop"] >= 30:
            break
    if tot is None:
        return None, None, cac_ly_do
    return tot


def nan_phieu(img):
    """Nắn phiếu theo chiều tốt nhất (xem chon_chieu).
    Không chiều nào được: trả về lý do rõ nhất (ưu tiên "không đúng mẫu phiếu 2025")."""
    _, warped, info = chon_chieu(img)
    if warped is not None:
        return warped, info
    cac_ly_do = info
    sai_mau = [l for l in cac_ly_do if l.startswith("Không đúng mẫu")]
    if sai_mau:
        return None, sai_mau[0]
    return None, "Không ghép được vạch định vị ở mọi chiều xoay" + (f" ({cac_ly_do[0]})" if cac_ly_do else "")


def liet_ke_anh(thu_muc_vao, da_nan=False, bo_qua=()):
    """Danh sách đường dẫn tương đối của ảnh phiếu trong thu_muc_vao, đã sắp xếp.
    Bình thường quét cả thư mục con (bỏ qua các thư mục trong bo_qua, ví dụ thư mục kết quả);
    da_nan=True chỉ lấy warped_*.jpg ngay trong thư mục (không quét kiem_tra/ là ảnh đã vẽ)."""
    if da_nan:
        return sorted(f for f in os.listdir(thu_muc_vao)
                      if f.startswith("warped_") and f.lower().endswith(".jpg"))
    bo_qua = {os.path.normcase(os.path.abspath(p)) for p in bo_qua}
    ds = []
    for goc, cac_thu_muc, cac_file in os.walk(thu_muc_vao):
        cac_thu_muc[:] = sorted(d for d in cac_thu_muc
                                if os.path.normcase(os.path.abspath(os.path.join(goc, d))) not in bo_qua)
        for f in cac_file:
            if f.lower().endswith(DUOI_ANH):
                ds.append(os.path.relpath(os.path.join(goc, f), thu_muc_vao))
    return sorted(ds)


def _ten_ket_qua(duong_dan_tuong_doi, da_dung):
    """Tên (không đuôi, giữ thư mục con) cho file kết quả; trùng tên khác đuôi thì thêm đuôi vào."""
    ten = os.path.splitext(duong_dan_tuong_doi)[0]
    if os.path.normcase(ten) in da_dung:
        ten = ten + "_" + os.path.splitext(duong_dan_tuong_doi)[1].lstrip(".").lower()
    da_dung.add(os.path.normcase(ten))
    return ten


def cham_thu_muc(thu_muc_vao, thu_muc_ra=None, da_nan=False, dap_an=None, in_ra=print):
    """Xử lý mọi ảnh phiếu trong thu_muc_vao (kể cả thư mục con). Xem cham_cac_anh."""
    thu_muc_ra = thu_muc_ra or config.OUTPUT_DIR
    if not os.path.isdir(thu_muc_vao):
        raise FileNotFoundError(f"Không thấy thư mục ảnh: {thu_muc_vao}")
    files = liet_ke_anh(thu_muc_vao, da_nan, bo_qua=[thu_muc_ra])
    in_ra(f"Đang xử lý {len(files)} ảnh phiếu trong {thu_muc_vao} ...")
    return cham_cac_anh(thu_muc_vao, files, thu_muc_ra, da_nan, dap_an, in_ra)


def cham_anh_le(cac_duong_dan, thu_muc_ra=None, dap_an=None, in_ra=print):
    """Chấm một hoặc vài ảnh chọn lẻ (giao diện dùng). Xem cham_cac_anh."""
    cac_duong_dan = [os.path.abspath(p) for p in cac_duong_dan]
    goc = os.path.commonpath([os.path.dirname(p) for p in cac_duong_dan])
    in_ra(f"Đang xử lý {len(cac_duong_dan)} ảnh phiếu ...")
    return cham_cac_anh(goc, [os.path.relpath(p, goc) for p in cac_duong_dan],
                        thu_muc_ra or config.OUTPUT_DIR, False, dap_an, in_ra)


def cham_cac_anh(thu_muc_vao, files, thu_muc_ra, da_nan=False, dap_an=None, in_ra=print):
    """Chấm các ảnh files (đường dẫn tương đối so với thu_muc_vao), ghi kết quả vào thu_muc_ra.
    dap_an: kết quả grader.doc_dap_an() hoặc None (không chấm điểm).
    in_ra: hàm nhận 1 chuỗi để báo tiến độ (app.py truyền hàm của nó vào).
    Trả về (danh_sách_kết_quả, danh_sách_lỗi [(file, lý_do)], đường_dẫn_csv | None).
    Mỗi kết quả: {"file", "info", "kq", "diem", "anh_kiem_tra"}; "file" là đường dẫn tương đối.
    output.json được ghi cạnh ket_qua.csv, gồm cả phiếu lỗi."""
    thu_muc_kt = os.path.join(thu_muc_ra, "kiem_tra")
    os.makedirs(thu_muc_kt, exist_ok=True)
    ket_qua, loi, da_dung, ds_json = [], [], set(), []

    def bao_loi(filename, ly_do):
        in_ra(f"⚠ {filename}: {ly_do}")
        loi.append((filename, ly_do))
        ds_json.append(exporter.du_lieu_json(os.path.abspath(os.path.join(thu_muc_vao, filename)), loi=[ly_do]))

    for filename in files:
        img = doc_anh(os.path.join(thu_muc_vao, filename))
        if img is None:
            bao_loi(filename, "không đọc được ảnh")
            continue

        ten_goc = _ten_ket_qua(filename, da_dung)
        thu_muc_con = os.path.dirname(ten_goc)
        if thu_muc_con:
            os.makedirs(os.path.join(thu_muc_ra, thu_muc_con), exist_ok=True)
            os.makedirs(os.path.join(thu_muc_kt, thu_muc_con), exist_ok=True)
        if da_nan:
            if img.shape[:2] != (config.STANDARD_HEIGHT, config.STANDARD_WIDTH):
                bao_loi(filename, f"không phải ảnh đã nắn {config.STANDARD_WIDTH}x{config.STANDARD_HEIGHT}")
                continue
            warped, info = img, {"chieu": "đã nắn sẵn", "goc_xoay": 0, "so_khung_khop": "-"}
        else:
            warped, info = nan_phieu(img)
            if warped is None:
                bao_loi(filename, info)
                continue
            ghi_anh(os.path.join(thu_muc_ra, thu_muc_con, f"warped_{os.path.basename(ten_goc)}.jpg"), warped)

        kq = decoder.giai_ma(detector.do_cac_o(warped, info.pop("vung_anh", None)))
        kq["canh_bao"] = info.pop("canh_bao_nan", []) + kq["canh_bao"]
        diem = None
        if dap_an is not None:
            diem, ly_do = grader.cham(kq, dap_an)
            if ly_do:
                kq["canh_bao"].append(ly_do)

        anh_kt = os.path.join(thu_muc_kt, f"{ten_goc}.jpg")
        ghi_anh(anh_kt, exporter.ve_ket_qua(warped, kq, diem))
        ket_qua.append({"file": filename, "info": info, "kq": kq, "diem": diem, "anh_kiem_tra": anh_kt})
        ds_json.append(exporter.du_lieu_json(os.path.abspath(os.path.join(thu_muc_vao, filename)),
                                             os.path.abspath(anh_kt), kq))

        so_cb = len(kq["canh_bao"])
        in_ra(f"✓ {filename}: {info['chieu']}, nghiêng {info['goc_xoay']}°, "
              f"khớp {info['so_khung_khop']}/9 khung | SBD {kq['sbd'] or '?'}, mã đề {kq['ma_de'] or '?'}"
              + (f" | điểm {diem['tong_diem']}" if diem else "")
              + (f" | {so_cb} cảnh báo" if so_cb else ""))
        for cb in kq["canh_bao"]:
            in_ra(f"     - {cb}")

    duong_dan_csv = None
    if ket_qua:
        duong_dan_csv = os.path.join(thu_muc_ra, "ket_qua.csv")
        exporter.ghi_csv(duong_dan_csv, [exporter.dong_csv(r["file"], r["info"], r["kq"], r["diem"])
                                         for r in ket_qua])
    duong_dan_json = os.path.join(thu_muc_ra, "output.json")
    if ds_json:
        exporter.ghi_json(duong_dan_json, ds_json)

    so_cb = sum(1 for r in ket_qua if r["kq"]["canh_bao"])
    in_ra(f"\nXong: {len(ket_qua)} phiếu thành công, {len(loi)} phiếu lỗi, "
          f"{so_cb} phiếu có cảnh báo cần xem lại")
    if loi:
        in_ra("Phiếu lỗi: " + ", ".join(f for f, _ in loi))
    if duong_dan_csv:
        in_ra(f"Kết quả: {duong_dan_csv}\nẢnh kiểm tra: {thu_muc_kt}")
    if ds_json:
        in_ra(f"JSON: {duong_dan_json}")
    return ket_qua, loi, duong_dan_csv


def _doc_tham_so(argv):
    """Trả về (thư_mục_vào, đã_nắn, đường_dẫn_đáp_án | None)."""
    con_lai, da_nan, file_da = [], False, None
    i = 0
    while i < len(argv):
        if argv[i] == "--da-nan":
            da_nan = True
        elif argv[i] == "--dap-an" and i + 1 < len(argv):
            file_da = argv[i + 1]
            i += 1
        else:
            con_lai.append(argv[i])
        i += 1
    if file_da is None and os.path.isfile(config.DAP_AN_MAC_DINH):
        file_da = config.DAP_AN_MAC_DINH
    return (con_lai[0] if con_lai else config.INPUT_DIR), da_nan, file_da


def main(argv):
    thu_muc_vao, da_nan, file_da = _doc_tham_so(argv)
    dap_an = None
    if file_da:
        try:
            dap_an = grader.doc_dap_an(file_da)
        except (OSError, ValueError) as e:
            print(f"Lỗi file đáp án: {e}")
            return 1
        print(f"Dùng đáp án: {file_da} ({len(dap_an)} mã đề)")
    else:
        print("Không có file đáp án -> chỉ đọc phiếu, không tính điểm")
    try:
        cham_thu_muc(thu_muc_vao, da_nan=da_nan, dap_an=dap_an)
    except FileNotFoundError as e:
        print(f"{e}\nHãy tạo thư mục đó và chép ảnh phiếu vào, hoặc chạy: python main.py <thư_mục_ảnh>")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
