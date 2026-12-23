# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chọn tệp cần tải từ một hồ sơ VIMDA, tải tuần tự qua VimdaClient, lưu làm bằng chứng.

Tải: tệp kết quả của MỌI bản (cấp mới và từng lần cập nhật, TC-13), tệp phụ lục của bản mới nhất, và mỗi mã chứng từ
đã biết tối đa `TEP_MOI_MA` tệp. Tệp còn lại (kể cả mã KHAC) chỉ ghi URL, trạng thái "Chưa tải": một hồ sơ có thể
kèm tới 57 tệp, tải hết sẽ chiếm hàng phút mỗi số ở nhịp 2 giây.

Tệp cùng `fileId` đã tải ở Kết quả tra trước thì gắn lại, không tải lại.
"""

from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

from miyano_erp.tbyt.vimda import bang_chung, phu_luc
from miyano_erp.tbyt.vimda.client import LoiVIMDA

TEP_MOI_MA = 2


@dataclass
class Tep:
	ma: str
	document_key: str
	nhan: str
	ten_goc: str
	url: str
	lan: str
	tai: bool
	la_ket_qua: bool = False
	la_phu_luc: bool = False
	# điền sau khi tải
	trang_thai_tai: str = "Chưa tải"
	sha256: str = ""
	kich_thuoc: int = 0
	file: str = ""
	so_trang: int = 0
	la_scan: bool = False
	ghi_chu: str = ""
	khong_luu: bool = False  # tải được nhưng ERP không cho lưu: tải lại cũng vô ích
	pdf: object = field(default=None, repr=False)

	@property
	def file_id(self) -> str:
		return (parse_qs(urlparse(self.url).query).get("fileId") or [""])[0]

	def dong(self) -> dict:
		"""Dòng bảng con TBYT VIMDA Check File."""
		return {
			"ma_chung_tu": self.ma,
			"document_key": self.document_key,
			"nhan_vimda": self.nhan[:500],
			"ten_goc": self.ten_goc[:140],
			"lan_cap_nhat": self.lan,
			"url_nguon": self.url,
			"file_id": self.file_id,
			"trang_thai_tai": self.trang_thai_tai,
			"sha256": self.sha256,
			"kich_thuoc": self.kich_thuoc,
			"file": self.file,
			"so_trang": self.so_trang,
			"la_scan": 1 if self.la_scan else 0,
			"ghi_chu": self.ghi_chu[:500],
		}


def _ten_trong_url(url: str) -> str:
	return urlparse(url).path.rsplit("/", 1)[-1]


def chon_tep(chi_tiet, ban: list, loai_tbyt: str, loai_so: str) -> list:
	ma_kq, key_kq = bang_chung.ma_ket_qua(loai_tbyt, loai_so)
	ds, da_co = [], set()

	def them(t: Tep):
		khoa = t.file_id or t.url
		if not t.url or khoa in da_co:
			return
		da_co.add(khoa)
		ds.append(t)

	for b in ban:
		if b.url_tep:
			them(
				Tep(
					ma_kq,
					key_kq,
					"Thông tin công bố",
					_ten_trong_url(b.url_tep),
					b.url_tep,
					b.lan,
					True,
					la_ket_qua=True,
				)
			)
	lan_moi = ban[-1].lan if ban else ""
	for t in chi_tiet.tep_ket_qua:
		them(Tep(ma_kq, key_kq, t.nhan, t.ten, t.url, lan_moi, True, la_ket_qua=True))
	for t in chi_tiet.tep_phu_luc:
		them(
			Tep(
				bang_chung.MA_PHU_LUC,
				bang_chung.KEY_PHU_LUC,
				t.nhan,
				t.ten,
				t.url,
				lan_moi,
				True,
				la_phu_luc=True,
			)
		)
	dem = {}
	for t in chi_tiet.ho_so_kem_theo:
		ma, key = bang_chung.ma_theo_nhan(t.nhan)
		dem[ma] = dem.get(ma, 0) + 1
		tai = ma != bang_chung.MA_KHAC and dem[ma] <= TEP_MOI_MA
		them(Tep(ma, key, t.nhan, t.ten, t.url, lan_moi, tai))
	return ds


def tai_va_luu(client, ds: list, ten_check: str, so_chuan: str, da_tai: dict, luu=None, gan_lai=None) -> None:
	"""Tải các tệp `tai=True` (tuần tự), lưu File, đọc PDF kết quả/phụ lục. Lỗi một tệp không dừng các tệp khác,
	trừ BiChan (ném lên để dừng lượt).

	`da_tai`: {fileId: (file_url, sha256, kich_thuoc, so_trang, la_scan)} từ các Kết quả tra trước.
	"""
	from miyano_erp.tbyt.vimda.client import BiChan

	luu = luu or bang_chung.luu_tep
	gan_lai = gan_lai or bang_chung.gan_lai_tep
	stt = {}
	for t in ds:
		khoa = (t.ma, t.lan)
		stt[khoa] = stt.get(khoa, 0) + 1
		ten = bang_chung.ten_tep(so_chuan, t.ma, t.lan, stt[khoa], t.ten_goc)
		if not t.tai:
			continue
		cu = da_tai.get(t.file_id) if t.file_id else None
		if cu and not (t.la_ket_qua or t.la_phu_luc):
			t.file, t.sha256, t.kich_thuoc, t.so_trang, t.la_scan = cu
			t.file = gan_lai(t.file, ten, ten_check)
			t.trang_thai_tai, t.ghi_chu = "Đã tải", "gắn lại tệp đã tải ở lần tra trước"
			continue
		try:
			ph = client.tai_tep(t.url)
		except BiChan:
			raise
		except LoiVIMDA as e:
			t.trang_thai_tai, t.ghi_chu = "Lỗi tải", str(e)[:300]
			continue
		t.sha256 = bang_chung.sha256(ph.noi_dung)
		t.kich_thuoc = len(ph.noi_dung)
		if ph.noi_dung[:5] == b"%PDF-":
			try:
				t.pdf = phu_luc.doc_pdf(ph.noi_dung)
				t.so_trang, t.la_scan = t.pdf.so_trang, t.pdf.la_scan
			except Exception as e:  # PDF hỏng: vẫn lưu tệp gốc làm bằng chứng
				t.ghi_chu = f"không đọc được PDF: {type(e).__name__}"
		if cu and cu[1] == t.sha256:
			t.file = gan_lai(cu[0], ten, ten_check)
			t.ghi_chu = (t.ghi_chu + "; " if t.ghi_chu else "") + "cùng nội dung lần tra trước"
		else:
			try:
				t.file = luu(ten, ph.noi_dung, ten_check)
			except Exception as e:
				# ERP từ chối lưu (vd. Frappe chặn PDF có JavaScript): ghi dấu vân tay + URL làm dấu vết, không dùng
				# chữ đọc từ tệp không lưu được làm dòng phụ lục; lỗi một tệp không được làm hỏng cả số.
				t.pdf, t.khong_luu = None, True
				t.trang_thai_tai = "Lỗi tải"
				t.ghi_chu = f"ERP không cho lưu tệp: {type(e).__name__}: {e}"[:300]
				continue
		t.trang_thai_tai = "Đã tải"
