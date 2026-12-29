# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc chữ của một tệp tải từ VIMDA, kể cả bản scan. Chạy trên máy chủ, không gọi dịch vụ ngoài.

Thư viện (`pypdfium2`, `tesserocr`) khai trong `pyproject.toml`, dữ liệu tiếng Anh và tiếng Việt ở
`tessdata/`. Thiếu thư viện thì mọi việc khác vẫn chạy: tệp scan coi như chưa đọc, `thieu_thu_vien`
cho biết thiếu gì, và lần tra sau khi đã cài sẽ đọc lại.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from miyano_erp.tbyt.vimda.doc_tep_rieng import CHI_CHU, NGON_NGU, PHAN_LOAI, TESSDATA, TOI_DA_CHU

THU_VIEN = ("pypdfium2", "tesserocr")
THOI_GIAN_MOT_TEP = 150  # giây dành cho OCR; hết thì trả phần đã đọc
THEM_GIO = 30  # giây: trang đang đọc dở và phần không phải OCR


@dataclass
class ChuTep:
	"""Các trang trong `chu` cách nhau bằng "\\f"; trang trong `chua_doc` (đếm từ 0) để trống.

	`du`: đã đọc hết tệp. `doc_lai`: chưa đọc được chỉ vì máy thiếu thư viện hoặc hết giờ chung.
	"""

	chu: str = ""
	du: bool = False
	ocr: bool = False
	doc_lai: bool = False
	so_trang: int = 0
	chua_doc: tuple[int, ...] = ()


def thieu_thu_vien() -> list[str]:
	"""Những gì máy này còn thiếu để đọc tệp scan."""
	thieu = [ten for ten in THU_VIEN if not find_spec(ten)]
	return thieu + [
		f"{ma}.traineddata"
		for ma in NGON_NGU.split("+")
		if not (Path(TESSDATA) / f"{ma}.traineddata").is_file()
	]


def doc_tep(noi_dung: bytes, so_giay: float = THOI_GIAN_MOT_TEP, che_do: str = PHAN_LOAI) -> ChuTep:
	"""Chữ của tệp, đủ để biết là giấy gì; CHI_CHU thì chỉ lấy chữ có sẵn, không OCR.

	Tệp hỏng, lạ hoặc quá lâu thì `du` là False, không ném lỗi.
	"""
	if so_giay <= 0:
		return ChuTep(doc_lai=True)
	ra = _chay(noi_dung, so_giay, che_do)
	if not ra:
		return ChuTep(doc_lai=bool(thieu_thu_vien()))
	chu, du, chua_doc = ghep(ra["trang"])
	return ChuTep(chu, du, ra["so_ocr"] > 0, ra["thieu_ocr"], len(ra["trang"]), chua_doc)


def doc_trang_scan(noi_dung: bytes, cac_trang: list[int], so_giay: float) -> dict[int, str]:
	"""{trang: chữ} của các trang OCR được trong `cac_trang`. Rỗng khi không đọc thêm được gì."""
	ra = _chay(noi_dung, so_giay, ",".join(map(str, cac_trang))) if cac_trang and so_giay > 0 else None
	return {i: chu for i, chu in zip(cac_trang, ra["trang"], strict=True) if chu is not None} if ra else {}


def ghep(cac_trang: list[str | None]) -> tuple[str, bool, tuple[int, ...]]:
	"""(chữ cả tệp, đã đọc hết chưa, các trang chưa đọc)."""
	chua_doc = tuple(i for i, t in enumerate(cac_trang) if t is None)
	chu = "\f".join(t or "" for t in cac_trang)
	co_chu = bool(chu.strip())
	return (
		chu[:TOI_DA_CHU] if co_chu or chua_doc else "",
		co_chu and not chua_doc and len(chu) <= TOI_DA_CHU,
		chua_doc,
	)


def _chay(noi_dung: bytes, so_giay: float, che_do: str) -> dict | None:
	try:
		kq = subprocess.run(
			[sys.executable, "-I", str(Path(__file__).with_name("doc_tep_rieng.py")), str(so_giay), che_do],
			input=noi_dung,
			capture_output=True,
			timeout=so_giay + THEM_GIO,
			env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # một nhân mỗi tệp: máy còn phục vụ người dùng
			check=True,
		)
		return json.loads(kq.stdout)
	except (subprocess.SubprocessError, OSError, ValueError):
		return None
