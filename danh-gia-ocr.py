"""
Chấm 5 tool OCR trên ảnh hóa đơn, thang 10 theo kiểu "mắt người": đọc được nửa câu ~ 5 điểm.

    python danh-gia-ocr.py --init        tạo/cập nhật ground-truth.json cho mọi ảnh trong img/
    python danh-gia-ocr.py               chạy cả 5 tool và chấm
    python danh-gia-ocr.py lens easy     chỉ chạy tool có tên chứa "lens" hoặc "easy"
    python danh-gia-ocr.py --list        xem danh sách tool
    thêm --mau                           dùng bộ ảnh mẫu tự tạo trong mau/ (chỉ để thử, không để nộp)

Chữ OCR của mỗi tool được lưu ra ocr-out-<tool>.json (danh-gia-kwe.py dùng tiếp),
bảng điểm lưu ra diem-ocr.json.
"""
import sys, os, json, time, collections
from chung import FIELDS, thu_muc_du_lieu, init_gt, load_gt, score_fields, mean, ten_file_an_toan
import ocr


def cham(gt, texts):
    """Trả về dict điểm: trung bình, đối chứng, theo điều kiện, theo trường."""
    files = list(gt)
    per_img, per_field, per_cond, ctrl = [], collections.defaultdict(list), collections.defaultdict(list), []
    for i, f in enumerate(files):
        s = score_fields(texts[f], gt[f]["truth"])
        per_img.append(mean(list(s.values())))
        per_cond[gt[f]["cond"]].append(per_img[-1])
        for k, v in s.items():
            per_field[k].append(v)
        # đối chứng: chấm cùng đáp án nhưng với chữ OCR của một ảnh thuộc BILL KHÁC (mức "đọc sai hoàn toàn")
        khac = [g for g in files if gt[g]["obj"] != gt[f]["obj"]]
        if khac:
            ctrl.append(mean(list(score_fields(texts[khac[i % len(khac)]], gt[f]["truth"]).values())))
    return {"trung_binh": round(mean(per_img), 2), "doi_chung": round(mean(ctrl), 2) if ctrl else None,
            "theo_dieu_kien": {c: [round(mean(l), 2), len(l)] for c, l in per_cond.items()},
            "theo_truong": {k: [round(mean(l), 2), len(l)] for k, l in per_field.items()}}


def in_diem(name, d):
    dc = f" | đối chứng (đọc nhầm bill khác) {d['doi_chung']:.2f}" if d["doi_chung"] is not None else ""
    print(f"\n== {name}: TRUNG BÌNH {d['trung_binh']:.2f}{dc} | {d['giay_moi_anh']:.2f} giây/ảnh")
    print("   theo điều kiện:  " + "; ".join(f"{c} {m:.2f} ({n} ảnh)" for c, (m, n) in d["theo_dieu_kien"].items()))
    print("   theo trường:     " + "; ".join(f"{FIELDS[k]} {m:.2f}" for k, (m, n) in d["theo_truong"].items()))


def main():
    thu_muc = thu_muc_du_lieu()
    gt = load_gt(thu_muc)
    if not gt:
        print("Chưa có ảnh nào để chấm. Bỏ ảnh vào img/, chạy: python danh-gia-ocr.py --init rồi điền ground-truth.json.")
        return
    print(f"Chấm {len(gt)} ảnh trong {thu_muc}. Điểm gần mức đối chứng nghĩa là tool gần như đọc sai.")
    args = [a.lower() for a in sys.argv[1:] if not a.startswith("--")]
    chosen = [n for n in ocr.TOOLS if not args or any(a in n for a in args)]
    if not chosen:
        print("Không có tool nào khớp tên:", args, "| Dùng --list để xem danh sách."); return
    diem_file = os.path.join(thu_muc, "diem-ocr.json")
    bang = json.load(open(diem_file, encoding="utf-8")) if os.path.exists(diem_file) else {}
    for name in chosen:
        try:
            doc = ocr.tao(name)
            doc(os.path.join(thu_muc, "img", next(iter(gt))))          # chạy nháp 1 ảnh để không tính thời gian nạp mô hình
            t0 = time.time()
            texts = {f: doc(os.path.join(thu_muc, "img", f)) for f in gt}
            sec = (time.time() - t0) / len(gt)
        except Exception as e:
            print(f"\n== {name}: BỎ QUA ({type(e).__name__}: {str(e)[:200]})"); continue
        d = cham(gt, texts)
        d["giay_moi_anh"] = round(sec, 2)
        in_diem(name, d)
        if os.path.exists(diem_file):          # đọc lại để không ghi đè điểm của lượt chạy khác
            bang = json.load(open(diem_file, encoding="utf-8"))
        bang[name] = d
        json.dump(texts, open(os.path.join(thu_muc, f"ocr-out-{ten_file_an_toan(name)}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        json.dump(bang, open(diem_file, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if bang:
        print("\n===== XẾP HẠNG OCR =====")
        for n, d in sorted(bang.items(), key=lambda x: -x[1]["trung_binh"]):
            print(f"  {n:12s} {d['trung_binh']:5.2f}/10   {d['giay_moi_anh']:6.2f} giây/ảnh")


if __name__ == "__main__":
    if "--init" in sys.argv:
        init_gt(thu_muc_du_lieu())
    elif "--list" in sys.argv:
        print("Các tool OCR:", ", ".join(ocr.TOOLS))
    else:
        main()
