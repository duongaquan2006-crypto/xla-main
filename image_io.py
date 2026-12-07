"""Đọc/ghi ảnh an toàn với đường dẫn có dấu tiếng Việt trên Windows.
cv2.imread / cv2.imwrite không đọc được đường dẫn Unicode trên Windows,
nên đọc file thành mảng byte rồi giải mã bằng cv2.imdecode."""
import os
import cv2
import numpy as np


def doc_anh(duong_dan):
    """Trả về ảnh BGR, hoặc None nếu file hỏng / không đọc được."""
    try:
        du_lieu = np.fromfile(duong_dan, dtype=np.uint8)
    except OSError:
        return None
    if du_lieu.size == 0:
        return None
    return cv2.imdecode(du_lieu, cv2.IMREAD_COLOR)


def ghi_anh(duong_dan, anh, chat_luong_jpg=92):
    """Ghi ảnh theo đuôi file (.jpg, .png, ...). Trả về True nếu thành công."""
    duoi = os.path.splitext(duong_dan)[1] or ".jpg"
    tham_so = [cv2.IMWRITE_JPEG_QUALITY, chat_luong_jpg] if duoi.lower() in (".jpg", ".jpeg") else []
    ok, buf = cv2.imencode(duoi, anh, tham_so)
    if not ok:
        return False
    buf.tofile(duong_dan)
    return True
