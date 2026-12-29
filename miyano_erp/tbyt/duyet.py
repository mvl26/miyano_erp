# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Việc của người duyệt TBYT, gọi từ Hàng chờ duyệt TBYT và form Item.

Mọi API ở đây gọi `kiem_nguoi_duyet` đầu tiên: `trang_thai.chuyen` không kiểm quyền.
"""

import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, escape_html, formatdate, getdate, now_datetime

from miyano_erp.tbyt import cau_ly_do
from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet
from miyano_erp.tbyt.co_mua_ban import khoa_so_cua
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_VALID,
	CAC_KET_LUAN_PHAN_LOAI,
	CAC_NHOM,
	CAC_NHOM_NHAP_HANG,
	CAC_TRANG_THAI,
	DEVICE_CLASSES,
	KET_LUAN_DUYET_DUOC,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHOP,
	NHOM_PHU_KIEN,
	NHOM_RUO,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
	QD_DONG_Y,
	QD_KHONG_DONG_Y,
	QD_TU_DONG,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doi_chieu import TAC_VU_TRA, con_hieu_luc_tren_vimda
from miyano_erp.tbyt.phien import PhienKhacVuaDoi
from miyano_erp.tbyt.phien import bao_phien_khac_vua_doi as _bao_phien_khac_vua_doi
from miyano_erp.tbyt.so_luu_hanh import loai_theo_so
from miyano_erp.tbyt.trang_thai import (
	NHOM_NHAP_HANG,
	chuyen,
	ghi_phan_loai,
	huy_ket_luan_dang_cho,
	lam_rieng,
	trang_thai_tbyt,
)

KET_QUA_TRA = "TBYT VIMDA Check"
SO_LUU_HANH = "TBYT Marketing Authorization"

# Loại được mua bán như hàng hóa thông thường khi thuộc danh mục Điều 42 (FR-03 điểm 5).
LOAI_HANG_HOA_THONG_THUONG = ("B", "C", "D")


# --- Phân loại (FR-03) ---


@frappe.whitelist(methods=["POST"])
def phan_loai(
	mat_hang: str | list,
	ket_luan: str,
	ly_do: str,
	nhom: str | None = None,
	loai: str | None = None,
	may_chu: str | None = None,
	cau_hoi: str | None = None,
	ruo: int = 0,
	hang_hoa_thong_thuong: int = 0,
	nhom_nhap_hang: str | None = None,
) -> dict:
	"""Kết luận phân loại một hoặc nhiều mặt hàng Chưa phân loại (T02 đến T05).

	`nhom_nhap_hang` chỉ dùng với kết luận TBYT; trống thì mỗi mặt hàng giữ giá trị đang có.

	Đầu vào sai thì ném lỗi, không làm gì. Lỗi riêng của một mặt hàng nằm trong `loi` của kết quả
	(`ly_do` là HTML đã escape), các mặt hàng khác vẫn xong. Riêng `PhienKhacVuaDoi` làm hỏng cả lô.
	"""
	kiem_nguoi_duyet()
	cac_ma = _cac_ma(mat_hang)
	ket_qua_phan_loai = _kiem_phan_loai(
		ket_luan, ly_do, nhom, loai, may_chu, cau_hoi, cint(ruo), cint(hang_hoa_thong_thuong)
	)
	if nhom_nhap_hang:
		_trong_danh_sach(_("Receipt Check Group"), nhom_nhap_hang, CAC_NHOM_NHAP_HANG)

	xong, loi = [], []
	for item_code in cac_ma:
		so_thong_bao = len(frappe.local.message_log)
		with _bao_phien_khac_vua_doi():
			frappe.db.savepoint("tbyt_phan_loai")
			try:
				_phan_loai_mot(item_code, ket_qua_phan_loai, cint(hang_hoa_thong_thuong), nhom_nhap_hang)
			except PhienKhacVuaDoi:
				raise  # savepoint đã mất cùng các mặt hàng làm trước đó
			except frappe.ValidationError as e:
				frappe.db.rollback(save_point="tbyt_phan_loai")
				# Lỗi đã nằm trong kết quả: bỏ hộp thoại mà frappe.throw xếp sẵn.
				del frappe.local.message_log[so_thong_bao:]
				loi.append({"mat_hang": item_code, "ly_do": str(e)})
			else:
				frappe.db.release_savepoint("tbyt_phan_loai")
				xong.append(item_code)
	return {"xong": xong, "loi": loi}


@frappe.whitelist(methods=["POST"])
def mo_lai_phan_loai(item_code: str, ly_do: str) -> None:
	"""Bỏ kết luận phân loại đã duyệt nhầm, đưa mặt hàng về Chưa phân loại (T16)."""
	kiem_nguoi_duyet()
	ly_do = _can_ly_do(ly_do)
	da_phan_loai = tuple(tt for tt in CAC_TRANG_THAI if tt != TT_CHUA_PHAN_LOAI)
	with _bao_phien_khac_vua_doi():
		chuyen(item_code, "T16", TT_CHUA_PHAN_LOAI, tu=da_phan_loai, ly_do=ly_do)
		huy_ket_luan_dang_cho(item_code)


@frappe.whitelist(methods=["POST"])
def dat_nhom_nhap_hang(item_code: str, nhom: str) -> None:
	"""Đổi Nhóm kiểm tra nhập hàng của mặt hàng (FR-16 điểm 1); trạng thái kiểm soát không đổi."""
	kiem_nguoi_duyet()
	_trong_danh_sach(_("Receipt Check Group"), nhom, CAC_NHOM_NHAP_HANG)
	with _bao_phien_khac_vua_doi():
		ten = frappe.db.get_value("Item", item_code, "name", for_update=True)
		if not ten:
			frappe.throw(_("Item {0} not found").format(escape_html(item_code)), frappe.DoesNotExistError)
		frappe.db.set_value("Item", ten, NHOM_NHAP_HANG, nhom)


def _phan_loai_mot(
	item_code: str, ket_qua: dict, hang_hoa_thong_thuong: int, nhom_nhap_hang: str | None
) -> None:
	# Khoá trước khi đọc số lưu hành: trạng thái đích tính theo số đang có.
	item = frappe.db.get_value("Item", item_code, ["name", "so_luu_hanh"], as_dict=True, for_update=True)
	if not item:
		frappe.throw(_("Item {0} not found").format(escape_html(item_code)), frappe.DoesNotExistError)
	item_code = item.name  # tên thật: người gọi có thể viết khác hoa thường
	_khong_tu_lam_may_chu(item_code, ket_qua["may_chu"])

	truong = {"tbyt_nhom": ket_qua["nhom"], "tbyt_may_chu": ket_qua["may_chu"]}
	if ket_qua["ket_luan"] == PL_CAN_THEM:
		ma, den, truong = "T05", TT_CHUA_PHAN_LOAI, {}
	elif ket_qua["ket_luan"] == PL_KHONG_PHAI:
		ma, den = "T02", TT_KHONG_PHAI
		truong["tbyt_ruo"] = cint(ket_qua["nhom"] == NHOM_RUO)
	else:
		den = trang_thai_tbyt(item)
		ma = "T03" if den == TT_CHO_TRA else "T04"
		truong["tbyt_hang_hoa_thong_thuong"] = hang_hoa_thong_thuong
		if nhom_nhap_hang:
			truong[NHOM_NHAP_HANG] = nhom_nhap_hang

	ghi_phan_loai(item_code, **ket_qua)
	chuyen(item_code, ma, den, tu=(TT_CHUA_PHAN_LOAI,), ly_do=ket_qua["ly_do"], **truong)


def _kiem_phan_loai(
	ket_luan, ly_do, nhom, loai, may_chu, cau_hoi, ruo: int, hang_hoa_thong_thuong: int
) -> dict:
	"""Kiểm phần dùng chung cho mọi mặt hàng; trả các trường của TBYT Classification.

	Ô không thuộc kết luận đang chọn (form còn giữ giá trị cũ) thì bỏ, trừ khi nó trái với kết luận.
	"""
	_trong_danh_sach(_("Conclusion"), ket_luan, CAC_KET_LUAN_PHAN_LOAI)
	ly_do = _can_ly_do(ly_do)
	nhom, loai, may_chu = nhom or None, loai or None, may_chu or None
	cau_hoi = cstr(cau_hoi).strip() or None
	if nhom:
		_trong_danh_sach(_("Device Group"), nhom, CAC_NHOM)
	if loai:
		_trong_danh_sach(_("Classification"), loai, DEVICE_CLASSES)

	if ket_luan != PL_KHONG_PHAI and (ruo or nhom == NHOM_RUO):
		frappe.throw(_("Research use only (RUO) goes only with the conclusion {0}.").format(_(PL_KHONG_PHAI)))
	if ket_luan == PL_KHONG_PHAI and nhom not in (None, NHOM_RUO):
		frappe.throw(_("Device group {0} goes only with a medical device.").format(_(nhom)))
	if hang_hoa_thong_thuong and (ket_luan != PL_TBYT or loai not in LOAI_HANG_HOA_THONG_THUONG):
		frappe.throw(_("Only class B, C or D medical devices can be traded as ordinary goods."))

	if ket_luan == PL_CAN_THEM:
		if not cau_hoi:
			frappe.throw(_("A question for the supplier is required."))
		return _ket_qua(ket_luan, ly_do, cau_hoi=cau_hoi)
	if ket_luan == PL_KHONG_PHAI:
		return _ket_qua(ket_luan, ly_do, nhom=NHOM_RUO if ruo else nhom)

	if not nhom:
		frappe.throw(_("Device Group is required for a medical device."))
	if nhom != NHOM_PHU_KIEN:
		return _ket_qua(ket_luan, ly_do, nhom=nhom, loai=loai)
	return _ket_qua(ket_luan, ly_do, nhom=nhom, loai=loai, may_chu=_kiem_may_chu(may_chu))


def _kiem_may_chu(may_chu: str | None) -> str:
	"""Tên thật trong DB của máy chủ: MariaDB tìm được cả tên viết khác hoa thường."""
	may_chu = cstr(may_chu).strip()
	if not may_chu:
		frappe.throw(_("Host Device is required for an accessory."))
	may = frappe.db.get_value("Item", may_chu, ["name", "tbyt_trang_thai"], as_dict=True)
	if not may:
		frappe.throw(_("Item {0} not found").format(escape_html(may_chu)), frappe.DoesNotExistError)
	if may.tbyt_trang_thai == TT_KHONG_PHAI:
		frappe.throw(
			_("Item {0} is classified as not a medical device, so it cannot be a host device.").format(
				escape_html(may.name)
			)
		)
	return may.name


def _khong_tu_lam_may_chu(item_code: str, may_chu: str | None) -> None:
	if may_chu == item_code:
		frappe.throw(_("Item {0} cannot be its own host device.").format(escape_html(item_code)))


def _ket_qua(ket_luan, ly_do, *, nhom=None, loai=None, may_chu=None, cau_hoi=None) -> dict:
	return {
		"ket_luan": ket_luan,
		"ly_do": ly_do,
		"nhom": nhom,
		"loai": loai,
		"may_chu": may_chu,
		"cau_hoi": cau_hoi,
	}


def _cac_ma(mat_hang: str | list) -> list[str]:
	"""Mã mặt hàng, mỗi mã một lần, đúng thứ tự gửi. Danh sách gửi qua HTTP là chuỗi JSON."""
	if isinstance(mat_hang, str):
		try:
			doc_duoc = json.loads(mat_hang)
		except ValueError:
			doc_duoc = None
		mat_hang = doc_duoc if isinstance(doc_duoc, list) else [mat_hang]
	cac_ma = [ma for ma in dict.fromkeys(cstr(ma).strip() for ma in mat_hang) if ma]
	if not cac_ma:
		frappe.throw(_("Please select at least one item."))
	return cac_ma


# --- Đối chiếu với VIMDA (FR-08, FR-11) ---


@frappe.whitelist(methods=["POST"])
def duyet_doi_chieu(
	ket_qua: str,
	dong_y: int,
	ly_do: str | None = None,
	nhom: str | None = None,
	may_chu: str | None = None,
	hang_hoa_thong_thuong: int | None = None,
	nhom_nhap_hang: str | None = None,
) -> None:
	"""Quyết định một kết luận đối chiếu đang chờ: Đồng ý (T06) hoặc Không đồng ý (T07).

	Khi Đồng ý, `nhom`, `may_chu`, `hang_hoa_thong_thuong`, `nhom_nhap_hang` bổ sung cho mặt hàng chưa
	qua bước phân loại; không đưa thì giữ giá trị đang có.
	"""
	kiem_nguoi_duyet()
	with _bao_phien_khac_vua_doi():
		dong = _khoa_ket_qua_dang_cho(ket_qua)
		# Bản ghi có từ trước chưa biết ai nhập số: chỉ xét được người tạo.
		if frappe.session.user in frappe.db.get_value(
			SO_LUU_HANH, dong.so_luu_hanh, ["owner", "nguoi_nhap_so"]
		):
			frappe.throw(
				_("You cannot decide on a marketing authorization number that you entered yourself."),
				frappe.PermissionError,
			)
		if cint(dong_y):
			_dong_y(dong, cstr(ly_do).strip() or None, nhom, may_chu, hang_hoa_thong_thuong, nhom_nhap_hang)
		else:
			ly_do = _can_ly_do(ly_do)
			_ghi_quyet_dinh(dong.name, QD_KHONG_DONG_Y, ly_do, frappe.session.user)
			chuyen(dong.mat_hang, "T07", TT_CHO_NCC, tu=(TT_CHO_TRA,), ly_do=ly_do)


def quyet_tu_dong(ket_qua: str) -> None:
	"""Quyết định thay người duyệt khi kết quả tra đã rõ; còn điểm chưa chắc thì để người duyệt.

	Chỉ gọi từ tác vụ tra, không kiểm quyền. Không khớp, hết hiệu lực: về Chờ NCC (T07), vì người duyệt
	cũng không đồng ý được. Khớp mà `vi_sao_chua_tu_duyet` không nêu gì: Đủ điều kiện (T06).
	"""
	if frappe.db.get_value(KET_QUA_TRA, ket_qua, "quyet_dinh"):
		return
	dong = _khoa_ket_qua_dang_cho(ket_qua)
	if dong.ket_luan in (KL_KHONG_KHOP, KL_HET_HIEU_LUC):
		frappe.get_doc(KET_QUA_TRA, dong.name).ghi_quyet_dinh(
			quyet_dinh=QD_TU_DONG, thoi_diem_duyet=now_datetime()
		)
		chuyen(dong.mat_hang, "T07", TT_CHO_NCC, tu=(TT_CHO_TRA,), ly_do=dong.ket_luan, tac_vu=TAC_VU_TRA)
	elif not vi_sao_chua_tu_duyet(dong.name):
		# Bước kiểm cuối của bản ghi số từ chối thì có Error Log, kết luận vẫn chờ người duyệt.
		lam_rieng(f"TBYT: không tự duyệt được {dong.mat_hang}"[:140], _dong_y_tu_dong, dong)


def vi_sao_chua_tu_duyet(ket_qua: str) -> str | None:
	"""Vì sao một kết luận đang chờ phải có người duyệt; None là đủ và đúng, tự duyệt được."""
	kq = frappe.db.get_value(
		KET_QUA_TRA, ket_qua, ["mat_hang", "ket_luan", "truong_lech", "can_doc_file_goc", "tep"], as_dict=True
	)
	if kq.ket_luan != KL_KHOP:
		return _("the item matches the VIMDA dossier only partly")
	con_lech = [
		d for d in json.loads(kq.truong_lech or "[]") if d.get("ghi_chu") != cau_ly_do.ERP_THIEU_CO_SO
	]
	if cint(kq.can_doc_file_goc) or con_lech:
		return _("some VIMDA details still need to be checked")
	if not kq.tep:
		return _("the VIMDA page could not be saved as evidence")
	nhom, may_chu = frappe.db.get_value("Item", kq.mat_hang, ["tbyt_nhom", "tbyt_may_chu"])
	if nhom in (None, "", NHOM_RUO) or (nhom == NHOM_PHU_KIEN and not may_chu):
		return _("Device Group (and the host device of an accessory) is not filled in on the item")
	return None


def _dong_y_tu_dong(dong: dict) -> None:
	_dong_y(dong, cau_ly_do.TU_DUYET, None, None, None, None, tac_vu=TAC_VU_TRA)


@frappe.whitelist(methods=["POST"])
def xem_lai(item_code: str, van_dat: int, ly_do: str) -> None:
	"""Xem xong thay đổi trên VIMDA: Vẫn đạt thì gỡ cờ cần duyệt lại, Không đạt thì về Chờ NCC (T15)."""
	kiem_nguoi_duyet()
	ly_do = _can_ly_do(ly_do)
	with _bao_phien_khac_vua_doi():
		can_duyet_lai = frappe.db.get_value("Item", item_code, "tbyt_can_duyet_lai", for_update=True)
		if not cint(can_duyet_lai):
			frappe.throw(
				_("Item {0} is no longer waiting for a re-review. Please reload.").format(
					escape_html(item_code)
				)
			)
		tu = (TT_DU_DIEU_KIEN,)
		if cint(van_dat):
			# Trạng thái không đổi nên không có mã chuyển; dòng lịch sử ghi ai đã xem, lúc nào.
			ly_do = cau_ly_do.VAN_DAT.format(ly_do)
			chuyen(item_code, "", TT_DU_DIEU_KIEN, tu=tu, ly_do=ly_do, tbyt_can_duyet_lai=0)
		else:
			chuyen(item_code, "T15", TT_CHO_NCC, tu=tu, ly_do=ly_do)


@frappe.whitelist(methods=["POST"])
def yeu_cau_tra_lai(item_code: str, ly_do: str) -> None:
	"""Đưa mặt hàng Tạm ngưng về Chờ tra để tra lại đúng số cũ (T17); đạt thì vẫn phải duyệt."""
	kiem_nguoi_duyet()
	ly_do = _can_ly_do(ly_do)
	with _bao_phien_khac_vua_doi():
		chuyen(item_code, "T17", TT_CHO_TRA, tu=(TT_TAM_NGUNG,), ly_do=ly_do)


def _khoa_ket_qua_dang_cho(ket_qua: str) -> dict:
	"""Khoá số, mặt hàng rồi kết quả tra (cùng thứ tự với lúc lưu số, lưu mặt hàng), kiểm còn duyệt được không."""
	item_code = frappe.db.get_value(KET_QUA_TRA, ket_qua, "mat_hang")
	if item_code:
		khoa_so_cua([item_code])  # Đồng ý sẽ lưu số: khoá sau Item là deadlock với phiên đang thu hồi số
	item = item_code and frappe.db.get_value(
		"Item",
		item_code,
		["tbyt_trang_thai", "so_luu_hanh", "tbyt_nhom", "tbyt_may_chu", "tbyt_hang_hoa_thong_thuong"],
		as_dict=True,
		for_update=True,
	)
	if not item:
		frappe.throw(_("Check result {0} not found").format(escape_html(ket_qua)), frappe.DoesNotExistError)
	dong = frappe.db.get_value(
		KET_QUA_TRA,
		ket_qua,
		[
			"name",
			"mat_hang",
			"so_luu_hanh",
			"ket_luan",
			"bi_thu_hoi",
			"trang_thai_vimda",
			"phan_loai_vimda",
			"ngay_cap",
			"quyet_dinh",
		],
		as_dict=True,
		for_update=True,
	)
	if dong.quyet_dinh:
		frappe.throw(
			_("This result has already been decided: {0}. Please reload.").format(_(dong.quyet_dinh))
		)
	if item.tbyt_trang_thai != TT_CHO_TRA:
		frappe.throw(
			_("The control status of item {0} is now {1}. Please reload and try again.").format(
				escape_html(item_code), _(item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI)
			)
		)
	if not dong.so_luu_hanh or dong.so_luu_hanh != item.so_luu_hanh:
		frappe.throw(
			_(
				"Item {0} now has a different marketing authorization number. It must be checked again."
			).format(escape_html(item_code))
		)
	dong.item = item
	return dong


def _dong_y(
	dong: dict,
	ly_do: str | None,
	nhom,
	may_chu,
	hang_hoa_thong_thuong,
	nhom_nhap_hang,
	tac_vu: str | None = None,
) -> None:
	"""`tac_vu` có giá trị là hệ thống tự duyệt: kết quả không ghi tên người duyệt."""
	if (
		dong.ket_luan not in KET_LUAN_DUYET_DUOC
		or cint(dong.bi_thu_hoi)
		or not con_hieu_luc_tren_vimda(dong.trang_thai_vimda)
	):
		frappe.throw(
			_(
				"Only a full or partial match with a number that is valid and not revoked on VIMDA can be approved."
			)
		)
	truong = _nhom_khi_dong_y(dong, nhom, may_chu)
	if nhom_nhap_hang:
		_trong_danh_sach(_("Receipt Check Group"), nhom_nhap_hang, CAC_NHOM_NHAP_HANG)
		truong[NHOM_NHAP_HANG] = nhom_nhap_hang
	so = _so_theo_vimda(dong)
	truong["phan_loai_tbyt"] = so.phan_loai
	truong["tbyt_hang_hoa_thong_thuong"] = _hang_hoa_thong_thuong(
		dong.item, hang_hoa_thong_thuong, so.phan_loai
	)
	# Lưu số trước: `validate` của nó là bước kiểm cuối cùng còn có thể từ chối.
	so.save(ignore_permissions=True)
	_ghi_quyet_dinh(dong.name, QD_DONG_Y, ly_do, None if tac_vu else frappe.session.user)
	chuyen(dong.mat_hang, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,), ly_do=ly_do, tac_vu=tac_vu, **truong)


def _nhom_khi_dong_y(dong: dict, nhom: str | None, may_chu: str | None) -> dict:
	# Mặt hàng từng là RUO rồi mở lại phân loại vẫn mang nhóm cũ: coi như chưa có nhóm.
	nhom = nhom or (dong.item.tbyt_nhom if dong.item.tbyt_nhom != NHOM_RUO else None)
	if not nhom:
		frappe.throw(_("Device Group is required for a medical device."))
	_trong_danh_sach(_("Device Group"), nhom, CAC_NHOM)
	if nhom == NHOM_RUO:
		frappe.throw(_("Research use only (RUO) goes only with the conclusion {0}.").format(_(PL_KHONG_PHAI)))
	if nhom != NHOM_PHU_KIEN:
		return {"tbyt_nhom": nhom, "tbyt_may_chu": None}
	may_chu = _kiem_may_chu(may_chu or dong.item.tbyt_may_chu)
	_khong_tu_lam_may_chu(dong.mat_hang, may_chu)
	return {"tbyt_nhom": nhom, "tbyt_may_chu": may_chu}


def _hang_hoa_thong_thuong(item: dict, chon: int | None, loai: str) -> int:
	if loai in LOAI_HANG_HOA_THONG_THUONG:
		return cint(item.tbyt_hang_hoa_thong_thuong if chon is None else chon)
	if cint(chon):
		frappe.throw(_("Only class B, C or D medical devices can be traded as ordinary goods."))
	return 0


def _so_theo_vimda(dong: dict) -> Document:
	"""Bản ghi số đã lấy trạng thái, phân loại, ngày cấp theo VIMDA, chưa lưu."""
	so = frappe.get_doc(SO_LUU_HANH, dong.so_luu_hanh)
	loai_vimda = cstr(dong.phan_loai_vimda).strip()
	loai_cua_so = loai_theo_so(so.so_luu_hanh)
	if loai_vimda and loai_cua_so and loai_vimda not in loai_cua_so:
		# Số loại A, B tự quyết định phân loại khi lưu: không kiểm ở đây thì loại VIMDA bị bỏ lặng lẽ.
		frappe.throw(
			_("VIMDA shows class {0}, but marketing authorization number {1} can only be {2}.").format(
				escape_html(loai_vimda), escape_html(so.so_luu_hanh), " / ".join(loai_cua_so)
			)
		)
	so.trang_thai = AUTH_STATUS_VALID
	so.phan_loai = loai_vimda or (loai_cua_so[0] if len(loai_cua_so) == 1 else so.phan_loai)
	so.ngay_cap = dong.ngay_cap or so.ngay_cap
	if not so.ngay_het_han:
		if so.loai_co_thoi_han:
			frappe.throw(_("Expiry Date is required when No Expiry is not checked."))
		so.khong_thoi_han = 1  # mặc định của số lưu hành (FR-04 điểm 3)
	elif not cint(so.khong_thoi_han) and getdate(so.ngay_het_han) <= getdate():
		frappe.throw(
			_(
				"The Expiry Date of marketing authorization number {0} ({1}) has been reached. Correct the date on that record before approving."
			).format(escape_html(so.so_luu_hanh), formatdate(so.ngay_het_han))
		)
	return so


def _ghi_quyet_dinh(ket_qua: str, quyet_dinh: str, ly_do: str | None, nguoi: str | None) -> None:
	frappe.get_doc(KET_QUA_TRA, ket_qua).ghi_quyet_dinh(
		quyet_dinh=quyet_dinh,
		nguoi_duyet=nguoi,
		thoi_diem_duyet=now_datetime(),
		ly_do_duyet=ly_do,
	)


# --- Dùng chung ---


def _can_ly_do(ly_do: str | None) -> str:
	ly_do = cstr(ly_do).strip()
	if not ly_do:
		frappe.throw(_("Reason is required."))
	return ly_do


def _trong_danh_sach(nhan: str, gia_tri: str, danh_sach: tuple[str, ...]) -> None:
	if gia_tri not in danh_sach:
		frappe.throw(_("Invalid {0}: {1}").format(nhan, escape_html(cstr(gia_tri))))
