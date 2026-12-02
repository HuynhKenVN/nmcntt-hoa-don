"""
Năm tool KWE (trích từ khóa) cùng một giao diện:  trich(van_ban, k) -> list[str]

    from kwe import TOOLS
    tu_khoa = TOOLS["YAKE"](chu_ocr, 8)

Tool: KeyBERT, YAKE, RAKE, TF-IDF, TextRank.
Mọi tool nhận CÙNG một văn bản đã tiền xử lý (prep) và cùng kiểu cụm ứng viên 1-4 từ trong một dòng,
để so sánh công bằng: khác nhau chỉ ở cách CHẤM ĐIỂM cụm từ.
Thử nhanh:  python kwe.py <file chữ .txt>
"""
import re, sys, math, unicodedata, collections

K = 8                                    # số từ khóa mặc định
N_MAX = 4                                # cụm dài nhất (tên món tiếng Việt thường 2-4 tiếng: "cà phê sữa đá")
STOP = set("""và với của có là trong cho để một các những tại theo từ đến này khi được
with and of the in a an on for to by or no from per at is
ml cl kg mg gr oz vnd vnđ đ sl đg tt stt x tiền hd""".split())
# Chữ "rác" trên bill: nhãn trường, lời chào, thông tin thanh toán... (không phải nội dung cần trích)
BOILER = (r"cảm ơn quý khách|xin cảm ơn|cảm ơn|hẹn gặp lại|quý khách|thank you|see you again|"
          r"hóa đơn bán hàng|hóa đơn thanh toán|hóa đơn bán lẻ|hóa đơn|hoá đơn|phiếu thanh toán|phiếu tính tiền|phiếu tạm tính|"
          r"tiền khách đưa|khách đưa|tiền thừa|tiền thối|trả lại|tiền mặt|chuyển khoản|thanh toán|"
          r"tổng tiền hàng|tổng cộng|tổng tiền|thành tiền|tạm tính|giảm giá|chiết khấu|thuế|\bvat\b|"
          r"tên hàng|mặt hàng|tên món|số lượng|đơn giá|đ\.\s*giá|t\.\s*tiền|\bsl\b|\bstt\b|"
          r"thu ngân|nhân viên|khách hàng|\bbàn\b|ngày|giờ vào|giờ ra|giờ|in lúc|"
          r"số hđ|số hóa đơn|\bsố\b|\bhđ\b|\bmst\b|mã số thuế|điện thoại|\bđt\b|\bsđt\b|hotline|\btel\b|"
          r"địa chỉ|đ/c|\bđc\b|wifi|password|\bpass\b|mật khẩu|website|www\S*|\S+\.(?:com|vn)\b|"
          r"powered by|receipt|invoice|subtotal|total|cash|change")


# Dòng "rác" bỏ NGUYÊN dòng (so khớp trên chữ không dấu, chữ thường, nên bill in không dấu hay OCR sai dấu vẫn trúng):
# lời chào, khuyến mãi, chính sách đổi trả, tiêu đề cột, dòng tiền/thanh toán, nhãn mã số, QR/hotline, tiếng Anh của bill siêu thị.
# Danh sách lập theo 23 bill thật của nhóm (xem bao-cao.md) nên có thể thiên về các cửa hàng đó.
DONG_RAC = re.compile("".join([
    r"quet ma|dang ky|thanh vien|uu dai|gop y|chat luong|lien he|hot ?line|powered by|xuat hoa don|gtgt|giu hoa don|",
    r"chinh sach|doi hang|doi tra|quy dinh|trong ngay|gia ban|bao gom|cam on|hen gap lai|moi quy khach|",
    r"thanh tien|thanh tren|tong cong|tong tien|tong so|tong giam|tong sl|tong san pham|tien giam|tien nhan|tien khach|tien thua|",
    r"tien mat|tien tra|thanh toan|tai khoan|khach hang|nguoi tieu dung|mang ve|tai cho|tai quay|tai cua hang|",
    r"thu ngan|nhan vien|so luong|so san pham|tat ca|ten hang|ten mon|don gia|ma so thue|\bmst\b|",
    r"dien thoai|\bsdt\b|\bdt\b|\btel\b|wifi|\bvat\b|period offer|nett|khuyen mai|chiet khau|giam gia|",
    r"item\(s\)|amt due|\btotal\b|\bcash\b|change|trans no|closed|dine in|thank you|please come|e-?mail|www|\.com|\.vn|",
    r"invoice|receipt|no exchange|no refund|refund|exchange|san pham duoc doi|khong ap dung|product can be|within the|",
    r"\btrang \d|^\W*ngay\b|gio vao|gio ra|^\W*ban\b|so hd|so hoa don|ma hd|so phieu|so chung tu|so bill|rcpt|\btn\b|thoi gian|",
    r"^\W*stt\b|^\W*phieu\b|^\W*hoa don\b|since 19|i love you|store code|pos ?\d|lan in|ma don|ma tra cuu|ma phieu",
]))


def _khong_dau(s):
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------ tiền xử lý chung cho mọi tool
def prep(text):
    """Chữ OCR -> danh sách dòng, mỗi dòng là danh sách từ (chữ thường, bỏ rác và từ chứa số)."""
    segs = []
    dong = [d for d in str(text).split("\n") if not DONG_RAC.search(_khong_dau(d))]
    for raw in re.split(r"[\n|•;:()]|\s{2,}| - ", "\n".join(dong)):
        s = re.sub(BOILER, " ", unicodedata.normalize("NFC", raw.lower()))
        toks = [t for t in re.findall(r"[^\W\d_]+", s) if len(t) >= 2 or t in ("q", "p")]
        toks = [t for t in toks if len(t) >= 2]
        if toks:
            segs.append(toks)
    return segs


def chon_k(van_ban):
    """Số từ khóa nên lấy: tỉ lệ theo số dòng nội dung của bill (bill siêu thị 14 món cần nhiều hơn quán cà phê 2 món)."""
    return max(6, min(20, len(prep(van_ban)) * 3 // 4))


def _ngrams(segs):
    """Cụm ứng viên: 1..N_MAX từ, cùng một dòng, không bắt đầu/kết thúc bằng stopword. Trả về Counter."""
    out = collections.Counter()
    for toks in segs:
        for n in range(1, N_MAX + 1):
            for i in range(len(toks) - n + 1):
                g = toks[i:i + n]
                if g[0] not in STOP and g[-1] not in STOP:
                    out[" ".join(g)] += 1
    return out


def _chon(xep_hang, k):
    """Lấy k cụm điểm cao nhất, bỏ cụm trùng với cụm đã chọn: nằm trọn trong nhau,
    hoặc là hai mảnh lệch nhau của cùng một cụm dài ('cà phê mộc' / 'phê mộc lan')."""
    def lech(a, b):
        a, b = a.split(), b.split()
        return any(a[-n:] == b[:n] or b[-n:] == a[:n] for n in range(2, min(len(a), len(b)) + 1))
    chon = []
    for c in xep_hang:
        if not any(f" {c} " in f" {d} " or f" {d} " in f" {c} " or lech(c, d) for d in chon):
            chon.append(c)
        if len(chon) == k:
            break
    return chon


# ------------------------------------------------------------ 1. KeyBERT (nhúng câu đa ngôn ngữ)
_kb = None
def keybert(van_ban, k=K):
    global _kb
    segs = prep(van_ban)
    if not segs:
        return []
    from keybert import KeyBERT
    from sklearn.feature_extraction.text import CountVectorizer
    if _kb is None:
        _kb = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    doc = "\n".join(" ".join(t) for t in segs)
    phan_tich = lambda d: list(_ngrams([l.split() for l in d.split("\n")]).elements())
    kws = _kb.extract_keywords(doc, vectorizer=CountVectorizer(analyzer=phan_tich), top_n=k * 3,
                               use_mmr=True, diversity=0.5)
    return _chon([w for w, _ in kws], k)


# ------------------------------------------------------------ 2. YAKE (thống kê trong một văn bản)
def yake(van_ban, k=K):
    segs = prep(van_ban)
    if not segs:
        return []
    import yake as _yake
    ex = _yake.KeywordExtractor(lan="vi", n=N_MAX, top=k * 3, dedupLim=0.9, stopwords=STOP)
    kws = ex.extract_keywords(".\n".join(" ".join(t) for t in segs))       # điểm càng thấp càng tốt
    hop_le = _ngrams(segs)
    return _chon([w.lower() for w, _ in kws if w.lower() in hop_le], k)


# ------------------------------------------------------------ 3. RAKE (bậc/tần suất của từ)
def rake(van_ban, k=K):
    segs = prep(van_ban)
    if not segs:
        return []
    from rake_nltk import Rake
    r = Rake(stopwords=STOP, punctuations=set(), max_length=N_MAX, include_repeated_phrases=False,
             sentence_tokenizer=lambda t: t.split("\n"), word_tokenizer=str.split)
    r.extract_keywords_from_text("\n".join(" ".join(t) for t in segs))
    return _chon(r.get_ranked_phrases(), k)


# ------------------------------------------------------------ 4. TF-IDF (mỗi dòng bill là một "tài liệu")
def tfidf(van_ban, k=K):
    segs = prep(van_ban)
    if not segs:
        return []
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(analyzer=lambda toks: list(_ngrams([toks]).elements()), sublinear_tf=True)
    try:
        m = vec.fit_transform(segs)
    except ValueError:                   # không có cụm ứng viên nào
        return []
    diem = m.sum(axis=0).A1
    ten = vec.get_feature_names_out()
    return _chon([ten[i] for i in sorted(range(len(ten)), key=lambda i: (-diem[i], -len(ten[i])))], k)


# ------------------------------------------------------------ 5. TextRank (PageRank trên đồ thị từ)
def textrank(van_ban, k=K):
    segs = prep(van_ban)
    if not segs:
        return []
    import networkx as nx
    g = nx.Graph()
    for toks in segs:
        tu = [t for t in toks if t not in STOP]
        g.add_nodes_from(tu)
        for i, a in enumerate(tu):
            for b in tu[i + 1:i + 3]:                      # cửa sổ đồng xuất hiện 2 từ
                if a != b:
                    w = g.get_edge_data(a, b, {"weight": 0})["weight"]
                    g.add_edge(a, b, weight=w + 1)
    if not g:
        return []
    pr = nx.pagerank(g, alpha=0.85, weight="weight")
    # điểm cụm = tổng điểm các từ, chuẩn hóa nhẹ theo độ dài để cụm dài không luôn thắng
    diem = {c: sum(pr.get(t, 0) for t in c.split()) / math.sqrt(len(c.split())) for c in _ngrams(segs)}
    return _chon(sorted(diem, key=lambda c: (-diem[c], -len(c))), k)


TOOLS = {"KeyBERT": keybert, "YAKE": yake, "RAKE": rake, "TF-IDF": tfidf, "TextRank": textrank}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__); sys.exit()
    chu = open(sys.argv[1], encoding="utf-8").read()
    for ten, fn in TOOLS.items():
        try:
            print(f"{ten:9s}: " + "; ".join(fn(chu, K)))
        except Exception as e:
            print(f"{ten:9s}: LỖI {type(e).__name__}: {e}")
