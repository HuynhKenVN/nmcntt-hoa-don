"""
Năm tool OCR cùng một giao diện:  doc(duong_dan_anh) -> str   (mỗi dòng chữ trên bill là một dòng).

    from ocr import tao
    doc = tao("google lens")        # nạp mô hình một lần
    chu = doc("img/bill01.jpg")

Tool: google lens, paddleocr, easyocr, tesseract, vietocr.
Thử nhanh:  python ocr.py <ảnh> [tên tool]
"""
import os, re, sys, json, math, subprocess
from chung import BASE, mo_anh, strip_acc

TESSDATA = os.path.join(BASE, "tessdata")
LENS_JS = os.path.join(BASE, "lens.mjs")


class LoiOCR(RuntimeError):
    """Lỗi có thông báo rõ để hiện cho người dùng."""


# ---------------------------------------------------------------- xếp các ô chữ thành dòng
# Chữ thường nằm ĐẦU bill (tiêu đề, nhãn số/ngày, tiêu đề cột) và CUỐI bill (tổng, thanh toán, lời chào, QR).
# Dùng để chọn chiều đọc (đầu/cuối) khi ảnh bị xoay 180/270 độ. Không dùng "hotline": nhiều bill in nó ở đầu.
DAU_BILL = re.compile(r"^\W*(?:hoa don|phieu)(?:\s+(?:thanh toan|ban hang|ban le|tinh tien|thu))?\W*$|so hd|so hoa don|so phieu|ma hd|"
                      r"ngay\W{0,2}\d|ten hang|ten mon|\bstt\b|gio vao|description|^\W*san pham\W*$|don gia|\bdg\b|xuat hd")
CUOI_BILL = re.compile(r"tong cong|tong tien|tong thanh toan|tien mat|tien thua|tien nhan|tien khach|\bcash\b|\btotal\b|change|"
                       r"cam on|hen gap lai|quet ma|powered by|thank you|giu hoa don|tat ca|gia ban da|doi hang")


def _quay(o, k):
    """Quay TÂM các ô chữ k x 90 độ (k = 0..3) để chữ nằm ngang. Rộng/cao của ô luôn tính theo chiều chữ
    (rộng = dọc theo dòng chữ), nên không đổi khi quay."""
    if k == 0:
        return o
    if k == 1:
        return [(t[0], t[2], -t[1], t[3], t[4]) for t in o]
    if k == 2:
        return [(t[0], -t[1], -t[2], t[3], t[4]) for t in o]
    return [(t[0], -t[2], t[1], t[3], t[4]) for t in o]


def _chong_lan(o, chu_dung):
    """Số cặp ô chữ đè lên nhau đáng kể, giả sử chữ nằm ngang (chu_dung=False) hay đứng (True: ô bị dựng lên).
    Giả sử đúng thì các dòng chữ không đè nhau."""
    if chu_dung:
        o = [(t[0], t[1], t[2], t[4], t[3]) for t in o]
    n = 0
    for i in range(len(o)):
        for j in range(i + 1, len(o)):
            a, b = o[i], o[j]
            dx = min(a[1] + a[3] / 2, b[1] + b[3] / 2) - max(a[1] - a[3] / 2, b[1] - b[3] / 2)
            dy = min(a[2] + a[4] / 2, b[2] + b[4] / 2) - max(a[2] - a[4] / 2, b[2] - b[4] / 2)
            if dx > 0 and dy > 0 and dx * dy > 0.3 * min(a[3] * a[4], b[3] * b[4]):
                n += 1
    return n


def gom_dong(o):
    """Như _gom_dong_thang nhưng tự nhận ra ảnh chụp xoay 90/180/270 độ (chữ đứng hoặc ngược):
    1) chọn trục (ngang hay đứng) cho ít ô chữ đè nhau nhất;
    2) chọn chiều: chữ cuối bill ('tổng cộng', 'cảm ơn', 'quét mã'...) phải nằm sau chữ đầu bill ('hóa đơn', 'số HĐ', 'ngày'...)."""
    o = [x for x in o if str(x[0]).strip()]
    if len(o) < 3:
        return _gom_dong_thang(o)
    k = 0 if _chong_lan(o, False) <= _chong_lan(o, True) else 1
    ung_vien = []
    for kk in (k, k + 2):
        chu = _gom_dong_thang(_quay(o, kk)).split("\n")
        n = max(len(chu) - 1, 1)
        dau = [i / n for i, d in enumerate(chu) if DAU_BILL.search(strip_acc(d))]
        cuoi = [i / n for i, d in enumerate(chu) if CUOI_BILL.search(strip_acc(d))]
        diem = (sum(cuoi) / len(cuoi) if cuoi else 0.5) - (sum(dau) / len(dau) if dau else 0.5)   # đúng chiều: cuối > đầu
        ung_vien.append((diem, -kk, "\n".join(chu)))
    return max(ung_vien)[2]


def _gom_dong_thang(o):
    """o: danh sách (chữ, x_tâm, y_tâm, rộng, cao) tính bằng pixel. Các ô cùng độ cao -> một dòng, trái sang phải.
    Nhờ vậy 'Cà phê sữa' và '50.000' nằm chung một dòng như trên bill.
    Ảnh chụp nghiêng: thử các góc xoay -15..15 độ, chọn góc cho ÍT dòng nhất (các ô thẳng hàng nhất).
    Hai ô cách xa nhau (khác cột) nối bằng 2 dấu cách, gần nhau nối bằng 1 dấu cách."""
    o = [x for x in o if str(x[0]).strip()]
    if not o:
        return ""
    cao = sorted(x[4] for x in o)[len(o) // 2] or 1

    def xep(goc):
        c, s = math.cos(math.radians(goc)), math.sin(math.radians(goc))
        xoay = [(t[0], t[1] * c + t[2] * s, -t[1] * s + t[2] * c, t[3], t[4]) for t in o]
        dong = []
        for x in sorted(xoay, key=lambda x: x[2]):
            if dong and abs(x[2] - dong[-1]["y"]) < 0.6 * cao:
                d = dong[-1]
                d["o"].append(x)
                d["y"] = sum(t[2] for t in d["o"]) / len(d["o"])
            else:
                dong.append({"y": x[2], "o": [x]})
        return dong

    dong = min((xep(g / 2) for g in sorted(range(-30, 31), key=abs)), key=len)   # hòa thì ưu tiên góc nhỏ
    kq = []
    for d in dong:
        s, truoc = "", None
        for t in sorted(d["o"], key=lambda t: t[1]):
            if truoc is not None:
                ho = (t[1] - t[3] / 2) - (truoc[1] + truoc[3] / 2)
                s += "  " if ho > 1.2 * max(t[4], truoc[4]) else " "
            s += str(t[0]).strip()
            truoc = t
        kq.append(s)
    return "\n".join(kq)


def _tu_da_giac(chu, poly):
    p = [(float(a[0]), float(a[1])) for a in poly]
    cx, cy = sum(a[0] for a in p) / len(p), sum(a[1] for a in p) / len(p)
    if len(p) == 4:                           # tứ giác: lấy cạnh thật (không bị phình khi chữ nghiêng)
        return (chu, cx, cy, math.dist(p[0], p[1]), math.dist(p[0], p[3]))
    xs, ys = [a[0] for a in p], [a[1] for a in p]
    return (chu, cx, cy, max(xs) - min(xs), max(ys) - min(ys))


# ---------------------------------------------------------------- 1. Google Lens
def lens_factory():
    if not os.path.exists(os.path.join(os.path.dirname(BASE), "node_modules", "chrome-lens-ocr")):
        raise LoiOCR("Chưa cài chrome-lens-ocr. Vào thư mục NMCNTT chạy: npm install")

    def doc(duong_dan):
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            r = subprocess.run(["node", LENS_JS, os.path.abspath(duong_dan)], capture_output=True,
                               timeout=90, creationflags=flags, cwd=BASE)
        except FileNotFoundError:
            raise LoiOCR("Không tìm thấy Node.js (lệnh node). Hãy cài Node.js.")
        except subprocess.TimeoutExpired:
            raise LoiOCR("Google Lens không trả lời sau 90 giây. Kiểm tra kết nối mạng.")
        if r.returncode != 0:
            err = r.stderr.decode("utf-8", "replace").strip()
            if any(s in err for s in ("ENOTFOUND", "ECONNREFUSED", "ETIMEDOUT", "EAI_AGAIN", "fetch failed", "UND_ERR")):
                raise LoiOCR("Không kết nối được Google Lens. Kiểm tra internet rồi thử lại.\n(" + err[:200] + ")")
            raise LoiOCR("Google Lens báo lỗi: " + err[:300])
        data = json.loads(r.stdout.decode("utf-8"))
        from PIL import Image
        with Image.open(duong_dan) as im:         # Lens cho toạ độ theo tỉ lệ 0..1 -> đổi ra pixel
            W, H = im.size
        o = []
        for s in data.get("segments", []):
            dong = [d for d in s["text"].split("\n") if d.strip()]
            for i, d in enumerate(dong):          # đoạn nhiều dòng: chia đều chiều cao
                h = s["h"] / len(dong)
                o.append((d, s["cx"] * W, (s["cy"] - s["h"] / 2 + h * (i + 0.5)) * H, s["w"] * W, h * H))
        return gom_dong(o)
    return doc


# ---------------------------------------------------------------- 2. PaddleOCR 3.x
def paddle_factory():
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    from paddleocr import PaddleOCR
    ocr = PaddleOCR(lang="vi", use_doc_orientation_classify=False, use_doc_unwarping=False,
                    use_textline_orientation=False,
                    enable_mkldnn=False)      # paddlepaddle 3.3 + oneDNN báo lỗi ConvertPirAttribute trên CPU

    def doc(duong_dan):
        o = []
        for r in ocr.predict(mo_anh(duong_dan)):
            o += [_tu_da_giac(t, p) for t, p in zip(r["rec_texts"], r["rec_polys"])]
        return gom_dong(o)
    return doc


# ---------------------------------------------------------------- 3. EasyOCR
_easy = None
def _easy_reader():
    global _easy
    if _easy is None:
        import easyocr
        _easy = easyocr.Reader(["vi", "en"], verbose=False)
    return _easy


def easyocr_factory():
    reader = _easy_reader()

    def doc(duong_dan):
        kq = reader.readtext(mo_anh(duong_dan), detail=1, paragraph=False, adjust_contrast=0.5)
        return gom_dong([_tu_da_giac(t, box) for box, t, _ in kq])
    return doc


# ---------------------------------------------------------------- 4. Tesseract (vie + eng)
def _tien_xu_ly(img):
    """Xám -> đưa cạnh dài về ~2200px -> giảm nhiễu giữ cạnh -> nhị phân thích ứng."""
    import cv2
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    f = 2200 / max(gray.shape)
    if abs(f - 1) > 0.15:
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 12)


def tesseract_factory():
    import pytesseract
    from PIL import Image
    for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
              os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe")):
        if os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p; break
    if not os.path.exists(os.path.join(TESSDATA, "vie.traineddata")):
        raise LoiOCR("Thiếu hoa-don/tessdata/vie.traineddata (tải từ tessdata_best).")
    os.environ["TESSDATA_PREFIX"] = TESSDATA      # dùng tessdata riêng của đồ án, không đụng bản cài hệ thống

    def doc(duong_dan):
        anh = Image.fromarray(_tien_xu_ly(mo_anh(duong_dan)))
        chu = pytesseract.image_to_string(anh, lang="vie+eng", config="--psm 6")
        return "\n".join(d.strip() for d in chu.split("\n") if d.strip())
    return doc


# ---------------------------------------------------------------- 5. VietOCR (dò vùng chữ bằng EasyOCR)
def vietocr_factory():
    from PIL import Image
    from vietocr.tool.predictor import Predictor
    from vietocr.tool.config import Cfg
    cfg = Cfg.load_config_from_name("vgg_transformer")
    cfg["device"] = "cpu"
    cfg["cnn"]["pretrained"] = False
    nhan_dang = Predictor(cfg)
    reader = _easy_reader()

    def doc(duong_dan):
        import cv2
        img = mo_anh(duong_dan)
        H, W = img.shape[:2]
        ngang, tu_do = reader.detect(img)
        hop = [(x0, y0, x1, y1) for x0, x1, y0, y1 in ngang[0]]
        for poly in tu_do[0]:
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]
            hop.append((min(xs), min(ys), max(xs), max(ys)))
        o = []
        for x0, y0, x1, y1 in hop:
            x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(W, int(x1)), min(H, int(y1))
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            cat = Image.fromarray(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2RGB))
            o.append((nhan_dang.predict(cat), (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
        return gom_dong(o)
    return doc


TOOLS = {
    "google lens": lens_factory,
    "paddleocr":   paddle_factory,
    "easyocr":     easyocr_factory,
    "tesseract":   tesseract_factory,
    "vietocr":     vietocr_factory,
}


def tao(ten):
    """Trả về hàm doc(duong_dan) -> str của tool có tên chứa `ten`."""
    for n, f in TOOLS.items():
        if ten.lower() in n:
            return f()
    raise KeyError(f"Không có tool OCR '{ten}'. Có: {', '.join(TOOLS)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit()
    for ten in ([sys.argv[2]] if len(sys.argv) > 2 else list(TOOLS)):
        try:
            print(f"===== {ten}\n{tao(ten)(sys.argv[1])}\n")
        except Exception as e:
            print(f"===== {ten}: LỖI {type(e).__name__}: {e}\n")
