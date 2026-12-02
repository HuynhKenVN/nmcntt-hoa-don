"""
Lõi pipeline:  ảnh (1 hoặc nhiều ảnh của CÙNG một bill) -> OCR -> gộp -> KWE -> các trường hóa đơn.

    from trichxuat import phan_tich
    kq = phan_tich(["img/1.jpg", "img/1b.jpg"])

Dòng lệnh (in JSON để kiểm tra):
    python trichxuat.py anh.jpg [anh2.jpg ...]
    python trichxuat.py --ocr easyocr --kwe YAKE anh.jpg      đổi tool (mặc định: Google Lens + KWE_MAC_DINH)

Các trường dạng cố định (ngày, giờ, số HĐ, tổng tiền, địa chỉ, món hàng) lấy bằng quy tắc; tên cửa hàng chọn trong vài dòng
đầu bằng cách chấm điểm (vị trí, chữ in hoa, nằm trên dòng địa chỉ, khớp từ khóa KWE...). Mọi quy tắc so khớp trên chữ KHÔNG DẤU
vì nhiều bill in không dấu hoặc OCR sai dấu.
"""
import re, sys, json, unicodedata
from collections import Counter
from chung import strip_acc, token_f1, fuse_text, tach_dong
import kwe as KWE

OCR_MAC_DINH = "google lens"
KWE_MAC_DINH = "TextRank"       # tool KWE điểm cao nhất theo danh-gia-kwe.py (xem bao-cao.md)


# ---------------------------------------------------------------- tiện ích
GIONG_LATIN = str.maketrans("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧαοАВЕКМНОРСТХ", "ABEZHIKMNOPTYXaoABEKMHOPCTX")


def _kd(s):
    """Chữ thường không dấu (để so khớp)."""
    return strip_acc(s)


def _ascii(s):
    """Bỏ dấu nhưng GIỮ chữ hoa/thường (để cắt đúng mã số như 'C26TRY')."""
    s = unicodedata.normalize("NFD", str(s).replace("đ", "d").replace("Đ", "D").replace("₫", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _co(mau, s):
    return re.search(mau, s) is not None


CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef]+")

# Số tiền: có dấu nghìn (. , hoặc cách) hoặc 4-6 chữ số liền; thập phân tùy chọn; có thể có dấu trừ (giảm giá).
# Không nhận chuỗi số liền >= 7 chữ số (mã vạch, số điện thoại), số dính chữ/ngày/giờ.
TIEN_RE = r"(?<![\w.,/:#\-])-?(?:\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d{4,6})(?![\w\-/:]|[.,]\d)"


def _tiens(d):
    """Các số tiền trong dòng: [(giá trị, là_số_âm)]."""
    kq = []
    for m in re.finditer(TIEN_RE, d):
        s = m.group(0)
        neg = s.startswith("-")
        s = re.sub(r"[.,]\d{1,2}$", "", s.lstrip("-"))
        v = int(re.sub(r"\D", "", s))
        if v and not (re.fullmatch(r"20[1-4]\d", s) and not neg):      # 2026 là năm, không phải tiền
            kq.append((v, neg))
    return kq


def _dinh_dang(n):
    return f"{n:,}".replace(",", ".")


DT_RE = re.compile(r"hot ?line|tong dai|\bdt\b|\bsdt\b|\btel\b|\bphone\b|dien thoai|ma so thue|\bmst\b|\+84|"
                   r"(?<![\d.,])0\d(?:[ .\-]?\d){8,9}(?!\d)")
# địa chỉ: từ chỉ địa danh (viết không dấu)
DIA_DANH = re.compile(r"\b(?:duong|phuong|quan|huyen|thi xa|thanh pho|tinh|khu pho|tp|q|p|kp|tx|t|ward|district)\b\.?|"
                      r"\bhcm\b|ha noi|ho chi minh|viet nam|\bdi an\b|thu duc|binh duong")
NHAN_DIA_CHI = re.compile(r"(?:^|[\s(])(?:dia\s*chi|d/c|dc|add(?:ress)?)\s*[:.]", re.I)
NHAN_KHAC = re.compile(r"\b(?:dt|sdt|tel|phone|hotline|mst)\s*[:.]|ma so thue", re.I)
CHAT_RAC_MON = re.compile(r"^\W*(?:it|khong|them|bot|nhieu)\s+(?:da|duong|ngot|sua|cay)|^\W*item no|\bslip\b|\bstaff\b|salesp|\btrans\b|\bdate\b|\bquay\b|\bnv\b|nhom hang|description|"
                          r"^\W*san pham\W*$|cho khach|\bapp\b|diem|mua hang|^\W*(?:rcpt|invoice)|\bnet\.?amt|\bamount\b|ky hieu|\bmst\b")
KHAU_HIEU = re.compile(r"chuc|cam on|tich diem|quy khach|hen gap|thank|welcome|slay|powered|design by|since 19|you only|"
                       r"i love|ngon mieng|www|http|@|giu hoa don|khong doi|phieu|bien nhan|giao hang|nhom hang|khoi luong")

# Tổng tiền: mức 1 = số khách phải trả; mức 2 = tổng chung. LOAI = dòng KHÔNG phải tổng (tiền khách đưa, thừa, giảm giá, thuế...)
TONG_1 = re.compile(r"tong thanh toan|tien can thanh toan|phai thanh toan|phai tra|phai thu|amt due|amount due|grand total|"
                    r"^\W*thanh toan\b|tat ca\b")
TONG_2 = re.compile(r"tong cong|tong tien|tong so tien|\btong\b|\btotal\b|^\W*amount\b|thanh tien|\bcong\b")
LOAI = re.compile(r"khach dua|tien thua|tien thoi|tra lai|tien mat|\bcash\b|change|giam|chiet khau|tien hang|sub ?total|"
                  r"tam tinh|tien nhan|khach tra|tien khach|\bvat\b|\bthue\b|diem|voucher|so luong|tong sl|tong so mon|"
                  r"tong gia tri|discount|khuyen mai|total pay|total vnd.*momo|\bmomo\b|vietqr|\bvnpay\b")
DEM_MON = re.compile(r"so san pham|item\(s\)|tong sl|tong so mon|tong san pham|tong so luong")
CUOT_TIEU_DE = re.compile(r"ten hang|ten mon|don gia|\bstt\b|so luong")
THANH_TOAN = re.compile(r"cash|momo|vietqr|vnpay|zalopay|tien mat|visa|card|chuyen khoan|atm")
GIAM = re.compile(r"giam gia|chiet khau|khuyen mai|discount|voucher|period offer")


def _la_so_thuan(kd):
    """Dòng chỉ có số/đơn vị tiền (VND, đ), gần như không có chữ."""
    return len(re.findall(r"[a-z]", kd)) <= 3


def _so_tren_dong(dong, kd, i):
    """Các số tiền dương gắn với dòng i: trên chính dòng, hoặc ở dòng ngay dưới nếu dòng dưới chỉ có số."""
    if DT_RE.search(kd[i]):
        return []
    v = [x for x, neg in _tiens(dong[i]) if not neg]
    if v:
        return v
    if i + 1 < len(dong) and _la_so_thuan(kd[i + 1]) and not DT_RE.search(kd[i + 1]):
        return [x for x, neg in _tiens(dong[i + 1]) if not neg]
    return []


def _vung_mon(dong, kd):
    """Chỉ số dòng đầu tiên của phần TỔNG (món hàng nằm trước đó)."""
    for i, d in enumerate(kd):
        if DEM_MON.search(d):
            return i
        if (TONG_1.search(d) or TONG_2.search(d)) and not CUOT_TIEU_DE.search(d) and _so_tren_dong(dong, kd, i):
            return i
    return len(dong)


# ---------------------------------------------------------------- từng trường
THANG = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
NGAY_MAU = [
    (r"(?<!\d)(\d{4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})(?!\d)", "ymd"),
    (r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{1,2})[\s/\-.]+(\d{4})(?!\d)", "dmy"),
    (r"(?<!\d)(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{2,4})(?!\d)", "dMy"),
    (r"(?<![\d.,])(\d{1,2})\s*[/\-]\s*(\d{1,2})\s*[/\-]\s*(\d{2})(?!\d)", "dmy2"),
]


def tim_ngay(dong):
    """Trả về ('dd/mm/yyyy', chỉ số dòng) hoặc ('', -1). Thử dạng năm 4 chữ số trước, năm 2 chữ số sau cùng."""
    for mau, kieu in NGAY_MAU:
        for i, d in enumerate(dong):
            if DT_RE.search(_kd(d)):
                continue
            for m in re.finditer(mau, _ascii(d)):
                if kieu == "ymd":
                    y, mo, ng = int(m[1]), int(m[2]), int(m[3])
                elif kieu == "dMy":
                    if m[2].lower() not in THANG:
                        continue
                    ng, mo, y = int(m[1]), THANG[m[2].lower()], int(m[3])
                else:
                    ng, mo, y = int(m[1]), int(m[2]), int(m[3])
                if y < 100:
                    y += 2000
                if 1 <= ng <= 31 and 1 <= mo <= 12 and 2015 <= y <= 2040:
                    return f"{ng:02d}/{mo:02d}/{y}", i
    return "", -1


GIO_NHAN = re.compile(r"(?<![\d:.])([01]?\d|2[0-3])\s*[:hH.]\s*([0-5]\d)(?::[0-5]\d)?(?![\d])")
GIO_CHAC = re.compile(r"(?<![\d:.])([01]?\d|2[0-3])\s*[:hH]\s*([0-5]\d)(?::[0-5]\d)?(?![\d])")


def _bo_ngay(s):
    for mau, _ in NGAY_MAU:
        s = re.sub(mau, " ", s)
    return s


def tim_gio(dong, i_ngay):
    """Giờ: ưu tiên dòng có nhãn 'Giờ vào/Giờ' (lấy giờ đầu tiên, nhận cả dạng 11.36), rồi dòng có ngày, rồi mọi dòng."""
    kd = [_kd(d) for d in dong]
    for i, d in enumerate(dong):
        if _co(r"gio vao|gio ra|\bgio\b|\btime\b", kd[i]) and not DT_RE.search(kd[i]):
            s = _bo_ngay(_ascii(d))
            k = kd[i].find("gio vao")
            m = GIO_NHAN.search(s[k:] if k >= 0 else s)
            if m:
                return f"{int(m[1]):02d}:{m[2]}"
    ung = ([i_ngay] if i_ngay >= 0 else []) + [i for i in range(len(dong)) if i != i_ngay]
    for i in ung:
        if DT_RE.search(kd[i]):
            continue
        m = GIO_CHAC.search(_bo_ngay(_ascii(dong[i])))
        if m:
            return f"{int(m[1]):02d}:{m[2]}"
    return ""


ID = r"(#?[A-Za-z]{0,4}\d[\w\-/|]{2,}|#[A-Za-z0-9]{3,})"
SO_HD_MAU = [
    r"\bso\s*(?:hd|hoa\s*don|phieu|chung\s*tu)\b\s*[.:#]*\s*" + ID,
    r"(?:\bma\s*(?:hd|hoa\s*don)\b|\bma\s*don(?:\s*hang)?\b|\brcpt\b|\b(?:receipt|invoice|bill)\s*(?:no|#)\b)\s*[.:#]*\s*" + ID,
    r"\bso\s*bill\b\s*[.:#]*\s*" + ID,
    r"\bso\b\s*[.:#]*\s*" + ID,
]


def tim_so_hd(dong):
    kd = [_kd(d) for d in dong]
    for mau in SO_HD_MAU:
        for i, d in enumerate(dong):
            if DT_RE.search(kd[i]) or _la_dia_chi(kd[i]) or _co(r"so luong|so ban|so san pham|so dien|so tien|so diem", kd[i]):
                continue
            m = re.search(mau, _ascii(d), flags=re.I)
            if m and not any(re.fullmatch(mn, m[1]) for mn, _ in NGAY_MAU):
                return m[1].strip("-/|")
    for d in dong:                                   # không có nhãn: mã dạng R000081153 đứng riêng
        m = re.search(r"(?<![\w])([A-Z]\d{8,12})(?![\w])", _ascii(d))
        if m:
            return m[1]
    return ""


def tim_tong(dong, kd, mon, i_vung):
    """Tổng tiền. Thứ tự tin cậy: (1) khớp tổng các món trừ giảm giá; (2) dòng 'phải trả/thanh toán/tất cả';
    (3) dòng 'tổng cộng/tổng tiền'; (4) số xuất hiện nhiều lần nhất; (5) tổng các món."""
    ung = {1: [], 2: []}
    mot_so = Counter()
    giam = set()
    for i, d in enumerate(kd):
        if DT_RE.search(d):
            continue
        for v, neg in _tiens(dong[i]):
            if (neg and not THANH_TOAN.search(d)) or GIAM.search(d):
                giam.add(v)
            elif not LOAI.search(d):
                mot_so[v] += 1
        if LOAI.search(d):
            continue
        muc = 1 if TONG_1.search(d) else 2 if TONG_2.search(d) else 0
        if muc:
            v = [x for x in _so_tren_dong(dong, kd, i) if x >= 2000]     # bỏ "Tổng 1,000" (số lượng)
            if v:
                ung[muc].append(max(v))
    tong_mon = sum(m["gia"] for m in mon)
    if tong_mon:
        s = tong_mon - sum(giam)
        co_nhan = set(ung[1] + ung[2])
        # khớp tổng các món (trừ giảm giá): đáng tin khi có >= 2 món, hoặc 1 món mà dòng tổng có nhãn cũng ra đúng số đó
        if s > 0 and ((len(mon) >= 2 and (s in mot_so or s in co_nhan)) or s in co_nhan):
            return s
    for muc in (1, 2):
        if ung[muc]:
            return ung[muc][-1]
    lap = [(c, v) for v, c in mot_so.items() if c >= 2 and v >= 2000]
    if lap:
        return max(lap)[1]
    return (tong_mon - sum(giam)) if tong_mon - sum(giam) > 0 else None


def _la_dia_chi(kd):
    """Dòng địa chỉ (đã không dấu): có nhãn, hoặc >= 2 từ địa danh, hoặc 'số nhà + tên đường, phường...'."""
    n = len(DIA_DANH.findall(kd))
    return NHAN_DIA_CHI.search(kd) is not None or n >= 2 or (n >= 1 and "," in kd and _co(r"^\W*\d+\w?(?:/\d+)*\s+[a-z]", kd))


BAT_DAU_DIA_CHI = re.compile(r"^\W*(?:so\s+)?\d+[a-z]?(?:[/\-]\d+[a-z]?)*\s+[a-z]")
TIEP_DIA_CHI = re.compile(r"^\W*(?:p|q|tp|tx|t|f)\.?\s*\w|^\W*(?:phuong|quan|huyen|thanh pho|tinh|ho chi minh|di an|thu duc|"
                          r"viet nam|ward|district|city)\b")


def _tiep_dia_chi(dong, kd, i):
    """Các dòng tiếp theo của địa chỉ bị xuống dòng (phường, quận, thành phố...)."""
    them = []
    j = i + 1
    while j < len(dong) and len(them) < 3:
        d = kd[j]
        if (DT_RE.search(d) or KWE.DONG_RAC.search(d) or _tiens(dong[j]) or len(dong[j]) > 60 or _co(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d", d)
                or not (TIEP_DIA_CHI.search(d) or DIA_DANH.search(d))):
            break
        them.append(j)
        j += 1
    return them


def tim_dia_chi(dong):
    """Trả về (địa chỉ, tập chỉ số dòng đã dùng)."""
    kd = [_kd(d) for d in dong]
    # 1) có nhãn 'Địa chỉ:/Đ/c:/Address:' ở bất kỳ đâu (kể cả giữa dòng hoặc cuối bill)
    for i, d in enumerate(dong):
        m = NHAN_DIA_CHI.search(kd[i])
        if not m:
            continue
        gt = re.sub(r"\s+", " ", d[m.end():]).strip(" ,:")
        gt = NHAN_KHAC.split(gt)[0].strip(" ,:")
        if len(re.findall(r"[^\W\d_]", gt)) < 3 or _co(r"^(?:khong|none|n/?a)\b", _kd(gt)):
            continue
        dung = {i}
        for j in _tiep_dia_chi(dong, kd, i) if not gt.endswith(",") or True else []:
            gt += (" " if gt.endswith(",") else ", ") + dong[j].strip(" ,")
            dung.add(j)
        return gt.strip(" ,"), dung
    # 2) không nhãn: dòng đầu có >= 2 từ địa danh, hoặc 'số nhà + tên đường' mà dòng sau là phường/quận...
    for i, d in enumerate(dong[:14]):
        if _tiens(d) or DT_RE.search(kd[i]) or KWE.DONG_RAC.search(kd[i]):
            continue
        tiep = _tiep_dia_chi(dong, kd, i)
        bat_dau = BAT_DAU_DIA_CHI.search(kd[i]) and (tiep or DIA_DANH.search(kd[i]))
        if bat_dau or len(DIA_DANH.findall(kd[i])) >= 2:
            gt = d.strip(" ,")
            for j in tiep:
                gt += (" " if gt.endswith(",") else ", ") + dong[j].strip(" ,")
            return gt, {i, *tiep}
    return "", set()


def _sach_ten(d):
    """Cắt từ nhãn 'Đc:/ĐT:/Address:...' trở đi, bỏ chữ Hán. Trả về (tên, có_cắt)."""
    d = CJK.sub(" ", d)
    phan = re.split(r"(?:d[cC]|Đ[Cc]|Địa chỉ|Dia chi|Address|Add|ĐT|Tel|Phone|Hotline)\s*[:.]", d)
    return re.sub(r"\s+", " ", phan[0]).strip(" -|*#.,:"), len(phan) > 1


def tim_ten_cua_hang(dong, tu_khoa, dung_dia_chi):
    """Tên cửa hàng: chấm điểm các ô chữ ở đầu bill (mỗi cột ngăn bằng >= 2 dấu cách là một ô) và dòng ngay trên dòng địa chỉ."""
    dong_tren = min(dung_dia_chi) - 1 if dung_dia_chi else -1
    ung_vien = []
    for i, d in enumerate(dong):
        if i >= 16 and i != dong_tren:
            continue
        for manh in re.split(r"\s{2,}", d):
            ten, da_cat = _sach_ten(manh)
            ngoac = re.search(r"\(\s*([A-Z0-9][^()]{3,}?)\s*\)", ten)
            # tên trong ngoặc (bill MR.DIY: "(MRDIY 234 TO NGOC VAN)") chỉ tin khi ngay dưới dòng mã số thuế hoặc toàn chữ hoa
            sau_mst = i > 0 and _co(r"ma so thue|mst", _kd(dong[i - 1]))
            trong_ngoac = bool(ngoac and not _co(r"\d{7,}", ngoac[1]) and len(ngoac[1]) >= 6 and (sau_mst or ngoac[1].isupper()))
            if trong_ngoac:
                ten = ngoac[1].strip()
            k = _kd(ten)
            chu = len(re.findall(r"[^\W\d_]", ten))
            if (chu < 2 or (chu < 3 and len(ten) < 4) or (i in dung_dia_chi and not da_cat) or DT_RE.search(_kd(manh)) or (KWE.DONG_RAC.search(k) and not trong_ngoac)
                    or KHAU_HIEU.search(k) or _co(r"^\w[\w ]{1,18}:\s*\S", ten) or _tiens(ten) or _co(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d", k)
                    or (len(ten) > 6 and len(re.findall(r"\d", ten)) > 0.4 * len(ten)) or (_la_dia_chi(k) and not trong_ngoac)):
                continue
            diem = max(0.0, 1.5 - 0.2 * i)
            if i == dong_tren:
                diem += 2
            if trong_ngoac:
                diem += 4
            if da_cat:
                diem += 2                         # tên đứng ngay trước nhãn "Đc:"/"Address:" trên cùng một dòng
            if ten.isupper():
                diem += 1.5
            diem += 0.3 * min(len(ten.split()), 4)
            diem += max((token_f1(kw, ten) for kw in tu_khoa), default=0.0)
            ung_vien.append((diem, -i, ten))
    if not ung_vien:
        return ""
    tot = max(ung_vien)
    if -tot[1] == dong_tren and tot[2].isupper():       # tên nhiều dòng in hoa nằm ngay trên địa chỉ: nối dòng trước
        truoc = [u for u in ung_vien if -u[1] == dong_tren - 1 and u[2].isupper()]
        if truoc and len(re.findall(r"\w+", max(truoc)[2] + " " + tot[2])) <= 12:
            return max(truoc)[2] + " " + tot[2]
    return tot[2]


def _ten_mon(d):
    """Dòng -> (tên món đã làm sạch, số lượng hoặc None)."""
    t = CJK.sub(" ", d)
    t = re.sub(TIEN_RE, " ", t)
    t = re.sub(r"\bsl\s*:?\s*\d+\s*[xX]", " ", t)
    t = re.sub(r"(?<![A-Za-z])\d{6,}(?![A-Za-z])", " ", t)           # mã vạch
    t = re.sub(r"\bVAT\s*\d*\s*%?|\d+\s*%", " ", t, flags=re.I)
    t = re.sub(r"(?<![\w.,])\d+[.,]\d+(?![\w.,])", " ", t)             # 1,00 / 3,000
    sl = re.search(r"(?<![\w.,])(\d{1,3})(?![\w.,%])", t)
    t = re.sub(r"(?<!\w)[xX×](?!\w)", " ", t)
    t = re.sub(r"^\W*\d{1,3}\s+(?=\D)|(?<=\D)(?:\s+\d{1,3})+\W*$", " ", t)  # STT/số lượng ở đầu hoặc cuối
    t = re.sub(r"\s+", " ", t).strip(" -|*#=_~.,:+()")
    return t, (int(sl[1]) if sl else None)


def tim_mon(dong, kd, i_vung):
    """Món hàng = dòng trước phần tổng có giá tiền; tên có thể nằm ở dòng ngay trên dòng giá (bill MR.DIY, Guardian...)."""
    mon, truoc, da_co = [], None, False
    for i, d in enumerate(dong[:i_vung]):
        k = kd[i]
        if KWE.DONG_RAC.search(k) or DT_RE.search(k) or CHAT_RAC_MON.search(k) or _co(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d", k) or _la_dia_chi(k):
            truoc = None
            continue
        if any(neg for _, neg in _tiens(d)):          # dòng có số âm = giảm giá, không phải món
            truoc = None
            continue
        ten, sl = "", None
        for manh in re.split(r"\s{2,}", d):           # tên món ở cột đầu có chữ (các cột sau có thể là chữ của tờ giấy khác)
            ten, sl = _ten_mon(manh)
            if len(re.findall(r"[^\W\d_]", ten)) >= 3:
                break
        if len(re.findall(r"[^\W\d_]", ten)) < 3:
            ten, sl = _ten_mon(d)
        co_ten = len(re.findall(r"[^\W\d_]", ten)) >= 3
        gia = [v for v, neg in _tiens(d) if not neg]
        if gia and co_ten:
            mon.append({"ten": ten, "so_luong": sl, "thanh_tien": _dinh_dang(gia[-1]), "gia": gia[-1]})
            truoc, da_co = None, True
        elif gia and truoc:
            mon.append({"ten": truoc, "so_luong": sl, "thanh_tien": _dinh_dang(gia[-1]), "gia": gia[-1]})
            truoc, da_co = None, True
        elif co_ten and not gia:
            if da_co and re.match(r"^\W*\d{1,2}\s+[^\W\d_]", d):    # dòng phụ có số lượng, không giá (bill Jollibee)
                mon.append({"ten": ten, "so_luong": sl, "thanh_tien": "", "gia": 0})
            else:
                truoc = ten
    return mon


# ---------------------------------------------------------------- pipeline
def tu_chu(van_ban, kwe=None):
    """Chữ OCR (đã gộp) -> dict các trường. Tách riêng để kiểm thử không cần ảnh."""
    dong = [unicodedata.normalize("NFC", d).translate(GIONG_LATIN) for d in tach_dong(van_ban)]
    kd = [_kd(d) for d in dong]
    tu_khoa = KWE.TOOLS[kwe or KWE_MAC_DINH](van_ban, KWE.chon_k(van_ban))
    i_vung = _vung_mon(dong, kd)
    mon = tim_mon(dong, kd, i_vung)
    tong = tim_tong(dong, kd, mon, i_vung)
    dia_chi, dung = tim_dia_chi(dong)
    ngay, i_ngay = tim_ngay(dong)
    ten = tim_ten_cua_hang(dong, tu_khoa, dung)
    if not mon:      # không tách được dòng "tên + giá": dùng từ khóa KWE (trừ tên cửa hàng, địa chỉ) làm món hàng
        mon = [{"ten": k, "so_luong": None, "thanh_tien": "", "gia": 0} for k in tu_khoa
               if token_f1(k, ten) < 0.5 and not (dia_chi and strip_acc(k) in strip_acc(dia_chi))]
    for m in mon:
        m.pop("gia", None)
    return {"ten_cua_hang": ten, "dia_chi": dia_chi, "ngay": ngay, "gio": tim_gio(dong, i_ngay),
            "so_hoa_don": tim_so_hd(dong), "tong_tien": _dinh_dang(tong) if tong else "",
            "mon_hang": mon, "tu_khoa": tu_khoa}


_ocr_cache = {}
def phan_tich(danh_sach_anh, ocr=None, kwe=None):
    """danh_sach_anh: đường dẫn 1 ảnh hoặc danh sách ảnh của cùng một bill. Trả về dict trường + chữ OCR thô."""
    import ocr as OCR
    if isinstance(danh_sach_anh, str):
        danh_sach_anh = [danh_sach_anh]
    ten = ocr or OCR_MAC_DINH
    if ten not in _ocr_cache:
        _ocr_cache[ten] = OCR.tao(ten)
    tho = [_ocr_cache[ten](p) for p in danh_sach_anh]
    kq = tu_chu(fuse_text(tho), kwe)
    kq.update({"so_anh": len(danh_sach_anh), "ocr": ten, "kwe": kwe or KWE_MAC_DINH, "chu_ocr": tho})
    return kq


if __name__ == "__main__":
    a = sys.argv[1:]
    chon = {}
    for co in ("--ocr", "--kwe"):
        if co in a:
            i = a.index(co); chon[co[2:]] = a[i + 1]; del a[i:i + 2]
    if not a:
        print(__doc__); sys.exit()
    print(json.dumps(phan_tich(a, **chon), ensure_ascii=False, indent=2))
