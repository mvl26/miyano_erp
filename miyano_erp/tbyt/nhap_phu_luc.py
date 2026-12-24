# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập Phụ lục danh mục TBYT của nhà cung cấp và ghép vào mặt hàng (FR-17 điểm 2).

Tệp do nhà cung cấp gửi là dữ liệu không tin cậy: chỉ đọc giá trị ô, có giới hạn kích thước và số dòng.
Số lưu hành gắn vào mặt hàng bằng cách lưu Item, để luật trạng thái (`trang_thai.py`) tự chạy.
"""

import unicodedata
import zipfile
from datetime import date
from html import unescape
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import cstr, escape_html, strip_html_tags
from openpyxl import load_workbook

from miyano_erp.tbyt.constants import (
	AUTH_STATUS_PENDING,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.so_luu_hanh import chuan_hoa_so, co_so, kiem_dinh_dang, loai_theo_so

PHU_LUC = "TBYT Supplier Catalogue"
SO_LUU_HANH = "TBYT Marketing Authorization"
DA_GHEP, CAN_XU_LY, DA_XU_LY = "Đã ghép", "Cần xử lý", "Đã xử lý"
TRANG_THAI_TBYT = (TT_CHO_TRA, TT_CHO_NCC, TT_DU_DIEU_KIEN, TT_TAM_NGUNG)
DIEM_LUU = "tbyt_ghep_dong"

# (trường, đầu của tên cột trong mẫu tài liệu 03, tên cột để báo thiếu)
COT = (
	("stt", "stt", "STT"),
	("ten", "tên thiết bị", "Tên thiết bị y tế"),
	("model", "chủng loại", "Chủng loại / model"),
	("ma_san_pham", "mã sản phẩm", "Mã sản phẩm (REF)"),
	("quy_cach", "quy cách", "Quy cách đóng gói"),
	("chu_so_huu", "chủ sở hữu thiết bị", "Chủ sở hữu thiết bị y tế"),
	("co_so_san_xuat", "cơ sở sản xuất", "Cơ sở sản xuất, nước sản xuất"),
	("loai", "loại", "Loại (A, B, C, D)"),
	("so_luu_hanh", "số lưu hành", "Số lưu hành hoặc số công bố tiêu chuẩn áp dụng"),
	("chu_so_huu_so", "chủ sở hữu số", "Chủ sở hữu số lưu hành"),
)

# Mỗi dòng ghép là một lần lưu Item trong cùng một yêu cầu web, nên không nhận tệp quá dài.
DONG_TOI_DA = 1000
# Chặn tệp nén phình to, và vùng định dạng kéo tới cuối trang tính.
BYTE_GIAI_NEN_TOI_DA = 50 * 1024 * 1024
DONG_QUET_TOI_DA = 20000
COT_QUET_TOI_DA = 50


# --- Đọc tệp ---


def doc_file(noi_dung: bytes) -> list[dict]:
	"""Các dòng kê khai trong tệp Excel `noi_dung`, mỗi dòng là dict theo tên trường của `COT`.

	Dòng tiêu đề tìm theo tên cột, ở trang tính nào cũng được. Dòng chỉ có số thứ tự thì bỏ qua.
	"""
	wb = _mo_tep(noi_dung)
	try:
		thieu_it_nhat = COT
		for ws in wb.worksheets:
			ws.reset_dimensions()  # có tệp ghi sai kích thước trang, đọc theo đó thì mất dòng
			hang = ws.iter_rows(max_col=COT_QUET_TOI_DA)
			for so_dong, o in enumerate(hang, 1):
				vi_tri = _vi_tri_cot(o)
				thieu = tuple(cot for cot in COT if cot[0] not in vi_tri)
				if not thieu:
					return _doc_cac_dong(hang, vi_tri)
				if len(thieu) < len(thieu_it_nhat):
					thieu_it_nhat = thieu
				if so_dong >= 100:
					break
		frappe.throw(
			_("The file is missing these columns: {0}").format("; ".join(cot[2] for cot in thieu_it_nhat))
		)
	finally:
		wb.close()


def _mo_tep(noi_dung: bytes):
	try:
		with zipfile.ZipFile(BytesIO(noi_dung)) as nen:
			qua_lon = sum(tep.file_size for tep in nen.infolist()) > BYTE_GIAI_NEN_TOI_DA
		if not qua_lon:
			return load_workbook(BytesIO(noi_dung), read_only=True, data_only=True)
	except Exception:
		# openpyxl ném đủ loại lỗi với tệp hỏng; với người dùng đều là một việc.
		frappe.throw(_("Cannot read the file. Please upload an Excel file (.xlsx)."))
	frappe.throw(_("The file is too large."))


def _vi_tri_cot(o) -> dict:
	vi_tri = {}
	for thu_tu, gia_tri in enumerate(o):
		ten = " ".join(unicodedata.normalize("NFC", cstr(gia_tri.value)).split()).casefold()
		for truong, dau, _nhan in COT:
			if ten.startswith(dau):
				vi_tri.setdefault(truong, thu_tu)
	return vi_tri


def _doc_cac_dong(hang, vi_tri: dict) -> list[dict]:
	cac_dong = []
	trong_lien_tiep = 0
	for so_dong, o in enumerate(hang, 1):
		dong = {truong: _chuoi(o[vi_tri[truong]]) if vi_tri[truong] < len(o) else "" for truong, *_bo in COT}
		if any(gia_tri for truong, gia_tri in dong.items() if truong != "stt"):
			cac_dong.append(dong)
			trong_lien_tiep = 0
		else:
			trong_lien_tiep += 1
			if trong_lien_tiep >= 1000:
				break
		if len(cac_dong) > DONG_TOI_DA or so_dong > DONG_QUET_TOI_DA:
			frappe.throw(_("The file has more than {0} rows. Please split it.").format(DONG_TOI_DA))
	return cac_dong


def _chuoi(o) -> str:
	"""Giá trị ô dạng chuỗi như người dùng thấy: mã 7001.0 là "7001", ô định dạng "00000" giữ số 0 đầu."""
	gia_tri = o.value
	if gia_tri is None:
		return ""
	if isinstance(gia_tri, float) and gia_tri.is_integer():
		gia_tri = int(gia_tri)
	if type(gia_tri) is int:
		dinh_dang = getattr(o, "number_format", None) or ""
		if dinh_dang and not dinh_dang.strip("0"):
			return str(gia_tri).zfill(len(dinh_dang))
	if isinstance(gia_tri, date):
		return gia_tri.isoformat()
	return str(gia_tri).strip()


def _noi_dung_tep(url: str) -> bytes:
	"""Nội dung tệp đã tải lên, chỉ khi người đang chạy được đọc nó."""
	cac_tep = []
	if url.startswith(("/files/", "/private/files/")):
		cac_tep = frappe.get_all("File", {"file_url": url}, pluck="name")
	if not cac_tep:
		frappe.throw(_("File {0} not found.").format(escape_html(url)))
	for ten in cac_tep:
		tep = frappe.get_doc("File", ten)
		if tep.has_permission("read"):
			noi_dung = tep.get_content()
			return noi_dung.encode() if isinstance(noi_dung, str) else noi_dung
	frappe.throw(_("You do not have permission to read this file."), frappe.PermissionError)


# --- Ghép vào mặt hàng ---


@frappe.whitelist(methods=["POST"])
def ghep(catalogue: str) -> dict:
	"""Ghép từng dòng của phụ lục vào mặt hàng, trả `{"da_ghep": n, "can_xu_ly": n}`.

	Lần đầu đọc các dòng từ tệp. Chạy lại chỉ xét các dòng chưa "Đã ghép", chưa "Đã xử lý".
	"""
	doc = frappe.get_doc(PHU_LUC, catalogue, for_update=True)
	doc.check_permission("write")
	if not doc.dong:
		for dong in doc_file(_noi_dung_tep(doc.tep)):
			doc.append("dong", dong)

	for dong in doc.dong:
		if dong.ket_qua not in (DA_GHEP, DA_XU_LY):
			_ghep_dong(dong, doc.supplier)
	doc.save()

	dem = [dong.ket_qua for dong in doc.dong]
	return {"da_ghep": dem.count(DA_GHEP), "can_xu_ly": dem.count(CAN_XU_LY)}


def _ghep_dong(dong, supplier: str) -> None:
	"""Ghép một dòng. Lỗi của dòng nào chỉ hoàn tác và ghi vào dòng đó."""
	so_thong_bao = len(frappe.local.message_log)
	dong.mat_hang = None
	frappe.db.savepoint(DIEM_LUU)
	try:
		dong.mat_hang = _tim_mat_hang(cstr(dong.ma_san_pham).strip(), supplier)
		dong.ghi_chu = _gan_so(dong, supplier)
		dong.ket_qua = DA_GHEP
	except frappe.QueryDeadlockError:
		raise
	except (frappe.ValidationError, frappe.PermissionError, frappe.DuplicateEntryError) as loi:
		try:
			frappe.db.rollback(save_point=DIEM_LUU)
		except Exception:
			# MariaDB đã huỷ cả giao dịch (khoá bị từ chối), savepoint mất theo: cả lượt hỏng.
			raise loi
		dong.ket_qua = CAN_XU_LY
		dong.ghi_chu = unescape(strip_html_tags(str(loi))) or type(loi).__name__
	finally:
		# Cảnh báo, hộp lỗi của từng lần lưu không bật lên; lý do đã nằm ở dòng.
		del frappe.local.message_log[so_thong_bao:]


def _tim_mat_hang(ma: str, supplier: str) -> str:
	if not ma:
		frappe.throw(_("The row has no product code."))
	theo_hang = frappe.get_all("Item", {"default_manufacturer_part_no": ma}, pluck="name")
	theo_ncc = frappe.get_all(
		"Item Supplier",
		{"parenttype": "Item", "supplier": supplier, "supplier_part_no": ma},
		pluck="parent",
	)
	mat_hang = sorted({*theo_hang, *theo_ncc})
	if not mat_hang:
		frappe.throw(_("No item has product code {0}.").format(escape_html(ma)))
	if len(mat_hang) > 1:
		frappe.throw(
			_("Several items have product code {0}: {1}").format(
				escape_html(ma), escape_html(", ".join(mat_hang))
			)
		)
	return mat_hang[0]


def _gan_so(dong, supplier: str) -> str | None:
	"""Gắn số của dòng vào mặt hàng đã ghép; trả ghi chú cho dòng."""
	item = frappe.get_doc("Item", dong.mat_hang)
	if item.get("tbyt_trang_thai") not in TRANG_THAI_TBYT:
		frappe.throw(
			_("Item {0} is not classified as a medical device (control status: {1}).").format(
				escape_html(item.name), _(item.get("tbyt_trang_thai") or "Chưa phân loại")
			)
		)

	so = chuan_hoa_so(dong.so_luu_hanh)
	if not any(ky_tu.isdigit() for ky_tu in so):
		return _("The row has no marketing authorization number.")
	kiem_dinh_dang(so)

	if co_so(item):
		dang_gan = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, "so_luu_hanh")
		if chuan_hoa_so(dang_gan).casefold() != so.casefold():
			frappe.throw(
				_("Item {0} already has another marketing authorization number: {1}").format(
					escape_html(item.name), escape_html(dang_gan)
				)
			)
		return None

	item.so_luu_hanh = frappe.db.get_value(SO_LUU_HANH, {"so_luu_hanh": so}) or _tao_so(so, dong, supplier)
	item.save()
	return None


def _tao_so(so: str, dong, supplier: str) -> str:
	"""Bản ghi số mới ở "Đang đăng ký", chờ người khác với người chạy tra và duyệt."""
	phan_loai = cstr(dong.loai).strip().upper()
	theo_so = loai_theo_so(so)
	if len(theo_so) == 1:
		phan_loai = theo_so[0]
	if phan_loai not in ("A", "B", "C", "D"):
		frappe.throw(_("The row has no classification A, B, C or D."))

	return (
		frappe.get_doc(
			{
				"doctype": SO_LUU_HANH,
				"so_luu_hanh": so,
				"phan_loai": phan_loai,
				"chu_so_huu": _nha_san_xuat(cstr(dong.chu_so_huu).strip()),
				"chu_so_huu_so": dong.chu_so_huu_so,
				"ncc_cung_cap": supplier,
				"trang_thai": AUTH_STATUS_PENDING,
			}
		)
		.insert()
		.name
	)


def _nha_san_xuat(ten: str) -> str:
	"""Manufacturer có tên ngắn hoặc tên đầy đủ đúng bằng `ten`."""
	if ten:
		theo_ten = frappe.db.get_value("Manufacturer", ten)
		if theo_ten:
			return theo_ten
		theo_ten_day_du = frappe.get_all("Manufacturer", {"full_name": ten}, pluck="name", limit=2)
		if len(theo_ten_day_du) == 1:
			return theo_ten_day_du[0]
	frappe.throw(_("No manufacturer is named {0}.").format(escape_html(ten or "?")))
