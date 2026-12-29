# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc chữ của một tệp trong tiến trình riêng: `python doc_tep_rieng.py <số giây> < tệp > kết quả JSON`.

Chỉ `doc_chu.doc_tep` gọi. Chạy riêng vì PDFium và Tesseract là mã C: tệp hỏng làm sập thì chỉ mất lần
đọc đó, không mất tác vụ đang ghi. Không import frappe hay phần khác của app, để khởi động nhanh.

Trang có lớp chữ thì lấy lớp chữ; trang ảnh thì nhận dạng chữ (OCR) nếu máy có thư viện.
"""

import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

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
		return self.api.GetUTF8Text()


def doc_pdf(noi_dung: bytes, ocr: BoOcr) -> list[str | None]:
	import pypdfium2

	trang = []
	with pypdfium2.PdfDocument(noi_dung) as pdf:
		for i in range(len(pdf)):
			t = pdf[i]
			chu = t.get_textpage().get_text_bounded()
			if len(re.sub(r"\s", "", chu)) < KY_TU_TOI_THIEU:
				rong, cao = t.get_size()
				ti_le = min(DPI / 72, (TOI_DA_DIEM_ANH / max(rong * cao, 1)) ** 0.5)

				def anh(t=t, ti_le=ti_le):
					return t.render(scale=ti_le, grayscale=True).to_pil()

				chu = ocr.doc(anh)
			trang.append(chu)
	return trang


def doc_anh(noi_dung: bytes, ocr: BoOcr) -> list[str | None]:
	from PIL import Image

	anh = Image.open(io.BytesIO(noi_dung))
	if anh.width * anh.height > TOI_DA_DIEM_ANH:
		return [None]
	return [ocr.doc(lambda: anh.convert("L"))]


def doc_office(noi_dung: bytes) -> list[str | None]:
	"""Chữ của .docx, .xlsx: nối các đoạn chữ, không giữ bảng."""
	chu = []
	with zipfile.ZipFile(io.BytesIO(noi_dung)) as goi:
		for muc in goi.infolist():
			if not re.fullmatch(r"word/[^/]+\.xml|xl/(sharedStrings|worksheets/[^/]+)\.xml", muc.filename):
				continue
			if muc.file_size > TOI_DA_XML:
				return [None]
			with goi.open(muc) as f:
				xml = f.read(TOI_DA_XML).decode("utf-8", "replace")
			xml = re.sub(r"</(w:p|si|row)>", "\n", xml)
			chu.append(re.sub(r"<[^>]*>", "", xml))
	return ["\n".join(chu)] if chu else [None]


def doc(noi_dung: bytes, so_giay: float) -> dict:
	ocr = BoOcr(time.monotonic() + so_giay)
	if noi_dung[:1024].find(b"%PDF") >= 0:
		trang = doc_pdf(noi_dung, ocr)
	elif noi_dung.startswith((b"\xff\xd8\xff", b"\x89PNG")):
		trang = doc_anh(noi_dung, ocr)
	elif noi_dung.startswith(b"PK"):
		trang = doc_office(noi_dung)
	else:
		trang = [None]
	chu = "\f".join(t or "" for t in trang)
	return {
		"chu": chu[:TOI_DA_CHU],
		"du": None not in trang and len(chu) <= TOI_DA_CHU,
		"so_trang": len(trang),
		"ocr": ocr.so_trang > 0,
		"thieu_ocr": ocr.thieu,
	}


if __name__ == "__main__":
	ket_qua = doc(sys.stdin.buffer.read(), float(sys.argv[1]))
	sys.stdout.write(json.dumps(ket_qua))
