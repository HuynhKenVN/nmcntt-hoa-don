"""
Chấm CẢ PIPELINE (trichxuat.tu_chu) trên chữ OCR đã lưu: từng trường của hóa đơn so với ground-truth.json, thang 10.
Khác danh-gia-ocr.py (chữ có xuất hiện trong OCR không) và danh-gia-kwe.py (từ khóa): đây là điểm của THÔNG TIN CUỐI CÙNG
mà app hiện ra, nên khắt khe hơn: sai một chữ số của tổng tiền = 0 điểm.

    python danh-gia-pipeline.py                 so 5 nguồn OCR (dùng KWE mặc định) và 5 KWE (trên chữ Google Lens)
    python danh-gia-pipeline.py --chi-tiet      in thêm từng ảnh: dự đoán và đáp án các trường sai
    thêm --mau                                  dùng bộ ảnh mẫu trong mau/
Cần chạy danh-gia-ocr.py trước để có ocr-out-*.json. Kết quả lưu ra diem-pipeline.json.
"""
import sys, os, re, json, glob, collections
from rapidfuzz import fuzz
from chung import FIELDS, thu_muc_du_lieu, load_gt, token_f1, score_kw, chi_so, fuse_text, mean
import trichxuat, kwe

CHU = ("ten_cua_hang", "dia_chi")


def _ngay(s):
    """Chuỗi ngày bất kỳ (13/11/2026, 2023-07-11, 11-11-26, 17 Jun 23) -> (ngày, tháng, năm 4 chữ số) hoặc None."""
    s = str(s)
    thang = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
    m = re.search(r"(\d{4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})", s)            # năm đứng đầu
    if m:
        return int(m[3]), int(m[2]), int(m[1])
    m = re.search(r"(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{4}|\d{2})(?!\d)", s)
    if m:
        return int(m[1]), int(m[2]), int(m[3]) if len(m[3]) == 4 else 2000 + int(m[3])
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})\w*\s+(\d{2,4})", s)
    if m and m[2].lower() in thang:
        return int(m[1]), thang[m[2].lower()], int(m[3]) if len(m[3]) == 4 else 2000 + int(m[3])
    return None


def _gio(s):
    m = re.search(r"(\d{1,2})\s*[:hH.]\s*(\d{2})", str(s))
    return (int(m[1]), int(m[2])) if m else None


def _tien(s):
    s = re.sub(r"[.,]00(?!\d)", "", str(s))          # 293.400,00 / 395,000.00 -> bỏ phần thập phân
    return chi_so(s)


def cham_truong(k, pred, gold):
    """Điểm 0..10 của một trường. pred là giá trị app đưa ra (chuỗi, hoặc danh sách món)."""
    if k == "mon_hang":
        return score_kw([m["ten"] for m in pred], gold)
    if not pred:
        return 0.0
    if k in CHU:
        return 10 * token_f1(pred, gold)
    if k == "ngay":
        return 10.0 if _ngay(pred) is not None and _ngay(pred) == _ngay(gold) else 0.0
    if k == "gio":
        return 10.0 if _gio(pred) is not None and _gio(pred) == _gio(gold) else 0.0
    if k == "tong_tien":
        return 10.0 if _tien(pred) and _tien(pred) == _tien(gold) else 0.0
    norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())         # so_hoa_don: số/chữ gần đúng vẫn được điểm một phần
    return fuzz.ratio(norm(pred), norm(gold)) / 10


def cham(gt, texts, kwe_ten, chi_tiet=False):
    tong, theo_truong, theo_dk = [], collections.defaultdict(list), collections.defaultdict(list)
    for f, v in gt.items():
        kq = trichxuat.tu_chu(fuse_text([texts[f]], 1), kwe_ten)
        s = {}
        for k, gold in v["truth"].items():
            s[k] = cham_truong(k, kq.get(k, [] if k == "mon_hang" else ""), gold)
            theo_truong[k].append(s[k])
            if chi_tiet and s[k] < 5:
                du_doan = [m["ten"] for m in kq["mon_hang"]] if k == "mon_hang" else kq.get(k)
                print(f"   {f:7s} {FIELDS[k]:12s} {s[k]:4.1f}  dự đoán: {du_doan}  | đáp án: {gold}")
        tong.append(mean(list(s.values())))
        theo_dk[v["cond"]].append(tong[-1])
    return {"trung_binh": round(mean(tong), 2),
            "theo_truong": {k: round(mean(l), 2) for k, l in theo_truong.items()},
            "theo_dieu_kien": {c: [round(mean(l), 2), len(l)] for c, l in theo_dk.items()}}


def main():
    thu_muc = thu_muc_du_lieu()
    gt = load_gt(thu_muc)
    srcs = {os.path.basename(p)[len("ocr-out-"):-len(".json")]: json.load(open(p, encoding="utf-8"))
            for p in sorted(glob.glob(os.path.join(thu_muc, "ocr-out-*.json")))}
    if not gt or not srcs:
        print("Cần ground-truth.json (đã điền) và ocr-out-*.json (chạy danh-gia-ocr.py trước)."); return
    chi_tiet = "--chi-tiet" in sys.argv
    out = {"theo_ocr": {}, "theo_kwe": {}}
    print(f"Chấm pipeline trên {len(gt)} ảnh. Điểm từng trường: tổng tiền/ngày/giờ đúng hẳn mới có điểm; chữ và món chấm F1.\n")
    print(f"===== 5 nguồn OCR (KWE = {trichxuat.KWE_MAC_DINH}) =====")
    for name, texts in srcs.items():
        if not all(f in texts for f in gt):
            continue
        d = cham(gt, texts, None, chi_tiet and name == "google-lens")
        out["theo_ocr"][name] = d
        print(f"  {name:12s} {d['trung_binh']:5.2f}   " + "; ".join(f"{FIELDS[k]} {m:.1f}" for k, m in d["theo_truong"].items()))
    if "google-lens" in srcs:
        print("\n===== 5 KWE (trên chữ Google Lens) =====")
        for ten in kwe.TOOLS:
            d = cham(gt, srcs["google-lens"], ten)
            out["theo_kwe"][ten] = d
            print(f"  {ten:9s} {d['trung_binh']:5.2f}   " + "; ".join(f"{FIELDS[k]} {m:.1f}" for k, m in d["theo_truong"].items()))
        print("\nTheo điều kiện chụp (Google Lens + KWE mặc định): " + "; ".join(
            f"{c} {m:.2f} ({n} ảnh)" for c, (m, n) in out["theo_ocr"].get("google-lens", {}).get("theo_dieu_kien", {}).items()))
    json.dump(out, open(os.path.join(thu_muc, "diem-pipeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
