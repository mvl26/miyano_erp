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

from miyano_erp.tbyt.vimda.doc_tep_rieng import NGON_NGU, TESSDATA

THU_VIEN = ("pypdfium2", "tesserocr")
THOI_GIAN_MOT_TEP = 150  # giây dành cho OCR; hết thì trả phần đã đọc
THEM_GIO = 30  # giây: trang đang đọc dở và phần không phải OCR


@dataclass
class ChuTep:
	"""`du`: đã đọc hết tệp. `doc_lai`: chưa đọc hết chỉ vì máy thiếu thư viện hoặc hết giờ chung."""

	chu: str = ""
	du: bool = False
	ocr: bool = False
	doc_lai: bool = False


def thieu_thu_vien() -> list[str]:
	"""Những gì máy này còn thiếu để đọc tệp scan."""
	thieu = [ten for ten in THU_VIEN if not find_spec(ten)]
	return thieu + [
		f"{ma}.traineddata"
		for ma in NGON_NGU.split("+")
		if not (Path(TESSDATA) / f"{ma}.traineddata").is_file()
	]


def doc_tep(noi_dung: bytes, so_giay: float = THOI_GIAN_MOT_TEP) -> ChuTep:
	"""Chữ của tệp. Tệp hỏng, lạ hoặc quá lâu thì `du` là False, không ném lỗi."""
	if so_giay <= 0:
		return ChuTep(doc_lai=True)
	try:
		kq = subprocess.run(
			[sys.executable, "-I", str(Path(__file__).with_name("doc_tep_rieng.py")), str(so_giay)],
			input=noi_dung,
			capture_output=True,
			timeout=so_giay + THEM_GIO,
			env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # một nhân mỗi tệp: máy còn phục vụ người dùng
			check=True,
		)
		ra = json.loads(kq.stdout)
	except (subprocess.SubprocessError, OSError, ValueError):
		return ChuTep(doc_lai=bool(thieu_thu_vien()))
	chu = ra["chu"] if ra["chu"].strip() else ""
	return ChuTep(chu, ra["du"] and bool(chu), ra["ocr"], ra["thieu_ocr"])
