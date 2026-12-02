"""
Chấm 5 tool KWE trên chữ OCR đã lưu (ocr-out-*.json), thang 10.

Đáp án = tên cửa hàng + địa chỉ + từng món hàng trong ground-truth.json.
Điểm = 10 x F1 (R: mỗi đáp án được từ khóa nào đó phủ tới đâu; P: tỉ lệ từ khóa không phải rác),
so khớp KHÔNG phân biệt dấu. "đối chứng" = chấm bằng từ khóa của bill khác.
(Ngày, giờ, số hóa đơn, tổng tiền KHÔNG do KWE làm mà do quy tắc trong trichxuat.py.)

    python danh-gia-kwe.py               mọi nguồn OCR
    python danh-gia-kwe.py lens          chỉ nguồn có tên chứa "lens"
    thêm --mau                           dùng bộ ảnh mẫu trong mau/
Cần chạy danh-gia-ocr.py trước. Kết quả lưu ra diem-kwe.json.
"""
import sys, os, json, glob, time
from chung import thu_muc_du_lieu, load_gt, score_kw, mean
import kwe


def main():
    thu_muc = thu_muc_du_lieu()
    gt = load_gt(thu_muc)
    gold = {f: [v["truth"][k] for k in ("ten_cua_hang", "dia_chi") if k in v["truth"]] + v["truth"].get("mon_hang", [])
            for f, v in gt.items()}
    gold = {f: g for f, g in gold.items() if g}
    srcs = sorted(glob.glob(os.path.join(thu_muc, "ocr-out-*.json")))
    sel = [a.lower() for a in sys.argv[1:] if not a.startswith("--")]
    if sel:
        srcs = [p for p in srcs if any(a in os.path.basename(p).lower() for a in sel)]
    if not gold or not srcs:
        print("Cần có ground-truth.json (đã điền) và các file ocr-out-*.json (chạy danh-gia-ocr.py trước)."); return
    print("Chấm KWE: số từ khóa tỉ lệ theo độ dài bill (6-20); điểm = 10 x F1 so với tên cửa hàng, địa chỉ, món hàng.")
    out = {}
    for src in srcs:
        texts = json.load(open(src, encoding="utf-8"))
        files = [f for f in gold if f in texts]
        if not files:
            continue
        name = os.path.basename(src)[len("ocr-out-"):-len(".json")]
        print(f"\n######## Chữ OCR từ: {name}  ({len(files)} ảnh)")
        for tname, fn in kwe.TOOLS.items():
            try:
                fn(texts[files[0]], kwe.chon_k(texts[files[0]]))   # nạp mô hình trước khi bấm giờ
                t0 = time.time()
                allkw = [fn(texts[f], kwe.chon_k(texts[f])) for f in files]
                sec = (time.time() - t0) / len(files)
            except Exception as e:
                print(f"== {tname}: BỎ QUA ({type(e).__name__}: {str(e)[:150]})"); continue
            sc = [score_kw(allkw[i], gold[f]) for i, f in enumerate(files)]
            ctrl = []
            for i, f in enumerate(files):
                khac = [j for j, g in enumerate(files) if gt[g]["obj"] != gt[f]["obj"]]
                if khac:
                    ctrl.append(score_kw(allkw[khac[i % len(khac)]], gold[f]))
            c = f" | đối chứng {mean(ctrl):.2f}" if ctrl else ""
            print(f"== {tname:9s} TRUNG BÌNH {mean(sc):.2f}{c} | {sec:.3f} giây/ảnh")
            print(f"   ví dụ ({files[0]}): " + "; ".join(allkw[0]))
            out.setdefault(name, {})[tname] = {"trung_binh": round(mean(sc), 2),
                                               "doi_chung": round(mean(ctrl), 2) if ctrl else None,
                                               "giay_moi_anh": round(sec, 3), "tu_khoa": dict(zip(files, allkw))}
    json.dump(out, open(os.path.join(thu_muc, "diem-kwe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if out:
        print("\n===== XẾP HẠNG KWE (trung bình trên mọi nguồn OCR) =====")
        tb = {t: mean([d[t]["trung_binh"] for d in out.values() if t in d]) for t in kwe.TOOLS}
        for t, m in sorted(tb.items(), key=lambda x: -x[1]):
            print(f"  {t:9s} {m:5.2f}/10")


if __name__ == "__main__":
    main()
