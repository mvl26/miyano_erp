# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Xuất hồ sơ truy vết của mặt hàng TBYT thành một file ZIP (FR-21).

`xuat` kiểm quyền rồi xếp tác vụ nền; tác vụ chạy bằng chính người bấm, lưu ZIP thành tệp riêng tư và
báo qua Notification Log. ZIP không gắn vào Item, Sales Order: gắn thì ai đọc được chứng từ cũng tải
được, và Amend chép nó sang đơn mới. ZIP tự xoá sau 7 ngày.

Gói gồm PDF tóm tắt (mục FR-21 nêu, thêm lịch sử trạng thái), tệp của các lần tra VIMDA, chứng từ pháp
lý đang dùng; theo đơn thì thêm số CBMB của Miyano. Lý do và câu hỏi người duyệt ghi, chứng từ đính ở
cờ tay, NCC trên bản ghi số lưu hành không được in hay đưa vào; nội dung bên trong tệp gốc thì giữ
nguyên, không xét. Chữ trong gói luôn là tiếng Việt, không qua `_()`, như dòng RUO trên bản in.
"""

import hashlib
import io
import os
import tempfile
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from contextlib import closing
from typing import BinaryIO, NamedTuple

import erpnext
import frappe
from frappe import _
from frappe.translate import get_user_lang, print_language
from frappe.utils import (
	add_days,
	cint,
	cstr,
	escape_html,
	format_datetime,
	formatdate,
	get_fullname,
	getdate,
	now_datetime,
	today,
)
from frappe.utils.pdf import get_pdf

from miyano_erp.tbyt.cai_dat import dang_kiem_soat, la_nguoi_duyet
from miyano_erp.tbyt.constants import SCOPE_COMPANY
from miyano_erp.tbyt.folders import slugify
from miyano_erp.tbyt.resolver import get_item_documents
from miyano_erp.tbyt.trang_thai import lam_rieng

LOAI_CHUNG_TU = ("Item", "Sales Order")
VAI_TRO_BAN_HANG = ("Sales User", "Sales Manager")

# Dấu nhận ZIP do tính năng này tạo: `xoa_file_cu` chỉ xoá tệp có dấu trường và thêm một dấu nữa.
DAU_TRUONG = "tbyt_ho_so_truy_vet"  # `attached_to_field` của tệp không gắn chứng từ nào
DAU_TEN = "ho-so-truy-vet-"
DAU_ZIP = b"miyano_erp.tbyt.xuat_ho_so"  # chú thích ghi trong chính file ZIP

SO_NGAY_GIU = 7
TONG_TOI_DA = 200 * 1024 * 1024  # tổng tệp gốc một gói: File của Frappe cần cả ZIP trong bộ nhớ
KHOI_DOC = 1024 * 1024

BANG_BAM = "SHA256SUMS.txt"
THU_MUC_MIYANO = "Miyano"
MAU_PDF = "miyano_erp/tbyt/templates/ho_so_truy_vet.html"
TRONG = "—"


class Tep(NamedTuple):
	ten: str
	duong_dan: str | None  # None: không đưa được vào gói
	ghi_chu: str = ""


# --- Xếp tác vụ ---


@frappe.whitelist(methods=["POST"])
def xuat(doctype: str, name: str) -> str:
	"""Xếp tác vụ đóng gói hồ sơ của một Item hoặc các mặt hàng TBYT trên một Sales Order.

	Trả mã tác vụ. Cùng người, cùng chứng từ thì cùng mã: tác vụ trước chưa xong thì không xếp thêm.
	"""
	kiem_quyen(doctype, name)
	pham_vi(doctype, name)  # đơn không có gì để xuất thì báo ngay
	khoa = "|".join((frappe.session.user, doctype, name))
	job_id = f"tbyt_xuat_ho_so_{hashlib.sha256(khoa.encode()).hexdigest()[:32]}"
	frappe.enqueue(
		"miyano_erp.tbyt.xuat_ho_so.tao_zip",
		queue="long",
		timeout=3600,
		job_id=job_id,
		deduplicate=True,
		doctype=doctype,
		name=name,
	)
	return job_id


@frappe.whitelist()
def duoc_xuat() -> bool:
	"""Form Item, Sales Order có hiện nút xuất cho người đang xem không. `xuat` vẫn kiểm từng chứng từ."""
	return dang_kiem_soat() and _dung_vai()


def _dung_vai() -> bool:
	return la_nguoi_duyet() or bool(set(VAI_TRO_BAN_HANG).intersection(frappe.get_roles()))


def kiem_quyen(doctype: str, name: str) -> None:
	"""Người duyệt, hoặc Bán hàng đọc được đúng chứng từ đó."""
	if doctype not in LOAI_CHUNG_TU:
		frappe.throw(_("Not available for {0}.").format(escape_html(doctype)))
	if not _dung_vai():
		frappe.throw(
			_("Only medical device approvers and sales users can export the traceability dossier."),
			frappe.PermissionError,
		)
	if not frappe.db.exists(doctype, name):
		frappe.throw(_("{0} not found").format(escape_html(name)), frappe.DoesNotExistError)
	if not la_nguoi_duyet():
		frappe.has_permission(doctype, "read", doc=name, throw=True)


def pham_vi(doctype: str, name: str) -> tuple[list[str], str | None]:
	"""(các mã phải xuất, công ty kèm số CBMB). Mặt hàng lặp nhiều dòng trên đơn chỉ có một lần.

	Product Bundle xét theo mã ở dòng đơn, chưa xét các thành phần.
	"""
	if doctype == "Item":
		return [name], None
	tren_don = dict.fromkeys(
		frappe.get_all(
			"Sales Order Item",
			{"parent": name, "parenttype": "Sales Order"},
			pluck="item_code",
			order_by="idx",
		)
	)
	tbyt = set(frappe.get_all("Item", {"name": ["in", list(tren_don)], "la_thiet_bi_y_te": 1}, pluck="name"))
	mat_hang = [ma for ma in tren_don if ma in tbyt]
	if not mat_hang:
		frappe.throw(_("Sales Order {0} has no medical device items.").format(escape_html(name)))
	return mat_hang, frappe.db.get_value("Sales Order", name, "company")


# --- Tác vụ nền ---


def tao_zip(doctype: str, name: str) -> None:
	"""Đóng gói, lưu thành tệp của người bấm rồi báo người đó. Hỏng thì cũng báo, không để người đó chờ mãi."""
	nguoi = frappe.session.user
	with print_language(get_user_lang(nguoi)):
		try:
			# Quyền có thể vừa bị rút trong lúc tác vụ chờ.
			kiem_quyen(doctype, name)
			mat_hang, company = pham_vi(doctype, name)
			tep = luu_zip(name, dong_goi(mat_hang, company=company))
		except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
			raise  # Frappe tự chạy lại tác vụ
		except Exception as loi:
			frappe.db.rollback()
			frappe.clear_messages()
			if isinstance(loi, frappe.ValidationError | frappe.PermissionError):
				ly_do = cstr(loi)  # câu của `frappe.throw`, đã escape
			else:
				frappe.log_error(title=f"TBYT: không xuất được hồ sơ truy vết của {name}"[:140])
				ly_do = _("An unexpected error occurred. Please contact the system administrator.")
			_bao(
				doctype,
				name,
				_("Could not export the traceability dossier of {0}: {1}").format(escape_html(name), ly_do),
			)
			return
		_bao(
			doctype,
			name,
			_(
				"The traceability dossier of {0} is ready. Click to download. It is deleted after {1} days."
			).format(escape_html(name), SO_NGAY_GIU),
			link=f"{tep.file_url}?fid={tep.name}",
		)


def luu_zip(name: str, noi_dung: bytes):
	"""Tệp riêng tư không gắn chứng từ nào: Frappe chỉ cho chủ tệp (người đang chạy) tải."""
	# Phần ngẫu nhiên: không ai đoán được đường dẫn để gắn tệp này vào chứng từ của mình.
	duoi = f"{now_datetime():%Y%m%d-%H%M%S}-{frappe.generate_hash(length=10)}"
	tep = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{DAU_TEN}{_cat(slugify(name), 80)}-{duoi}.zip",
			"attached_to_field": DAU_TRUONG,
			"is_private": 1,
			"content": noi_dung,
		}
	)
	# Giới hạn dung lượng của site là cho tệp người dùng tải lên; gói này có `TONG_TOI_DA`. Frappe v15
	# không có cờ bỏ qua giới hạn đó.
	tep.check_max_file_size = lambda: len(noi_dung)
	return tep.insert(ignore_permissions=True)


def _bao(doctype: str, name: str, noi_dung: str, link: str | None = None) -> None:
	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"for_user": frappe.session.user,
			"type": "Alert",
			"subject": noi_dung,
			"document_type": doctype,
			"document_name": name,
			"link": link,
		}
	).insert(ignore_permissions=True)


# --- Xoá gói cũ ---


def xoa_file_cu(ngay=None) -> int:
	"""Xoá các ZIP tạo trước `ngay` (mặc định hôm nay) quá 7 ngày; trả số tệp đã xoá.

	ZIP đã được gắn vào một chứng từ thì để lại: có người đang dùng nó ở đó.
	Tệp nào hỏng thì có Error Log, các tệp khác vẫn xoá.
	"""
	cu = frappe.get_all(
		"File",
		{
			"attached_to_field": DAU_TRUONG,
			"attached_to_name": ["is", "not set"],
			"is_folder": 0,
			"creation": ["<", add_days(getdate(ngay or today()), -SO_NGAY_GIU)],
		},
		pluck="name",
	)
	da_xoa = []
	for ten in cu:
		lam_rieng(f"TBYT: không xoá được gói hồ sơ truy vết {ten}", _xoa_neu_dung, ten, da_xoa)
	return len(da_xoa)


def _xoa_neu_dung(ten: str, da_xoa: list[str]) -> None:
	if _la_goi_cua_tinh_nang(frappe.get_doc("File", ten)):
		frappe.delete_doc("File", ten, ignore_permissions=True)
		da_xoa.append(ten)


def _la_goi_cua_tinh_nang(tep) -> bool:
	"""Tên trường đính kèm thì người dùng tự gửi lên được, nên còn phải xem chú thích trong file ZIP.

	Tệp đã mất trên đĩa thì xét tên: khi đó chỉ còn bản ghi trỏ vào chỗ trống.
	"""
	try:
		with zipfile.ZipFile(tep.get_full_path()) as goi:
			return goi.comment == DAU_ZIP
	except FileNotFoundError:
		return cstr(tep.file_name).startswith(DAU_TEN)
	except (OSError, zipfile.BadZipFile):
		return False


# --- Đóng gói ---


class Goi:
	"""File ZIP đang ghi: đặt tên không trùng, không thoát thư mục, và nhớ mã băm từng tệp.

	Ghi ra tệp tạm trên đĩa để bộ nhớ chỉ phải giữ ZIP một lần, lúc đọc ra ở `dong`.
	"""

	def __init__(self):
		self._dem = tempfile.TemporaryFile()
		self._zip = zipfile.ZipFile(self._dem, "w", zipfile.ZIP_DEFLATED)
		self._zip.comment = DAU_ZIP
		self._luc = now_datetime().timetuple()[:6]
		self._da_dung = defaultdict(set, {"": {BANG_BAM.casefold(), THU_MUC_MIYANO.casefold()}})
		self._bam = []
		self._ghi_chu = []

	def dat_ten(self, thu_muc: str, ten: str) -> str:
		"""Đường dẫn chưa dùng trong `thu_muc` ("" là gốc). So không phân biệt hoa thường, như Windows."""
		than, duoi = os.path.splitext(slugify(ten).strip("-."))
		than, duoi = _cat(than, 100) or "tep", _cat(duoi, 20)
		moi, lan = than + duoi, 1
		while moi.casefold() in self._da_dung[thu_muc]:
			lan += 1
			moi = f"{than}-{lan}{duoi}"
		self._da_dung[thu_muc].add(moi.casefold())
		return f"{thu_muc}/{moi}" if thu_muc else moi

	def ghi(self, thu_muc: str, ten: str, nguon: BinaryIO) -> None:
		duong_dan = self.dat_ten(thu_muc, ten)
		bam = hashlib.sha256()
		with self._zip.open(self._muc(duong_dan), "w") as dich:
			while khoi := nguon.read(KHOI_DOC):
				bam.update(khoi)
				dich.write(khoi)
		self._bam.append(f"{bam.hexdigest()}  {duong_dan}")

	def ghi_tep(self, thu_muc: str, tep: Tep) -> None:
		ghi_chu = tep.ghi_chu
		if tep.duong_dan:
			try:
				with open(tep.duong_dan, "rb") as nguon:
					return self.ghi(thu_muc, tep.ten, nguon)
			except FileNotFoundError:
				ghi_chu = "không còn trên máy chủ"
		# Dòng bắt đầu bằng "#" thì `sha256sum -c` bỏ qua. Gộp khoảng trắng: tên có xuống dòng không
		# được tạo ra một dòng mã băm giả.
		self._ghi_chu.append(" ".join(f"# THIẾU {thu_muc}/ {tep.ten} ({ghi_chu})".split()))

	def dong(self) -> bytes:
		self._zip.writestr(self._muc(BANG_BAM), "\n".join([*self._bam, *self._ghi_chu, ""]))
		self._zip.close()
		self._dem.seek(0)
		return self._dem.read()

	def close(self) -> None:
		self._zip.close()
		self._dem.close()

	def _muc(self, duong_dan: str) -> zipfile.ZipInfo:
		muc = zipfile.ZipInfo(duong_dan, self._luc)
		muc.compress_type = zipfile.ZIP_DEFLATED
		muc.external_attr = 0o644 << 16
		return muc


def dong_goi(mat_hang: list[str], *, company: str | None = None) -> bytes:
	"""ZIP hồ sơ của `mat_hang`, thêm thư mục Miyano khi có `company`. Không kiểm quyền: người gọi lo."""
	tep_theo_ma = {ma: _tep_goc(ma, company) for ma in dict.fromkeys(mat_hang)}
	cong_ty = _cong_ty(company) if company else None
	_kiem_dung_luong([*tep_theo_ma.values(), cong_ty.tep if cong_ty else []])

	with closing(Goi()) as goi:
		for ma, cac_tep in tep_theo_ma.items():
			thu_muc = goi.dat_ten("", ma)
			goi.ghi(thu_muc, "tom_tat.pdf", io.BytesIO(_tom_tat(ma)))
			for tep in cac_tep:
				goi.ghi_tep(thu_muc, tep)
		if cong_ty:
			goi.ghi(THU_MUC_MIYANO, "so_cbmb.txt", io.BytesIO(cong_ty.noi_dung.encode()))
			for tep in cong_ty.tep:
				goi.ghi_tep(THU_MUC_MIYANO, tep)
		return goi.dong()


def _cat(chu: str, so_byte: int) -> str:
	return chu.encode()[:so_byte].decode(errors="ignore")


def _kiem_dung_luong(cac_nhom: Iterable[list[Tep]]) -> None:
	tong = sum(
		os.path.getsize(tep.duong_dan)
		for nhom in cac_nhom
		for tep in nhom
		if tep.duong_dan and os.path.exists(tep.duong_dan)
	)
	if tong > TONG_TOI_DA:
		frappe.throw(
			_(
				"The original files total {0} MB, over the limit of {1} MB. Please export item by item."
			).format(-(-tong // 1048576), TONG_TOI_DA // 1048576)
		)


# --- Tệp gốc ---


def _tep_goc(item_code: str, company: str | None) -> list[Tep]:
	"""Tệp của mọi lần tra VIMDA và chứng từ pháp lý đang dùng; mỗi tệp một lần."""
	nguon = [
		("TBYT VIMDA Check", dong.name, dong.tep)
		for dong in frappe.get_all(
			"TBYT VIMDA Check",
			{"mat_hang": item_code, "tep": ["is", "set"]},
			["name", "tep"],
			order_by="thoi_diem, creation",
		)
	]
	# `get_item_documents` lấy chứng từ cấp công ty của công ty mặc định.
	khac_cong_ty = company and company != erpnext.get_default_company()
	nguon += [
		("TBYT Regulatory Document", dong["document"], dong["file"])
		for dong in get_item_documents(item_code)
		if dong["file"] and not (khac_cong_ty and dong["scope_level"] == SCOPE_COMPANY)
	]
	theo_url = {}
	for doctype, name, url in nguon:
		tep = _doc_tep(doctype, name, url)
		if url not in theo_url or (tep.duong_dan and not theo_url[url].duong_dan):
			theo_url[url] = tep
	return list(theo_url.values())


def _doc_tep(doctype: str, name: str, url: str) -> Tep:
	"""Tệp `url` đính ở bản ghi (`doctype`, `name`).

	Chỉ nhận khi có File gắn với đúng bản ghi đó. Gõ đường dẫn tệp riêng đã gắn ở chứng từ khác vào ô
	đính kèm thì Frappe v16 không tạo File cho người không đọc được tệp; frappe 15.120.1 chưa kiểm quyền
	đó nên vẫn tạo, và tệp lọt qua đây. Cũng không chặn được tệp chưa gắn vào đâu: app `assetcore` tự gắn
	loại này mà không xét quyền. Không mở URL ngoài.
	"""
	if url.startswith(("http://", "https://")):
		return Tep(url, None, "liên kết ngoài, không tải")
	ten = frappe.db.get_value(
		"File", {"file_url": url, "attached_to_doctype": doctype, "attached_to_name": name}
	)
	if not ten:
		return Tep(url.rsplit("/", 1)[-1], None, "tệp không gắn với chứng từ")
	tep = frappe.get_doc("File", ten)
	ten_goc = tep.file_name or url.rsplit("/", 1)[-1]
	try:
		tep.validate_file_path()
		return Tep(ten_goc, tep.get_full_path())
	except frappe.ValidationError:
		frappe.clear_last_message()
		return Tep(ten_goc, None, "đường dẫn không hợp lệ")


class CongTy(NamedTuple):
	noi_dung: str
	tep: list[Tep]


def _cong_ty(company: str) -> CongTy:
	dong = frappe.db.get_value(
		"Company", company, ["company_name", "tbyt_so_cbmb", "tbyt_ngay_cbmb", "tbyt_tep_cbmb"], as_dict=True
	)
	noi_dung = (
		f"Công ty: {dong.company_name}\r\n"
		f"Số công bố đủ điều kiện mua bán (CBMB): {dong.tbyt_so_cbmb or 'chưa khai'}\r\n"
		f"Ngày công bố: {_ngay(dong.tbyt_ngay_cbmb)}\r\n"
	)
	return CongTy(noi_dung, [_doc_tep("Company", company, dong.tbyt_tep_cbmb)] if dong.tbyt_tep_cbmb else [])


# --- PDF tóm tắt ---


def _tom_tat(item_code: str) -> bytes:
	item = frappe.db.get_value(
		"Item",
		item_code,
		[
			"item_name",
			"item_group",
			"stock_uom",
			"tbyt_model",
			"tbyt_co_so_san_xuat",
			"tbyt_trang_thai",
			"tbyt_can_duyet_lai",
			"tbyt_ngay_tra",
			"tbyt_nhom",
			"tbyt_may_chu",
			"tbyt_ruo",
			"tbyt_hang_hoa_thong_thuong",
			"so_luu_hanh",
		],
		as_dict=True,
	)
	html = frappe.render_template(
		MAU_PDF,
		{
			"ma": item_code,
			"luc_xuat": _gio(now_datetime()),
			"nguoi_xuat": _nguoi(frappe.session.user),
			"thong_tin": [_phan_mat_hang(item_code, item), _phan_so_luu_hanh(item.so_luu_hanh)],
			"lich_su": [
				_phan_phan_loai(item_code),
				_phan_tra(item_code),
				_phan_co_tay(item_code),
				_phan_trang_thai(item_code),
			],
		},
		is_path=True,
	)
	return get_pdf(html, {"page-size": "A4", "orientation": "Landscape"})


def _phan_mat_hang(item_code: str, item: dict) -> dict:
	return {
		"tieu_de": "Thông tin mặt hàng",
		"dong": [
			("Mã hàng", item_code),
			("Tên hàng", _chu(item.item_name)),
			("Nhóm hàng", _chu(item.item_group)),
			("Đơn vị tính", _chu(item.stock_uom)),
			("Model", _chu(item.tbyt_model)),
			("Cơ sở sản xuất", _chu(item.tbyt_co_so_san_xuat)),
			("Trạng thái kiểm soát", _chu(item.tbyt_trang_thai)),
			("Cần duyệt lại", _co_khong(item.tbyt_can_duyet_lai)),
			("Ngày tra gần nhất", _ngay(item.tbyt_ngay_tra)),
			("Nhóm TBYT", _chu(item.tbyt_nhom)),
			("Máy chủ", _chu(item.tbyt_may_chu)),
			("Chỉ dùng cho nghiên cứu (RUO)", _co_khong(item.tbyt_ruo)),
			("Mua bán như hàng hóa thông thường", _co_khong(item.tbyt_hang_hoa_thong_thuong)),
		],
	}


def _phan_so_luu_hanh(ten: str | None) -> dict:
	so = ten and frappe.db.get_value(
		"TBYT Marketing Authorization",
		ten,
		[
			"so_luu_hanh",
			"loai_hinh",
			"phan_loai",
			"chu_so_huu",
			"chu_so_huu_so",
			"trang_thai",
			"ngay_cap",
			"khong_thoi_han",
			"ngay_het_han",
		],
		as_dict=True,
	)
	dong = so and [
		("Số lưu hành", _chu(so.so_luu_hanh)),
		("Loại hình", _chu(so.loai_hinh)),
		("Loại TBYT", _chu(so.phan_loai)),
		("Chủ sở hữu thiết bị", _chu(so.chu_so_huu)),
		("Chủ sở hữu số", _chu(so.chu_so_huu_so)),
		("Trạng thái", _chu(so.trang_thai)),
		("Ngày cấp", _ngay(so.ngay_cap)),
		("Ngày hết hạn", "Không thời hạn" if cint(so.khong_thoi_han) else _ngay(so.ngay_het_han)),
	]
	return {"tieu_de": "Số lưu hành", "dong": dong or []}


def _phan_phan_loai(item_code: str) -> dict:
	return {
		"tieu_de": "Lịch sử phân loại",
		"cot": ("Thời điểm", "Người thực hiện", "Người tạo chọn", "Kết luận", "Nhóm", "Loại", "Máy chủ"),
		"dong": [
			(
				_gio(d.thoi_diem),
				_nguoi_phan_loai(d),
				*map(_chu, (d.lua_chon, d.ket_luan, d.nhom, d.loai, d.may_chu)),
			)
			for d in _lich_su(
				"TBYT Classification",
				item_code,
				[
					"thoi_diem",
					"nguoi",
					"lua_chon",
					"ket_luan",
					"nhom",
					"loai",
					"may_chu",
					"nguon",
					"nguoi_nhap",
				],
			)
		],
	}


def _nguoi_phan_loai(d: dict) -> str:
	"""Quyết định nhập từ bảng tính: người đọc phải biết tên người duyệt là do tệp ghi."""
	if not d.nguon:
		return _nguoi(d.nguoi)
	return f"{_nguoi(d.nguoi)} (nhập từ bản {d.nguon} bởi {_nguoi(d.nguoi_nhap)})"


def _phan_tra(item_code: str) -> dict:
	cac_lan = _lich_su(
		"TBYT VIMDA Check",
		item_code,
		[
			"thoi_diem",
			"so_luu_hanh",
			"ket_luan",
			"trang_thai_vimda",
			"ma_ho_so",
			"url",
			"quyet_dinh",
			"nguoi_duyet",
			"thoi_diem_duyet",
		],
	)
	so = dict(
		frappe.get_all(
			"TBYT Marketing Authorization",
			{"name": ["in", list({d.so_luu_hanh for d in cac_lan if d.so_luu_hanh})]},
			["name", "so_luu_hanh"],
			as_list=True,
		)
	)
	return {
		"tieu_de": "Lịch sử tra VIMDA",
		"cot": (
			"Thời điểm",
			"Số lưu hành",
			"Kết luận",
			"Trạng thái trên VIMDA",
			"Mã hồ sơ",
			"Đường dẫn",
			"Quyết định",
			"Người duyệt",
			"Thời điểm duyệt",
		),
		"dong": [
			(
				_gio(d.thoi_diem),
				_chu(so.get(d.so_luu_hanh)),
				*map(_chu, (d.ket_luan, d.trang_thai_vimda, d.ma_ho_so, d.url, d.quyet_dinh)),
				_nguoi(d.nguoi_duyet),
				_gio(d.thoi_diem_duyet),
			)
			for d in cac_lan
		],
	}


def _phan_co_tay(item_code: str) -> dict:
	return {
		"tieu_de": "Cờ tay",
		"cot": ("Thời điểm", "Người đặt", "Cờ", "Hành động", "Trường hợp", "Ngày hết hạn"),
		"dong": [
			(
				_gio(d.thoi_diem),
				_nguoi(d.nguoi),
				*map(_chu, (d.co, d.hanh_dong, d.truong_hop)),
				_ngay(d.ngay_het_han),
			)
			for d in _lich_su(
				"TBYT Manual Flag",
				item_code,
				["thoi_diem", "nguoi", "co", "hanh_dong", "truong_hop", "ngay_het_han"],
			)
		],
	}


def _phan_trang_thai(item_code: str) -> dict:
	return {
		"tieu_de": "Lịch sử trạng thái",
		"cot": ("Thời điểm", "Từ", "Đến", "Mã chuyển", "Người hoặc tác vụ"),
		"dong": [
			(_gio(d.thoi_diem), *map(_chu, (d.tu, d.den, d.ma_chuyen)), d.tac_vu or _nguoi(d.nguoi))
			for d in _lich_su(
				"TBYT Status Log", item_code, ["thoi_diem", "tu", "den", "ma_chuyen", "nguoi", "tac_vu"]
			)
		],
	}


def _lich_su(doctype: str, item_code: str, cac_truong: list[str]) -> list[dict]:
	return frappe.get_all(
		doctype, {"mat_hang": item_code}, cac_truong, order_by="thoi_diem asc, creation asc"
	)


def _chu(gia_tri) -> str:
	return cstr(gia_tri).strip() or TRONG


def _co_khong(gia_tri) -> str:
	return "Có" if cint(gia_tri) else "Không"


def _ngay(gia_tri) -> str:
	return formatdate(gia_tri, "dd/MM/yyyy") if gia_tri else TRONG


def _gio(gia_tri) -> str:
	return format_datetime(gia_tri, "dd/MM/yyyy HH:mm") if gia_tri else TRONG


def _nguoi(user: str | None) -> str:
	return get_fullname(user) if user else TRONG
