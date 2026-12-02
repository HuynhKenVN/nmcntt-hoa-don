"""
App desktop: đưa ảnh hóa đơn vào -> ra thông tin.
Chạy:  python app.py     (hoặc bấm đúp chay-app.bat)
Chọn được nhiều ảnh của CÙNG một bill (nhiều góc chụp) để kết quả chắc hơn.
Lưu ý: ảnh được gửi lên Google Lens để đọc chữ, cần có internet.
"""
import os, json, queue, threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageOps

KIEU_ANH = [("Ảnh", "*.jpg *.jpeg *.png *.bmp *.webp"), ("Tất cả", "*.*")]
TRUONG = [("ten_cua_hang", "Cửa hàng"), ("dia_chi", "Địa chỉ"), ("ngay", "Ngày"), ("gio", "Giờ"),
          ("so_hoa_don", "Số HĐ"), ("tong_tien", "Tổng tiền")]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Đọc hóa đơn từ ảnh")
        self.geometry("1040x680")
        self.minsize(860, 560)
        self.anh, self.vi_tri, self.kq, self._tk_anh = [], 0, None, None
        self.hang_doi = queue.Queue()
        self._giao_dien()
        self.after(100, self._nhan_ket_qua)

    # ------------------------------------------------------------ giao diện
    def _giao_dien(self):
        ttk.Style(self).configure("Treeview", rowheight=26)
        tren = ttk.Frame(self, padding=10)
        tren.pack(fill="x")
        self.nut_chon = ttk.Button(tren, text="Chọn ảnh…", command=self.chon_anh)
        self.nut_chon.pack(side="left")
        self.nut_luu = ttk.Button(tren, text="Lưu JSON…", command=self.luu_json, state="disabled")
        self.nut_luu.pack(side="left", padx=8)
        self.trang_thai = ttk.Label(tren, text="Chọn một hoặc nhiều ảnh của cùng một hóa đơn.")
        self.trang_thai.pack(side="left", padx=8)
        self.thanh_cho = ttk.Progressbar(tren, mode="indeterminate", length=140)

        than = ttk.Frame(self, padding=(10, 0, 10, 10))
        than.pack(fill="both", expand=True)
        than.columnconfigure(0, weight=1, uniform="cot")
        than.columnconfigure(1, weight=1, uniform="cot")
        than.rowconfigure(0, weight=1)

        trai = ttk.LabelFrame(than, text="Ảnh", padding=6)
        trai.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.khung_anh = tk.Label(trai, bg="#2b2b2b", fg="#bbbbbb", text="Chưa có ảnh")
        self.khung_anh.pack(fill="both", expand=True)
        self.khung_anh.bind("<Configure>", lambda e: self._ve_anh())
        dieu_huong = ttk.Frame(trai)
        dieu_huong.pack(fill="x", pady=(6, 0))
        ttk.Button(dieu_huong, text="◀", width=4, command=lambda: self._doi_anh(-1)).pack(side="left")
        self.nhan_anh = ttk.Label(dieu_huong, text="", anchor="center")
        self.nhan_anh.pack(side="left", fill="x", expand=True)
        ttk.Button(dieu_huong, text="▶", width=4, command=lambda: self._doi_anh(1)).pack(side="right")

        phai = ttk.LabelFrame(than, text="Thông tin hóa đơn", padding=10)
        phai.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        phai.columnconfigure(1, weight=1)
        self.o = {}
        for i, (khoa, nhan) in enumerate(TRUONG):
            ttk.Label(phai, text=nhan + ":").grid(row=i, column=0, sticky="nw", pady=3)
            bien = tk.StringVar()
            dam = ("Segoe UI", 11, "bold") if khoa in ("ten_cua_hang", "tong_tien") else ("Segoe UI", 10)
            o = ttk.Entry(phai, textvariable=bien, state="readonly", font=dam)
            o.grid(row=i, column=1, sticky="ew", padx=(8, 0), pady=3)
            self.o[khoa] = bien
        r = len(TRUONG)
        ttk.Label(phai, text="Món hàng:").grid(row=r, column=0, sticky="nw", pady=(8, 3))
        khung_bang = ttk.Frame(phai)
        khung_bang.grid(row=r + 1, column=0, columnspan=2, sticky="nsew")
        phai.rowconfigure(r + 1, weight=1)
        self.bang = ttk.Treeview(khung_bang, columns=("ten", "sl", "tien"), show="headings", height=8)
        for cot, ten, rong, neo in (("ten", "Tên món", 250, "w"), ("sl", "SL", 50, "center"), ("tien", "Thành tiền", 110, "e")):
            self.bang.heading(cot, text=ten)
            self.bang.column(cot, width=rong, anchor=neo, stretch=(cot == "ten"))
        cuon = ttk.Scrollbar(khung_bang, command=self.bang.yview)
        self.bang.configure(yscrollcommand=cuon.set)
        self.bang.pack(side="left", fill="both", expand=True)
        cuon.pack(side="right", fill="y")
        ttk.Label(phai, text="Từ khóa:").grid(row=r + 2, column=0, sticky="nw", pady=(8, 0))
        self.tu_khoa = tk.Message(phai, text="", anchor="w", justify="left", width=380, font=("Segoe UI", 9))
        self.tu_khoa.grid(row=r + 2, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        phai.bind("<Configure>", lambda e: self.tu_khoa.configure(width=max(200, e.width - 110)))

    # ------------------------------------------------------------ ảnh
    def chon_anh(self):
        ds = filedialog.askopenfilenames(title="Chọn ảnh hóa đơn (nhiều ảnh = nhiều góc của CÙNG một bill)",
                                         filetypes=KIEU_ANH)
        if ds:
            self.bat_dau(list(ds))

    def bat_dau(self, ds):
        self.anh, self.vi_tri, self.kq = ds, 0, None
        self._xoa_ket_qua()
        self._ve_anh()
        self.nut_chon.configure(state="disabled")
        self.nut_luu.configure(state="disabled")
        self.trang_thai.configure(text=f"Đang đọc {len(ds)} ảnh bằng Google Lens…")
        self.thanh_cho.pack(side="right")
        self.thanh_cho.start(12)
        threading.Thread(target=self._chay, args=(ds,), daemon=True).start()

    def _doi_anh(self, buoc):
        if self.anh:
            self.vi_tri = (self.vi_tri + buoc) % len(self.anh)
            self._ve_anh()

    def _ve_anh(self):
        if not self.anh:
            return
        duong_dan = self.anh[self.vi_tri]
        try:
            img = ImageOps.exif_transpose(Image.open(duong_dan))
            w, h = max(self.khung_anh.winfo_width() - 8, 100), max(self.khung_anh.winfo_height() - 8, 100)
            img.thumbnail((w, h))
            self._tk_anh = ImageTk.PhotoImage(img)
            self.khung_anh.configure(image=self._tk_anh, text="")
        except Exception as e:
            self.khung_anh.configure(image="", text=f"Không mở được ảnh:\n{e}")
        self.nhan_anh.configure(text=f"{self.vi_tri + 1}/{len(self.anh)}  –  {os.path.basename(duong_dan)}")

    # ------------------------------------------------------------ xử lý (luồng riêng để cửa sổ không treo)
    def _chay(self, ds):
        try:
            from trichxuat import phan_tich
            self.hang_doi.put(("xong", ds, phan_tich(ds)))
        except Exception as e:
            self.hang_doi.put(("loi", ds, e))

    def _nhan_ket_qua(self):
        try:
            loai, ds, du_lieu = self.hang_doi.get_nowait()
        except queue.Empty:
            return self.after(100, self._nhan_ket_qua)
        self.thanh_cho.stop()
        self.thanh_cho.pack_forget()
        self.nut_chon.configure(state="normal")
        if ds == self.anh:
            if loai == "xong":
                self.kq = du_lieu
                self._hien_ket_qua()
            else:
                self.trang_thai.configure(text="Có lỗi, chưa đọc được hóa đơn.")
                messagebox.showerror("Không đọc được hóa đơn", f"{du_lieu}")
        self.after(100, self._nhan_ket_qua)

    def _xoa_ket_qua(self):
        for b in self.o.values():
            b.set("")
        self.bang.delete(*self.bang.get_children())
        self.tu_khoa.configure(text="")

    def _hien_ket_qua(self):
        kq = self.kq
        self._xoa_ket_qua()
        for khoa, _ in TRUONG:
            self.o[khoa].set(kq.get(khoa) or "(không thấy)")
        for m in kq.get("mon_hang", []):
            self.bang.insert("", "end", values=(m["ten"], m["so_luong"] or "", m["thanh_tien"]))
        self.tu_khoa.configure(text="; ".join(kq.get("tu_khoa", [])))
        if not any(l.strip() for l in kq.get("chu_ocr", [])):
            self.trang_thai.configure(text="Không thấy chữ nào trong ảnh.")
        else:
            self.trang_thai.configure(text=f"Xong ({kq['so_anh']} ảnh, {len(kq.get('mon_hang', []))} món).")
        self.nut_luu.configure(state="normal")

    def luu_json(self):
        if not self.kq:
            return
        goi_y = os.path.splitext(os.path.basename(self.anh[0]))[0] + ".json"
        f = filedialog.asksaveasfilename(title="Lưu kết quả", defaultextension=".json", initialfile=goi_y,
                                         filetypes=[("JSON", "*.json")])
        if f:
            du_lieu = {"anh": [os.path.basename(p) for p in self.anh], **self.kq}
            with open(f, "w", encoding="utf-8") as fp:
                json.dump(du_lieu, fp, ensure_ascii=False, indent=2)
            self.trang_thai.configure(text=f"Đã lưu {os.path.basename(f)}")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    App().mainloop()
