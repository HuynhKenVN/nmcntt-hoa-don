"""Tạo bao-cao-hoa-don.pdf từ số liệu đã chấm (bản tóm tắt của bao-cao.md)."""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont("F", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("FB", r"C:\Windows\Fonts\arialbd.ttf"))
pdfmetrics.registerFontFamily("F", normal="F", bold="FB")

body = ParagraphStyle("b", fontName="F", fontSize=10.5, leading=15, spaceAfter=5)
h1 = ParagraphStyle("h1", fontName="FB", fontSize=20, leading=25, spaceAfter=4)
h2 = ParagraphStyle("h2", fontName="FB", fontSize=14, leading=18, spaceBefore=12, spaceAfter=6,
                    textColor=colors.HexColor("#1f4e79"))
small = ParagraphStyle("s", parent=body, fontSize=9, leading=12, textColor=colors.HexColor("#555555"))
cell = ParagraphStyle("c", fontName="F", fontSize=9.5, leading=12)
cellb = ParagraphStyle("cb", parent=cell, fontName="FB")


def P(t, s=body):
    return Paragraph(t, s)


def bullets(items):
    return [P("• " + t) for t in items]


def bang(rows, widths, top=None):
    data = [[Paragraph(str(c), cellb if i == 0 else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce6f1")),
          ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if top:
        st.append(("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#e2f0d9")))
    t.setStyle(TableStyle(st))
    return t


s = []
s += [P("Báo cáo: đọc thông tin hóa đơn từ ảnh", h1),
      P("Môn Nhập môn Công nghệ thông tin, ĐH Khoa học Tự nhiên TP.HCM. Số liệu ngày 14/11/2026, "
        "chấm trên 23 ảnh bill thật (23 bill khác nhau).", small)]

s += [P("1. Domain đã chọn: hóa đơn / bill", h2),
      P("Hệ thống: <b>ảnh → OCR → KWE → thông tin của ảnh</b>. Thông tin cần ra: tên cửa hàng, địa chỉ, ngày, giờ, "
        "số hóa đơn, tổng tiền, danh sách món."),
      P("Bộ ảnh thử gồm 23 bill thật: 5 ảnh thẳng, 2 nghiêng, 3 mờ, 4 chụp xa, 9 ảnh bị xoay 90°. "
        "Có bill quán trà sữa, siêu thị, cửa hàng quần áo, MR.DIY và bill tiếng Anh. "
        "Đáp án (ground truth) được điền bằng cách đọc từng ảnh bằng mắt.")]
s += [P("Cách chấm (thang 10, theo mắt người)", h2)]
s += bullets([
    "<b>OCR:</b> mỗi trường lấy độ giống chuỗi (partial ratio) chia 10; đọc được nửa câu ≈ 5. "
    "Mức đối chứng (chấm bằng chữ của bill khác) ≈ 5,6–5,9 nên điểm OCR chỉ có nghĩa trong khoảng ~5,8 → 10.",
    "<b>KWE:</b> 10 × F1 giữa từ khóa tìm được và {tên cửa hàng, địa chỉ, từng món}, không phân biệt dấu. "
    "Số từ khóa tỉ lệ theo độ dài bill (6–20). Mức đối chứng ≈ 0,3.",
])

s += [P("2. Năm tool OCR và kết quả kiểm tra", h2),
      P("Năm tool dùng chung một giao diện (ảnh → chữ), chạy trên cùng 23 ảnh:")]
s += bullets([
    "<b>Google Lens</b> (thư viện chrome-lens-ocr): gửi ảnh lên Google, cần internet.",
    "<b>PaddleOCR 3.7</b> (tiếng Việt): chạy trên máy.",
    "<b>VietOCR</b> (vgg_transformer, dò dòng chữ bằng EasyOCR): chạy trên máy.",
    "<b>EasyOCR</b> (vi + en): chạy trên máy.",
    "<b>Tesseract 5</b> (vie+eng, có tiền xử lý ảnh): chạy trên máy.",
])
s += [Spacer(1, 4), bang([
    ["Hạng", "Tool", "Điểm /10", "Đối chứng", "Giây/ảnh", "Chạy ở đâu"],
    ["1", "Google Lens", "9,68", "5,85", "1,76", "Google, cần mạng"],
    ["2", "PaddleOCR", "8,42", "5,67", "98,4", "Trên máy"],
    ["3", "VietOCR", "6,57", "4,77", "38,8", "Trên máy"],
    ["4", "EasyOCR", "5,91", "4,58", "34,3", "Trên máy"],
    ["5", "Tesseract", "5,63", "4,57", "3,87", "Trên máy"],
], [1.5, 3.4, 2.2, 2.2, 2.2, 4.0], top=True), Spacer(1, 8)]
s += [P("Điểm theo điều kiện chụp:"), bang([
    ["Tool", "Thẳng (5)", "Nghiêng (2)", "Mờ (3)", "Xa (4)", "Xoay 90° (9)"],
    ["Google Lens", "9,71", "9,73", "9,49", "9,59", "9,75"],
    ["PaddleOCR", "9,40", "9,59", "8,24", "9,26", "7,31"],
    ["VietOCR", "9,62", "8,89", "6,98", "7,81", "3,66"],
    ["EasyOCR", "8,75", "8,00", "5,99", "6,73", "3,48"],
    ["Tesseract", "8,46", "5,99", "5,59", "5,88", "3,87"],
], [3.4, 2.4, 2.6, 2.2, 2.2, 2.8]), Spacer(1, 6)]
s += bullets([
    "Google Lens vượt xa các tool còn lại và đọc tốt ở mọi điều kiện, kể cả ảnh xoay 90° và ảnh mờ.",
    "VietOCR, EasyOCR, Tesseract rất yếu với ảnh xoay 90° (3,5–3,9, sát mức đối chứng).",
    "PaddleOCR là tool chạy trên máy tốt nhất nhưng chậm (~98 giây/ảnh trên CPU này).",
])
s += [P("<b>Lựa chọn: Google Lens.</b> Điểm cao nhất (9,68), nhanh nhất trong nhóm điểm cao, chịu được ảnh xoay và mờ. "
        "Đổi lại ảnh bill được gửi lên Google nên cần internet, và bill có tên/số điện thoại khách sẽ bị Google thấy."),
      ]

s += [P("3. Năm tool KWE (trích từ khóa) và kết quả kiểm tra", h2),
      P("Năm tool chạy trên chữ do Google Lens đọc, qua cùng bước tiền xử lý (bỏ chữ rác như khẩu hiệu, QR, chính sách đổi trả):")]
s += bullets([
    "<b>TextRank</b>: tự viết bằng networkx, xếp hạng cụm từ dạng đồ thị.",
    "<b>RAKE</b>: tách cụm từ theo từ dừng.",
    "<b>KeyBERT</b>: so độ giống ngữ nghĩa (mô hình paraphrase-multilingual-MiniLM-L12-v2).",
    "<b>TF-IDF</b>: tần suất từ trên cả tập bill.",
    "<b>YAKE</b>: thống kê từ trong từng văn bản.",
])
s += [Spacer(1, 4), bang([
    ["Hạng", "Tool", "Điểm /10", "Đối chứng", "Giây/ảnh"],
    ["1", "TextRank", "4,26", "0,39", "0,009"],
    ["2", "RAKE", "3,53", "0,33", "0,003"],
    ["3", "KeyBERT", "3,13", "0,32", "0,50 (+ nạp mô hình)"],
    ["4", "TF-IDF", "2,21", "0,24", "0,007"],
    ["5", "YAKE", "2,11", "0,17", "0,015"],
], [1.6, 3.6, 2.6, 2.6, 5.0], top=True), Spacer(1, 6)]
s += [P("Điểm KWE thấp ở mọi tool vì bill thật có nhiều chữ không phải thông tin (khẩu hiệu, mã QR, chính sách) "
        "và mỗi bill có khá nhiều đáp án (trung bình 4,4; siêu thị 14). Qua các lần chỉnh trên ảnh thật, "
        "TextRank luôn đứng đầu (2,82 → 3,52 → 4,26).")]
s += [P("<b>Lựa chọn: TextRank.</b> Điểm cao nhất, chạy tức thì (9 ms/ảnh), không cần tải mô hình.")]

s += [P("4. Kết quả cả hệ thống (Google Lens + TextRank)", h2),
      P("Điểm của thông tin mà app hiện ra, chấm khắt khe hơn: tổng tiền, ngày, giờ phải đúng hẳn mới có điểm. "
        "Sau khi sửa quy tắc trích xuất, điểm tăng từ 4,93 lên <b>8,33/10</b>."),
      bang([
          ["Trường", "Ngày", "Giờ", "Số HĐ", "Tổng tiền", "Địa chỉ", "Tên cửa hàng", "Món"],
          ["Điểm", "10,0", "10,0", "9,1", "8,3", "8,0", "6,8", "6,4"],
      ], [2.0, 1.6, 1.6, 1.8, 2.2, 2.0, 3.3, 1.6]), Spacer(1, 6),
      P("Theo điều kiện: thẳng 9,60; mờ 9,01; xoay 8,26; nghiêng 7,77; chụp xa 6,65. "
        "Trên 12 ảnh bill giả để thử: 10,00.")]

s += [P("5. Hạn chế", h2)]
s += bullets([
    "Quy tắc và danh sách chữ rác được chỉnh trên chính 23 ảnh này nên 8,33 là cận trên; bill của cửa hàng lạ có thể thấp hơn.",
    "Đáp án do đọc ảnh bằng mắt, chưa có người soát lại.",
    "Còn yếu: bill có nhiều tờ giấy chồng nhau, bill siêu thị dài, tên món xuống dòng.",
    "4 OCR ngoài Google Lens chưa chạy lại sau khi thêm bước nhận hướng xoay ảnh.",
])

doc = SimpleDocTemplate("bao-cao-hoa-don.pdf", pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                        topMargin=1.8 * cm, bottomMargin=1.8 * cm, title="Báo cáo đọc thông tin hóa đơn từ ảnh")
doc.build(s)
print("ok")
