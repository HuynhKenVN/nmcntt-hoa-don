"""
Tạo bộ ảnh bill MẪU (bill giả, render bằng máy) vào mau/img/ + mau/ground-truth.json.
Chỉ để kiểm tra 5 OCR / 5 KWE / app có chạy không trong lúc chưa có ảnh chụp thật.
ĐIỂM TRÊN ẢNH MẪU KHÔNG DÙNG ĐỂ NỘP: ảnh render sạch hơn ảnh chụp rất nhiều.

Chạy:  python tao-anh-mau.py
"""
import os, json, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from chung import BASE

OUT = os.path.join(BASE, "mau")
FONT, FONT_B = r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\consolab.ttf"
W = 42                                     # số ký tự mỗi dòng bill (cột tên món rộng 22, đủ cho tên dài nhất)


def hang(ten, sl, dg, tt):
    return f"{ten[:W - 20]:<{W - 20}}{sl:>3}{dg:>8}{tt:>9}"


def hai_cot(trai, phai):
    return f"{trai}{phai:>{W - len(trai)}}"


BILLS = {
    "bill01": {
        "gt": {"ten_cua_hang": "CÀ PHÊ MỘC LAN", "dia_chi": "123 Nguyễn Văn Cừ, P.4, Q.5, TP.HCM",
               "ngay": "12/11/2026", "gio": "14:35", "so_hoa_don": "HD001234", "tong_tien": "125.000",
               "mon_hang": ["Cà phê sữa đá", "Trà đào cam sả", "Bánh mì bơ tỏi"]},
        "dong": [("B", "CÀ PHÊ MỘC LAN"), ("C", "123 Nguyễn Văn Cừ, P.4, Q.5, TP.HCM"), ("C", "ĐT: 028 1234 5678"),
                 ("C", ""), ("B", "HÓA ĐƠN BÁN HÀNG"), ("L", "Số HĐ: HD001234"),
                 ("L", hai_cot("Ngày: 12/11/2026", "Giờ: 14:35")), ("L", "Thu ngân: Lan"), ("L", "-" * W),
                 ("L", hang("Tên hàng", "SL", "Đ.Giá", "T.Tiền")), ("L", "-" * W),
                 ("L", hang("Cà phê sữa đá", 2, "25.000", "50.000")),
                 ("L", hang("Trà đào cam sả", 1, "45.000", "45.000")),
                 ("L", hang("Bánh mì bơ tỏi", 1, "30.000", "30.000")), ("L", "-" * W),
                 ("LB", hai_cot("Tổng cộng:", "125.000")), ("L", hai_cot("Tiền khách đưa:", "200.000")),
                 ("L", hai_cot("Tiền thừa:", "75.000")), ("C", ""), ("C", "Cảm ơn quý khách!"),
                 ("C", "Wifi: moclan  Pass: 12345678")]},
    "bill02": {
        "gt": {"ten_cua_hang": "SIÊU THỊ MINI HOA SEN", "dia_chi": "45 Lê Lợi, Phường Bến Nghé, Quận 1, TP.HCM",
               "ngay": "05/10/2026", "gio": "09:12", "so_hoa_don": "0007421", "tong_tien": "130.000",
               "mon_hang": ["Sữa tươi không đường", "Mì gói hảo hạng", "Nước suối 500ml", "Trứng gà hộp"]},
        "dong": [("B", "SIÊU THỊ MINI HOA SEN"), ("C", "45 Lê Lợi, Phường Bến Nghé,"), ("C", "Quận 1, TP.HCM"),
                 ("C", "Hotline: 1900 0000"), ("C", ""), ("B", "PHIẾU THANH TOÁN"), ("L", "Số: 0007421"),
                 ("L", "05/10/2026 09:12"), ("L", "=" * W),
                 ("L", hang("Sữa tươi không đường", 2, "34.500", "69.000")),
                 ("L", hang("Mì gói hảo hạng", 5, "4.200", "21.000")),
                 ("L", hang("Nước suối 500ml", 3, "5.000", "15.000")),
                 ("L", hang("Trứng gà hộp", 1, "32.000", "32.000")), ("L", "=" * W),
                 ("L", hai_cot("Tổng tiền hàng", "137.000")), ("L", hai_cot("Giảm giá", "7.000")),
                 ("LB", hai_cot("Thanh toán", "130.000")), ("L", hai_cot("Tiền mặt", "150.000")),
                 ("L", hai_cot("Trả lại", "20.000")), ("C", ""), ("C", "Xin cảm ơn và hẹn gặp lại")]},
    "bill03": {
        "gt": {"ten_cua_hang": "QUÁN CƠM TẤM CÔ BA", "dia_chi": "210 Điện Biên Phủ, P.7, Q.3, TP.HCM",
               "ngay": "28/09/2026", "gio": "12:05", "so_hoa_don": "000358", "tong_tien": "136.000",
               "mon_hang": ["Cơm tấm sườn bì chả", "Canh khổ qua", "Trà đá"]},
        "dong": [("B", "QUÁN CƠM TẤM CÔ BA"), ("C", "Đ/c: 210 Điện Biên Phủ, P.7, Q.3,"), ("C", "TP.HCM"),
                 ("C", ""), ("B", "HÓA ĐƠN"), ("L", hai_cot("Số HĐ: 000358", "Bàn: 12")),
                 ("L", "Ngày 28/09/2026 12:05"), ("L", "-" * W),
                 ("L", hang("Cơm tấm sườn bì chả", 2, "55.000", "110.000")),
                 ("L", hang("Canh khổ qua", 1, "20.000", "20.000")),
                 ("L", hang("Trà đá", 2, "3.000", "6.000")), ("L", "-" * W),
                 ("LB", hai_cot("TỔNG CỘNG", "136.000")), ("C", ""), ("C", "Hẹn gặp lại quý khách")]},
}


def ve_bill(dong):
    f, fb, ftit = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT_B, 30), ImageFont.truetype(FONT_B, 40)
    cw = f.getlength("0")
    rong, cao_dong, le = int(cw * W) + 80, 44, 40
    img = Image.new("RGB", (rong, le * 2 + cao_dong * len(dong) + 20), (250, 249, 244))
    d = ImageDraw.Draw(img)
    y = le
    for kieu, chu in dong:
        font = ftit if kieu == "B" else fb if kieu == "LB" else f
        x = (rong - d.textlength(chu, font=font)) / 2 if kieu in "BC" else le
        d.text((x, y), chu, font=font, fill=(25, 25, 30))
        y += cao_dong + (10 if kieu == "B" else 0)
    return img


def len_ban(bill, ti_le=1.0, goc=0):
    """Đặt tờ bill lên 'mặt bàn' như ảnh chụp."""
    if ti_le != 1.0:
        bill = bill.resize((int(bill.width * ti_le), int(bill.height * ti_le)), Image.LANCZOS)
    tam = bill.convert("RGBA").rotate(goc, expand=True, resample=Image.BICUBIC)
    le = 90 if ti_le == 1.0 else 420
    nen = Image.new("RGB", (tam.width + 2 * le, tam.height + 2 * le), (120, 92, 66))
    nen.paste(tam, (le, le), tam)
    return nen


def nhieu(img, muc):
    rnd = random.Random(7)
    px = img.load()
    for _ in range(img.width * img.height // 6):
        x, y = rnd.randrange(img.width), rnd.randrange(img.height)
        dlt = rnd.randint(-muc, muc)
        px[x, y] = tuple(max(0, min(255, c + dlt)) for c in px[x, y])
    return img


def dk_thang(b):   return len_ban(b)
def dk_nghieng(b): return len_ban(b, goc=9)
def dk_mo(b):      return len_ban(b).filter(ImageFilter.GaussianBlur(2.2))
def dk_toi(b):     return nhieu(ImageEnhance.Brightness(len_ban(b)).enhance(0.3), 14)
def dk_xa(b):      return len_ban(b, ti_le=0.45, goc=-4)
def dk_loa(b):
    img = len_ban(b, goc=-3)
    mat = Image.new("L", img.size, 0)
    ImageDraw.Draw(mat).ellipse((img.width * 0.25, img.height * 0.3, img.width * 0.95, img.height * 0.62), fill=235)
    return Image.composite(Image.new("RGB", img.size, (255, 255, 255)), img, mat.filter(ImageFilter.GaussianBlur(70)))


DIEU_KIEN = {"bill01": ["thang", "nghieng", "loa", "toi"], "bill02": ["thang", "nghieng", "mo", "xa"],
             "bill03": ["thang", "loa", "toi", "mo"]}

if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "img"), exist_ok=True)
    gt = {}
    for ten, b in BILLS.items():
        goc = ve_bill(b["dong"])
        for dk in DIEU_KIEN[ten]:
            f = f"{ten}_{dk}.jpg"
            globals()["dk_" + dk](goc).save(os.path.join(OUT, "img", f), quality=88)
            gt[f] = {"obj": ten, "cond": dk, **b["gt"]}
    json.dump(gt, open(os.path.join(OUT, "ground-truth.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Đã tạo {len(gt)} ảnh mẫu trong {os.path.join(OUT, 'img')}")
