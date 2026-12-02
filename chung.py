"""
Phần dùng chung cho đồ án đọc hóa đơn: đường dẫn, mở ảnh, chấm điểm, gộp nhiều ảnh.
(Chuyển từ ocr_test.py / kwe_test.py / fuse_test.py của domain nhãn chai sang domain hóa đơn.)
"""
import sys, os, re, json, shutil, unicodedata, collections
from rapidfuzz import fuzz

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")          # in tiếng Việt không lỗi trên Windows

BASE = os.path.dirname(os.path.abspath(__file__))
DUOI_ANH = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
# Các trường của một hóa đơn. mon_hang là danh sách, các trường còn lại là chuỗi.
FIELDS = {
    "ten_cua_hang": "Tên cửa hàng",
    "dia_chi":      "Địa chỉ",
    "ngay":         "Ngày",
    "gio":          "Giờ",
    "so_hoa_don":   "Số hóa đơn",
    "tong_tien":    "Tổng tiền",
    "mon_hang":     "Món hàng",
}


def thu_muc_du_lieu(argv=None):
    """Thư mục chứa img/ và ground-truth.json. Thêm --mau để dùng bộ ảnh mẫu tự tạo trong mau/."""
    argv = sys.argv if argv is None else argv
    return os.path.join(BASE, "mau") if "--mau" in argv else BASE


def mean(l):
    return sum(l) / len(l) if l else 0.0


def mo_anh(duong_dan):
    """Đọc ảnh thành mảng BGR (đọc được cả đường dẫn có dấu tiếng Việt trên Windows)."""
    import cv2, numpy as np
    img = cv2.imdecode(np.fromfile(duong_dan, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Không mở được ảnh: {duong_dan}")
    return img


# ---------------------------------------------------------------- chuẩn hóa chữ
def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s)).lower()).strip()


def strip_acc(s):
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


SO_TIEN_RE = r"\d{1,3}(?:[.,]\d{3})+|\d+"
NGAY_RE = r"\d{1,2}\s*[/\-.]\s*\d{1,2}\s*[/\-.]\s*\d{2,4}"


def chi_so(s):
    return re.sub(r"\D", "", str(s))


def norm_ngay(s):
    return re.sub(r"[\-.]", "/", re.sub(r"\s+", "", str(s)))


# ---------------------------------------------------------------- chấm OCR (thang 10)
def score_text(pred, target):
    """Chữ đúng có xuất hiện trong kết quả OCR không (đọc được nửa câu ~ 5 điểm)."""
    return fuzz.partial_ratio(norm(target), norm(pred)) / 10


def score_tien(pred, target):
    """Tổng tiền: so phần chữ số với mọi con số trong OCR, lấy số giống nhất."""
    t = chi_so(target)
    return max((fuzz.ratio(t, chi_so(m)) for m in re.findall(SO_TIEN_RE, pred)), default=0) / 10


def score_ngay(pred, target):
    """Ngày dạng dd/mm/yyyy: so sau khi chuẩn hóa dấu phân cách. Dạng khác (2023-07-11, 17 Jun 23): so như chữ."""
    t = norm_ngay(target)
    theo_mau = max((fuzz.ratio(t, norm_ngay(m)) for m in re.findall(NGAY_RE, pred)), default=0) / 10
    return max(theo_mau, score_text(pred, target))


def score_gio(pred, target):
    f = lambda s: re.sub(r"\s*[hH:]\s*", ":", str(s))
    return fuzz.partial_ratio(f(target), f(pred)) / 10


def score_fields(pred, truth):
    """truth: dict các trường đã điền. Trả về dict trường -> điểm 0..10."""
    out = {}
    for k, v in truth.items():
        if k == "mon_hang":
            out[k] = mean([score_text(pred, m) for m in v])
        elif k == "tong_tien":
            out[k] = score_tien(pred, v)
        elif k == "ngay":
            out[k] = score_ngay(pred, v)
        elif k == "gio":
            out[k] = score_gio(pred, v)
        else:
            out[k] = score_text(pred, v)
    return out


# ---------------------------------------------------------------- chấm KWE (thang 10)
def tok_eq(a, b):
    return a == b or (min(len(a), len(b)) >= 4 and fuzz.ratio(a, b) >= 80)


def token_f1(kw, gold):
    a, b = strip_acc(kw).split(), strip_acc(gold).split()
    used, ov = set(), 0
    for x in a:
        for j, y in enumerate(b):
            if j not in used and tok_eq(x, y):
                used.add(j); ov += 1; break
    if not ov:
        return 0.0
    p, r = ov / len(a), ov / len(b)
    return 2 * p * r / (p + r)


def score_kw(kws, golds):
    """R = mỗi đáp án được từ khóa nào đó phủ tốt tới đâu; P = tỉ lệ từ khóa hữu ích. Điểm = 10 x F1."""
    if not kws or not golds:
        return 0.0
    R = sum(max(token_f1(k, g) for k in kws) for g in golds) / len(golds)
    P = sum(max(token_f1(k, g) for g in golds) >= 0.5 for k in kws) / len(kws)
    return 0.0 if P + R == 0 else 10 * 2 * P * R / (P + R)


# ---------------------------------------------------------------- đáp án
def init_gt(thu_muc):
    """Tạo hoặc CẬP NHẬT ground-truth.json: thêm ảnh mới, giữ nguyên phần đã điền."""
    img_dir, gt_file = os.path.join(thu_muc, "img"), os.path.join(thu_muc, "ground-truth.json")
    os.makedirs(img_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(img_dir) if f.lower().endswith(DUOI_ANH))
    old = json.load(open(gt_file, encoding="utf-8")) if os.path.exists(gt_file) else {}

    def khung(f, v=None):
        v = v or {}
        stem = os.path.splitext(f)[0]
        goi_y = re.split(r"[_\-]", stem)[0] if re.search(r"[_\-]", stem) else ""
        muc = {"obj": v.get("obj", goi_y), "cond": v.get("cond", "")}
        for k in FIELDS:
            muc[k] = v.get(k, [] if k == "mon_hang" else "")
        muc.update({k: x for k, x in v.items() if k not in muc})
        return muc

    merged = {f: khung(f, old.get(f)) for f in files}
    added = sum(f not in old for f in files)
    for f, v in old.items():                  # không xóa mục cũ dù ảnh không còn
        merged.setdefault(f, v)
    if old:
        shutil.copy(gt_file, gt_file.replace(".json", ".bak.json"))
    json.dump(merged, open(gt_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Đã cập nhật {gt_file}: {len(files)} ảnh, thêm {added} ảnh mới."
          + (" (bản cũ lưu ở ground-truth.bak.json)" if old else ""))
    print('Điền chữ ĐÚNG mà mắt bạn đọc được trên từng ảnh. "obj": cùng một bill thì cùng tên (vd "bill01").')
    print('"cond": thang / nghieng / loa / toi / mo / xa. "mon_hang": ["Cà phê sữa", "Bánh mì"]. Không có thì để trống.')


def load_gt(thu_muc):
    """Trả về {tên ảnh: {"obj", "cond", "truth": {trường đã điền}}}; bỏ ảnh thiếu hoặc chưa điền."""
    img_dir, gt_file = os.path.join(thu_muc, "img"), os.path.join(thu_muc, "ground-truth.json")
    if not os.path.exists(gt_file):
        return {}
    raw = json.load(open(gt_file, encoding="utf-8"))
    gt, skipped = {}, []
    for f, v in raw.items():
        truth = {}
        for k in FIELDS:
            x = v.get(k, "")
            if k == "mon_hang":
                x = [str(m).strip() for m in (x if isinstance(x, list) else [x]) if str(m).strip()]
            else:
                x = str(x).strip()
            if x:
                truth[k] = x
        if not os.path.exists(os.path.join(img_dir, f)) or not truth:
            skipped.append(f); continue
        gt[f] = {"obj": str(v.get("obj", "")).strip() or f,
                 "cond": str(v.get("cond", "")).strip() or "(không ghi)", "truth": truth}
    if skipped:
        print("Bỏ qua (thiếu ảnh hoặc chưa điền trường nào):", ", ".join(skipped))
    return gt


def ten_file_an_toan(ten):
    return re.sub(r"[^\w]+", "-", strip_acc(ten)).strip("-")


# ---------------------------------------------------------------- gộp nhiều ảnh của cùng một bill
SIM = 80                 # ngưỡng giống nhau (0-100) để coi hai dòng là một


def tach_dong(text):
    return [" ".join(s.split()) for s in str(text).split("\n") if len(s.strip()) >= 2]


def fuse_text(frame_texts, min_support=2):
    """Gom các dòng gần giống nhau giữa các ảnh thành một, chọn dạng xuất hiện nhiều nhất.
    Khác bản nhãn chai: chỉ tách theo xuống dòng (giữ nguyên ngày 12/11/2026, tiền 125.000)
    và GIỮ THỨ TỰ dòng trên bill (tên cửa hàng ở đầu, tổng tiền ở cuối)."""
    frame_texts = [t for t in frame_texts if t and t.strip()]
    if len(frame_texts) <= 1:
        return "\n".join(tach_dong(frame_texts[0])) if frame_texts else ""
    clusters = []
    for fi, text in enumerate(frame_texts):
        pos = -1                              # vị trí cụm vừa khớp, dòng mới sẽ chèn ngay sau đó
        for ln in tach_dong(text):
            key = strip_acc(ln)
            bi, bs = -1, 0
            for i, c in enumerate(clusters):
                s = fuzz.ratio(key, c["key"])
                if s > bs:
                    bi, bs = i, s
            if bi >= 0 and bs >= SIM:
                clusters[bi]["forms"][ln] += 1; clusters[bi]["frames"].add(fi); pos = bi
            else:
                pos += 1
                clusters.insert(pos, {"key": key, "forms": collections.Counter({ln: 1}), "frames": {fi}})
    if len(frame_texts) < 3:
        min_support = 1
    kept = [c for c in clusters if len(c["frames"]) >= min_support] or clusters
    return "\n".join(max(c["forms"], key=lambda f: (c["forms"][f], len(f))) for c in kept)
