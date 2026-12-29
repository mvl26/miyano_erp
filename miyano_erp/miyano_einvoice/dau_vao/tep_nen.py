# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc hóa đơn trong file ZIP đính kèm thư.

Chỉ đọc vào bộ nhớ, không giải nén ra đĩa, nên tên file độc hại trong ZIP không ghi đè được gì. File đến
từ email của người ngoài: số file và dung lượng đọc ra đều có hạn (bom ZIP), và một file hỏng không làm mất
các file còn lại. ZIP có mật khẩu, RAR, 7z không đọc được; thư đó vẫn nằm trong email 07:30 để kế toán tải
tay.
"""

import zipfile
import zlib
from io import BytesIO

from miyano_erp.miyano_einvoice.dau_vao.doc_xml import CO_TOI_DA

SO_TEP_TOI_DA = 200
TONG_TOI_DA = 5 * CO_TOI_DA
DUOI_DOC = (".xml", ".pdf")
# Hai kiểu nén mà mọi phần mềm hóa đơn dùng. LZMA, BZIP2, ZSTD: mỗi kiểu có lỗi riêng khi dữ liệu hỏng, và LZMA
# cho người gửi tự chọn lượng bộ nhớ dùng để giải nén.
KIEU_NEN = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
_LOI_DOC = (zipfile.BadZipFile, zlib.error, EOFError, OSError, ValueError, RuntimeError)


def doc_zip(noi_dung):
	"""[(tên file, nội dung)] của các file XML, PDF trong ZIP; rỗng nếu không đọc được."""
	try:
		with zipfile.ZipFile(BytesIO(noi_dung or b"")) as nen:
			return list(_cac_tep(nen))
	except _LOI_DOC:
		return []


def _cac_tep(nen):
	con_lai = TONG_TOI_DA
	for muc in nen.infolist()[:SO_TEP_TOI_DA]:
		ten = muc.filename.replace("\\", "/").rsplit("/", 1)[-1]
		# "._x.xml" là file phụ macOS tự thêm; cờ 0x1 là file có mật khẩu.
		if not ten.lower().endswith(DUOI_DOC) or ten.startswith("._"):
			continue
		if muc.flag_bits & 0x1 or muc.compress_type not in KIEU_NEN:
			continue
		# Không tin dung lượng ghi trong ZIP: đọc tối đa hơn hạn một byte để biết là quá hạn.
		han = min(CO_TOI_DA, con_lai)
		try:
			with nen.open(muc) as f:
				doc_ra = f.read(han + 1)
		except _LOI_DOC:
			continue
		if len(doc_ra) > han:
			continue
		con_lai -= len(doc_ra)
		yield ten, doc_ra
