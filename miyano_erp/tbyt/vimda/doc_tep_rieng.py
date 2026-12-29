# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc chữ của một tệp trong tiến trình riêng: `python doc_tep_rieng.py <số giây> <chế độ> < tệp > JSON`.

Chỉ `doc_chu` gọi. Chạy riêng vì PDFium và Tesseract là mã C: tệp hỏng làm sập thì chỉ mất lần
đọc đó, không mất tác vụ đang ghi. Không import frappe hay phần khác của app, để khởi động nhanh.

Trang có lớp chữ thì lấy lớp chữ, gần như không tốn gì. Trang ảnh phải nhận dạng chữ (OCR), tốn gần hết
CPU của cả lần tra, nên chỉ OCR tới khi đủ cho việc đang cần: xem `doc`.
"""

import io
import json
import re
import sys
import time
import zipfile
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

CHI_CHU, PHAN_LOAI = "chi_chu", "phan_loai"
TESSDATA = Path(__file__).parent / "tessdata"
NGON_NGU = "eng+vie"
KY_TU_TOI_THIEU = 20  # như `phu_luc.KY_TU_TOI_THIEU`: trang ít chữ hơn là trang ảnh
DPI = 200
TOI_DA_DIEM_ANH = 25_000_000
TOI_DA_TRANG_OCR = 40
TOI_DA_CHU = 400_000
TOI_DA_XML = 50 * 1024 * 1024


class BoOcr:
	"""Tesseract, chỉ mở khi gặp trang ảnh đầu tiên."""

	def __init__(self, het_gio: float):
		self.het_gio = het_gio
		self.thieu = False
		self.so_trang = 0
		self.api = None

	def doc(self, tao_anh) -> str | None:
		"""Chữ của một trang; None khi không đọc: thiếu thư viện, hết giờ hoặc quá số trang."""
		if self.thieu or self.so_trang >= TOI_DA_TRANG_OCR or time.monotonic() > self.het_gio:
			return None
		if not self.api:
			try:
				import tesserocr

				self.api = tesserocr.PyTessBaseAPI(path=str(TESSDATA), lang=NGON_NGU, psm=tesserocr.PSM.AUTO)
			except (ImportError, RuntimeError):
				self.thieu = True
				return None
		self.so_trang += 1
		self.api.SetImage(tao_anh())
		self.api.SetSourceResolution(DPI)
		return self.api.GetUTF8Text().replace("\f", "\n")


class TepPdf:
	def __init__(self, noi_dung: bytes):
		import pypdfium2

		self.pdf = pypdfium2.PdfDocument(noi_dung)

	def lop_chu(self) -> list[str | None]:
		"""Chữ có sẵn của từng trang; None là trang ảnh."""
		cac_trang = []
		for i in range(len(self.pdf)):
			chu = self.pdf[i].get_textpage().get_text_bounded().replace("\f", "\n")
			cac_trang.append(chu if len(re.sub(r"\s", "", chu)) >= KY_TU_TOI_THIEU else None)
		return cac_trang

	def anh(self, i: int):
		trang = self.pdf[i]
		rong, cao = trang.get_size()
		ti_le = min(DPI / 72, (TOI_DA_DIEM_ANH / max(rong * cao, 1)) ** 0.5)
		return trang.render(scale=ti_le, grayscale=True).to_pil()


class TepAnh:
	def __init__(self, noi_dung: bytes):
		from PIL import Image

		self.goc = Image.open(io.BytesIO(noi_dung))
		if self.goc.width * self.goc.height > TOI_DA_DIEM_ANH:
			raise ValueError("ảnh quá lớn")

	def lop_chu(self) -> list[str | None]:
		return [None]

	def anh(self, i: int):
		return self.goc.convert("L")


def doc_office(noi_dung: bytes) -> str:
	"""Chữ của .docx, .xlsx: nối các đoạn chữ, không giữ bảng."""
	chu = []
	with zipfile.ZipFile(io.BytesIO(noi_dung)) as goi:
		for muc in goi.infolist():
			if not re.fullmatch(r"word/[^/]+\.xml|xl/(sharedStrings|worksheets/[^/]+)\.xml", muc.filename):
				continue
			if muc.file_size > TOI_DA_XML:
				raise ValueError("tệp quá lớn")
			with goi.open(muc) as f:
				xml = f.read(TOI_DA_XML).decode("utf-8", "replace")
			xml = re.sub(r"</(w:p|si|row)>", "\n", xml)
			chu.append(re.sub(r"<[^>]*>", "", xml))
	return "\n".join(chu)


def _nhan_dang():
	"""`nhan_dang.py` bên cạnh: tiến trình này không có đường dẫn của app để import."""
	mo_ta = spec_from_file_location("nhan_dang", Path(__file__).with_name("nhan_dang.py"))
	mo_dun = module_from_spec(mo_ta)
	mo_ta.loader.exec_module(mo_dun)
	return mo_dun


def _doc_de_phan_loai(tep, trang: list[str | None], ocr: BoOcr) -> None:
	"""OCR từ trang đầu tới khi biết loại giấy và hạn. Chữ có sẵn đã nói loại thì không OCR."""
	nd = _nhan_dang()

	def chu() -> str:
		return "\f".join(t or "" for t in trang)

	if nd.theo_chu(chu()):
		return
	for i in [i for i, t in enumerate(trang[: nd.SO_TRANG_XEM]) if t is None]:
		trang[i] = ocr.doc(lambda i=i: tep.anh(i))
		if trang[i] is None or (nd.theo_chu(chu()) and nd.ngay_het_han(chu())):
			return


def doc(noi_dung: bytes, so_giay: float, che_do: str) -> dict:
	"""`che_do`: CHI_CHU, PHAN_LOAI, hoặc danh sách trang cần OCR "3,4,5" (đếm từ 0).

	Trả `trang`: chữ từng trang, None là chưa đọc; với danh sách trang thì chỉ gồm các trang đó, đúng thứ tự.
	"""
	ocr = BoOcr(time.monotonic() + so_giay)
	if noi_dung.startswith(b"PK"):
		trang = [doc_office(noi_dung).replace("\f", "\n")]
	else:
		la_pdf = noi_dung[:1024].find(b"%PDF") >= 0
		if not la_pdf and not noi_dung.startswith((b"\xff\xd8\xff", b"\x89PNG")):
			raise ValueError("không biết đọc loại tệp này")
		tep = TepPdf(noi_dung) if la_pdf else TepAnh(noi_dung)
		if che_do in (CHI_CHU, PHAN_LOAI):
			trang = tep.lop_chu()
			if che_do == PHAN_LOAI:
				_doc_de_phan_loai(tep, trang, ocr)
		else:
			trang = [ocr.doc(lambda i=i: tep.anh(i)) for i in map(int, che_do.split(","))]
	return {"trang": trang, "so_ocr": ocr.so_trang, "thieu_ocr": ocr.thieu}


if __name__ == "__main__":
	ket_qua = doc(sys.stdin.buffer.read(), float(sys.argv[1]), sys.argv[2])
	sys.stdout.write(json.dumps(ket_qua))
