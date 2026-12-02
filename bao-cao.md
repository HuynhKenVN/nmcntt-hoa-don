# Báo cáo: đọc thông tin hóa đơn từ ảnh (NMCNTT)

Cập nhật 14/11/2026, số liệu trên **23 ảnh bill thật** trong `img/` (23 bill khác nhau, mỗi bill 1 ảnh).

> **Lưu ý khi dùng số liệu:** đáp án `ground-truth.json` do Claude đọc ảnh bằng mắt rồi điền, người nhóm chưa soát lại
> (xem `ghi-chu/nhap-mon-cntt.md`). Danh sách chữ rác của KWE (`DONG_RAC` trong `kwe.py`) được lập theo chính 23 bill này
> nên điểm KWE có thể cao hơn khi gặp bill của cửa hàng lạ.

## 1. Bài toán
- Pipeline: **ảnh → OCR → KWE → thông tin của ảnh**. Domain: **hóa đơn/bill**.
- Thông tin cần ra: tên cửa hàng, địa chỉ, ngày, giờ, số hóa đơn, tổng tiền, danh sách món.
- 23 ảnh gồm: 5 thẳng, 2 nghiêng, 3 mờ, 4 chụp xa, 9 bị xoay 90°; có bill quán trà sữa, siêu thị, cửa hàng quần áo, MR.DIY, bill tiếng Anh.

## 2. Cách chấm (thang 10, theo mắt người)
- **OCR:** mỗi trường `partial_ratio / 10` (đọc được nửa câu ≈ 5). Mức đối chứng (chấm bằng chữ của bill khác) ≈ 5,6–5,9,
  nên điểm OCR chỉ có nghĩa trong khoảng ~5,8 → 10.
- **KWE:** 10 × F1 giữa từ khóa và {tên cửa hàng, địa chỉ, từng món}, không phân biệt dấu. Số từ khóa tỉ lệ theo độ dài bill (6–20). Đối chứng ≈ 0,3.
- **Cả pipeline (điểm của thông tin app hiện ra):** khắt khe hơn. Tổng tiền, ngày, giờ phải đúng hẳn mới có điểm; tên, địa chỉ, món chấm F1.

## 3. So sánh 5 tool OCR (23 ảnh thật)

| Hạng | Tool | Điểm /10 | Đối chứng | Giây/ảnh (CPU) | Chạy ở đâu |
|---|---|---|---|---|---|
| 1 | **Google Lens** | **9,68** | 5,85 | 1,76 | Gửi ảnh lên Google, cần internet |
| 2 | PaddleOCR 3.7 | 8,42 | 5,67 | 98,4 | Trên máy |
| 3 | VietOCR (dò vùng bằng EasyOCR) | 6,57 | 4,77 | 38,8 | Trên máy |
| 4 | EasyOCR | 5,91 | 4,58 | 34,3 | Trên máy |
| 5 | Tesseract 5 (vie+eng) | 5,63 | 4,57 | 3,87 | Trên máy |

Theo điều kiện chụp:

| Tool | thẳng (5) | nghiêng (2) | mờ (3) | xa (4) | xoay 90° (9) |
|---|---|---|---|---|---|
| Google Lens | 9,71 | 9,73 | 9,49 | 9,59 | 9,75 |
| PaddleOCR | 9,40 | 9,59 | 8,24 | 9,26 | 7,31 |
| VietOCR | 9,62 | 8,89 | 6,98 | 7,81 | 3,66 |
| EasyOCR | 8,75 | 8,00 | 5,99 | 6,73 | 3,48 |
| Tesseract | 8,46 | 5,99 | 5,59 | 5,88 | 3,87 |

Nhận xét:
- **Google Lens vượt xa** các tool chạy trên máy, đọc tốt ở mọi điều kiện kể cả ảnh xoay 90° và mờ.
- Bill thật khó hơn nhiều so với ảnh render: điểm của VietOCR, EasyOCR, Tesseract tụt từ 8,9–9,8 (ảnh mẫu) xuống 5,6–6,6; ba tool này **rất yếu với ảnh xoay 90°** (3,5–3,9, sát mức đối chứng).
- PaddleOCR khá nhất trong nhóm chạy trên máy nhưng chậm (~98 giây/ảnh trên CPU này, do phải tắt MKL-DNN vì lỗi paddlepaddle 3.3.1).
- Với Lens, các trường điểm thấp nhất là địa chỉ (9,20) và món hàng (9,28): bill in nhỏ, nhiều dòng.

## 4. So sánh 5 tool KWE (trên chữ Google Lens, 23 ảnh)

| Hạng | Tool | Điểm /10 | Đối chứng | Giây/ảnh |
|---|---|---|---|---|
| 1 | **TextRank** (tự viết bằng networkx) | **4,20** | 0,39 | 0,009 |
| 2 | RAKE | 3,53 | 0,33 | 0,003 |
| 3 | KeyBERT (đa ngôn ngữ) | 3,11 | 0,32 | 0,50 (+ nạp mô hình) |
| 4 | TF-IDF | 2,21 | 0,24 | 0,007 |
| 5 | YAKE | 2,19 | 0,17 | 0,015 |

Điểm KWE thấp ở mọi tool vì bill thật có nhiều chữ không phải thông tin (khẩu hiệu, QR, chính sách đổi trả) và số đáp án
mỗi bill khá lớn (TB 4,4; bill siêu thị 14). Quá trình chỉnh trên ảnh thật (TextRank): lần đầu 2,82 → thêm lọc cả dòng rác 3,52 →
sửa cách xếp dòng cho ảnh xoay 4,20. Thứ hạng giữa các tool giữ nguyên qua các lần chỉnh: TextRank luôn đứng đầu.

## 5. Điểm của cả pipeline (Google Lens + TextRank, 23 ảnh)

**Trung bình 8,33/10** (sau khi sửa quy tắc trong `trichxuat.py`; trước khi sửa là 4,93).
Theo trường: Ngày 10,0; Giờ 10,0; Số HĐ 9,1; Tổng tiền 8,3; Địa chỉ 8,0; Tên cửa hàng 6,8; Món hàng 6,4.
Theo điều kiện: thẳng 9,60; mờ 9,01; xoay 8,26; nghiêng 7,77; chụp xa 6,65.

So 5 KWE trong pipeline: TextRank, KeyBERT, RAKE đều 8,33; YAKE và TF-IDF 8,29. Chênh lệch gần như bằng 0 vì phần lớn trường do quy tắc,
KWE chỉ dùng để chọn tên cửa hàng và làm phương án dự phòng cho món hàng.
(Điểm pipeline của 4 OCR còn lại tính trên chữ lưu từ trước khi thêm bước nhận hướng xoay và xếp dòng mới nên **không so công bằng** với Lens,
chỉ để tham khảo: PaddleOCR ~3,5; VietOCR ~3,2; EasyOCR ~1,9; Tesseract ~1,6.)
Kiểm tra trên 12 ảnh mẫu: Google Lens 10,00, không hỏng so với trước.

**Những gì đã sửa để từ 4,93 lên 8,33:**
- Chữ OCR: tự nhận ảnh xoay và chọn đúng chiều đọc bằng chữ đầu bill ("số HĐ", "ngày", tiêu đề cột) và cuối bill ("tổng cộng", "cảm ơn", "quét mã").
- Tổng tiền: không nhận mã vạch/số dài/năm "2026" là tiền; ưu tiên số khớp tổng các món trừ giảm giá; nhận nhãn "TẤT CẢ", "Amt Due"; số lặp nhiều lần là phương án dự phòng.
- Ngày/giờ: nhận dạng `2023-07-11`, `17 Jun 23`, `21/09 2024`, giờ `11.36`; ưu tiên "Giờ vào".
- Số HĐ: nhận "Số HĐ/Số phiếu/Mã HĐ/Rcpt/Mã đơn hàng/Số chứng từ" theo thứ tự ưu tiên và mã đứng riêng dạng `R000081153`.
- Địa chỉ: tìm nhãn "Địa chỉ/Đc/Address" ở bất kỳ đâu (kể cả cuối bill), nối các dòng bị xuống dòng (phường, quận, thành phố), nhận cả địa chỉ không nhãn.
- Tên cửa hàng: chấm điểm thay vì lấy dòng đầu; tên nằm trên dòng địa chỉ; tên trong ngoặc dưới mã số thuế (MR.DIY); mỗi cột ngăn bằng ≥ 2 dấu cách là một ô.
- Món hàng: tên ở dòng trên dòng giá, dòng phụ có số lượng không giá (Jollibee), bỏ dòng giảm giá/số âm.

**Còn yếu (khó vì chữ OCR lộn xộn hoặc bill lạ):**
- Bill có nhiều tờ giấy khác chồng sát (ảnh 10, 11, 14): tên, địa chỉ, tổng tiền hay sai.
- Bill siêu thị dài như Satrafoods (ảnh 5, 14 món) chỉ lấy được 1 món; bill GS25 (ảnh 6, 7) có nhãn và số tách xa nhau nên sai tên, món, tổng.
- Tên món xuống dòng (ảnh 8: "TRÀ XANH / KIWI (L)") bị cắt dở; bill TGDD (ảnh 9) chọn nhầm tên cửa hàng.
- Tên trong logo bị OCR đọc sai (ảnh 4 "JOLLIJOLLIBEE" thay vì "JOLLIBEE") không khớp đáp án.

**Cảnh báo quá khớp:** các quy tắc được chỉnh trực tiếp trên chính 23 ảnh này nên 8,33 là cận trên; điểm trên bill của cửa hàng lạ có thể thấp hơn.

## 6. Quyết định cho app (tạm thời)
- **OCR: Google Lens** — điểm cao nhất, nhanh, chịu được ảnh xoay/mờ. Đổi lại: ảnh bill gửi lên Google và cần mạng; bill có tên/SĐT khách sẽ bị Google thấy.
- **KWE: TextRank** — đứng đầu trên cả KWE đơn lẻ và pipeline, chạy tức thì, không cần tải mô hình.
- Các trường dạng cố định lấy bằng quy tắc (`trichxuat.py`); xem mục 5 về phần còn yếu.

## 7. Thay đổi kỹ thuật quan trọng trong lúc làm
- `ocr.py::gom_dong`: tự nhận ảnh chụp xoay 90°/180°/270° bằng cách thử các trục, chọn trục ít ô chữ đè nhau nhất, rồi chọn chiều bằng chữ chân bill ("cảm ơn", "quét mã"...). Trước đó 9/23 ảnh xoay bị gộp thành dòng dài vô nghĩa.
- `kwe.py`: lọc cả dòng rác trên chữ không dấu; số từ khóa tỉ lệ theo độ dài bill (`chon_k`).
- `danh-gia-pipeline.py`: chấm từng trường của kết quả cuối. `trichxuat.py`: viết lại các quy tắc (mục 5).
- `chung.py::score_ngay`: ngày dạng `2023-07-11`, `17 Jun 23` không còn bị 0 điểm.

## 8. Cách chạy lại (trong `NMCNTT/hoa-don`, dùng Python của `..\.venv`)

```
..\.venv\Scripts\python.exe danh-gia-ocr.py              chấm 5 OCR (lưu ocr-out-<tool>.json, diem-ocr.json)
..\.venv\Scripts\python.exe danh-gia-kwe.py              chấm 5 KWE (diem-kwe.json)
..\.venv\Scripts\python.exe danh-gia-pipeline.py         chấm cả pipeline (thêm --chi-tiet để xem trường sai)
..\.venv\Scripts\python.exe trichxuat.py img\anh.jpg     in JSON kết quả của một ảnh
chay-app.bat                                             mở app
```
Thêm `--mau` vào ba lệnh chấm để dùng 12 ảnh bill giả trong `mau/` (chỉ để thử, điểm trên đó không để nộp).

## 9. Hạn chế đã biết
- Mỗi bill chỉ có 1 ảnh nên chưa thử được gộp nhiều góc của cùng một bill.
- Đáp án chưa được người soát; số liệu chấm chịu ảnh hưởng nếu có chỗ đọc sai.
- KWE và các quy tắc của pipeline đều chỉnh theo chính bộ 23 ảnh (nguy cơ quá khớp, xem mục 5).
- 4 OCR ngoài Lens chưa chạy lại với bước nhận hướng xoay mới.
