import cv2
import config


def preprocess_image(image):
    """Tiền xử lý ảnh (dùng cho detector sau này, warp.py không cần hàm này).
    Việc xoay phiếu đã do main.py xử lý nên ở đây không xoay nữa."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    denoised = cv2.medianBlur(gray, 3)
    blurred = cv2.GaussianBlur(denoised, config.BLUR_KERNEL, 0)

    clahe = cv2.createCLAHE(clipLimit=config.CLAHE_CLIP_LIMIT,
                            tileGridSize=config.CLAHE_GRID_SIZE)
    enhanced = clahe.apply(blurred)

    return gray, enhanced