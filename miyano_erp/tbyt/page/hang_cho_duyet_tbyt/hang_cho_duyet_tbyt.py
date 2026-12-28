# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hàng chờ duyệt TBYT (SRS 6.1): việc nào đang chờ người duyệt, chờ bao lâu.

Trang này chỉ đọc. Các nút trên trang gọi `duyet.py`, nơi kiểm quyền người duyệt.
"""

import json

import frappe
from frappe import _
from frappe.query_builder import Order
from frappe.query_builder.functions import Coalesce, NullIf
from frappe.utils import cint, cstr, escape_html, getdate, today

from miyano_erp.tbyt import cau_ly_do
from miyano_erp.tbyt.cai_dat import VAI_TRO_DUYET, la_nguoi_duyet
from miyano_erp.tbyt.constants import (
	CHON_KHONG,
	KET_LUAN_DUYET_DUOC,
	KL_HET_HIEU_LUC,
	KL_KHONG_THAY,
	QD_DA_HUY,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doi_chieu import SO_LUU_HANH, con_hieu_luc_tren_vimda, noi_khac_lan_truoc
from miyano_erp.tbyt.ngay_lam_viec import ngay_nghi, so_ngay_lam_viec
from miyano_erp.tbyt.so_khop import CB_GHI_CHU, CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC
from miyano_erp.tbyt.vimda.phu_luc import (
	ANH_SCAN,
	FILE_KET_QUA,
	FILE_RIENG,
	NHAN_CAP_NHAT,
	NHAN_KET_QUA,
	VAN_BAN_DE_NGHI,
)

KET_QUA_TRA = "TBYT VIMDA Check"
LICH_SU = "TBYT Status Log"

DOI_CHIEU = "doi_chieu"
XEM_LAI = "xem_lai"
XAC_NHAN = "xac_nhan"
PHAN_LOAI = "phan_loai"
# Cũng là thứ tự hiện: mặt hàng cũ chưa phân loại có hàng nghìn, để đầu là che hết việc khác.
CAC_LOAI_VIEC = (DOI_CHIEU, XEM_LAI, XAC_NHAN, PHAN_LOAI)

HAN_NGAY_LAM_VIEC = 2
SO_DONG_MOT_TRANG = 50
SO_DONG_LICH_SU = 20
SO_TEP = 20
SO_LAN_TRA = 20
SO_DONG_KHAC = 50

CHUNG_TU = "TBYT Regulatory Document"
# Vị trí phụ lục -> nhãn của file chứa nó. Văn bản đề nghị là chính trang chi tiết, không phải file.
NHAN_FILE_PHU_LUC = {FILE_RIENG: THEO_PHU_LUC, FILE_KET_QUA: NHAN_KET_QUA, ANH_SCAN: NHAN_KET_QUA}
CANH_BAO = (CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI, CB_GHI_CHU)

# Trường so khớp -> khoá của dòng phụ lục chứa giá trị trên VIMDA.
TRUONG_SO_SANH = {
	"ma": "ma",
	"ten": "ten",
	"model": "chung_loai",
	"chu_so_huu": "chu_so_huu",
	"co_so_san_xuat": "co_so_san_xuat",
	"loai": None,
}


@frappe.whitelist()
def lay_danh_sach(
	loai_viec: str | None = None,
	item_group: str | None = None,
	supplier: str | None = None,
	qua_han: int = 0,
	start: int = 0,
) -> dict:
	"""Một trang của hàng chờ. `tong` đếm theo mọi bộ lọc, `dem` đếm từng loại việc khi chưa lọc loại."""
	_kiem_quyen_xem()
	if loai_viec and loai_viec not in CAC_LOAI_VIEC:
		frappe.throw(_("Invalid {0}: {1}").format(_("Task Type"), escape_html(loai_viec)))

	dong = _chi_mat_hang_doc_duoc(hang_cho())
	if item_group:
		nhom = {item_group, *frappe.db.get_descendants("Item Group", item_group)}
		dong = [d for d in dong if d["item_group"] in nhom]
	if supplier:
		dong = [d for d in dong if d["supplier"] == supplier]
	if cint(qua_han):
		dong = [d for d in dong if d["qua_han"]]
	dem = {loai: sum(d["loai_viec"] == loai for d in dong) for loai in CAC_LOAI_VIEC}
	if loai_viec:
		dong = [d for d in dong if d["loai_viec"] == loai_viec]

	start = max(cint(start), 0)
	return {
		"rows": dong[start : start + SO_DONG_MOT_TRANG],
		"start": start,
		"so_dong_mot_trang": SO_DONG_MOT_TRANG,
		"tong": len(dong),
		"dem": dem,
		"co_the_duyet": la_nguoi_duyet(),
	}


@frappe.whitelist()
def lay_chi_tiet(item_code: str) -> dict:
	"""Mọi thứ người duyệt cần xem để quyết một mặt hàng. `loai_viec` là None khi không còn việc."""
	_kiem_quyen_xem()
	item = frappe.db.get_value(
		"Item",
		item_code,
		[
			"name as item_code",
			"item_name",
			"item_group",
			"description",
			"image",
			"disabled",
			"brand",
			"default_item_manufacturer",
			"default_manufacturer_part_no",
			"so_luu_hanh",
			"phan_loai_tbyt",
			"tbyt_trang_thai",
			"tbyt_lua_chon",
			"tbyt_ly_do",
			"tbyt_can_duyet_lai",
			"tbyt_ngay_tra",
			"tbyt_model",
			"tbyt_co_so_san_xuat",
			"tbyt_nhom",
			"tbyt_may_chu",
			"tbyt_hang_hoa_thong_thuong",
			"tbyt_nhom_nhap_hang",
		],
		as_dict=True,
	)
	if not item:
		frappe.throw(_("Item {0} not found").format(escape_html(item_code)), frappe.DoesNotExistError)
	frappe.has_permission("Item", "read", doc=item.item_code, throw=True)

	so = {}
	if item.so_luu_hanh:
		so = (
			frappe.db.get_value(
				"TBYT Marketing Authorization",
				item.so_luu_hanh,
				["name", "so_luu_hanh", "trang_thai", "phan_loai", "chu_so_huu", "owner", "nguoi_nhap_so"],
				as_dict=True,
			)
			or {}
		)
	ket_qua = _ket_qua_gan_nhat(item)
	dang_cho = bool(ket_qua and not ket_qua.quyet_dinh)
	loai_viec = None if item.disabled else _loai_viec(item, dang_cho)
	if ket_qua:
		_them_bang_chung(item, ket_qua, can_xem_lai=loai_viec == XEM_LAI)
	return {
		"item": item,
		"so": so,
		"loai_viec": loai_viec,
		"co_the_duyet": la_nguoi_duyet(),
		"tu_nhap_so": bool(so) and frappe.session.user in (so.owner, so.nguoi_nhap_so),
		"ket_qua": ket_qua,
		"so_sanh": _so_sanh(item, so, ket_qua) if ket_qua else [],
		"phan_loai": _ket_luan_phan_loai_gan_nhat(item_code),
		"tep": frappe.get_all(
			"File",
			{"attached_to_doctype": "Item", "attached_to_name": item_code, "is_folder": 0},
			["file_name", "file_url"],
			order_by="creation desc",
			limit=SO_TEP,
		),
		"lich_su": _dich_ly_do(
			frappe.get_all(
				LICH_SU,
				{"mat_hang": item_code},
				["thoi_diem", "tu", "den", "ma_chuyen", "ly_do", "nguoi", "tac_vu"],
				order_by="creation desc",
				limit=SO_DONG_LICH_SU,
			)
		),
		"lich_su_tra": _lich_su_tra(item_code),
	}


def _chi_mat_hang_doc_duoc(dong: list[dict]) -> list[dict]:
	"""Bỏ mặt hàng mà User Permission không cho người đang xem đọc."""
	if not dong:
		return []
	duoc = set(
		frappe.get_list("Item", {"name": ("in", [d["item_code"] for d in dong])}, pluck="name", limit=0)
	)
	return [d for d in dong if d["item_code"] in duoc]


# --- Hàng chờ: không kiểm quyền ---


def hang_cho() -> list[dict]:
	"""Mọi việc đang chờ người duyệt, theo loại việc rồi việc chờ lâu trước. Không kiểm quyền.

	Trạng thái quyết định loại việc nên mỗi mặt hàng có đúng một dòng. `so_ngay_cho` là ngày làm việc.
	"""
	ket_qua = _ket_qua_dang_cho()
	cac_item = _mat_hang_cho(ket_qua)
	if not cac_item:
		return []
	lan_vao = _lan_vao_hang_cho()
	ncc = _ncc_mac_dinh(cac_item)
	ten_ncc = dict(
		frappe.get_all(
			"Supplier", {"name": ("in", list(set(ncc.values())))}, ["name", "supplier_name"], as_list=True
		)
	)

	hom_nay, nghi, da_dem = getdate(today()), ngay_nghi(), {}
	dong = []
	for item in cac_item:
		loai_viec = _loai_viec(item, item.name in ket_qua)
		kq = ket_qua[item.name] if loai_viec == DOI_CHIEU else {}
		vao = lan_vao.get(item.name) or {}
		ngay_vao = getdate(kq.get("thoi_diem") or vao.get("thoi_diem") or item.creation)
		if ngay_vao not in da_dem:
			da_dem[ngay_vao] = so_ngay_lam_viec(ngay_vao, hom_nay, nghi)
		dong.append(
			{
				"loai_viec": loai_viec,
				"item_code": item.name,
				"item_name": item.item_name,
				"item_group": item.item_group,
				"supplier": ncc.get(item.name),
				"ten_ncc": ten_ncc.get(ncc.get(item.name)),
				"lua_chon": item.tbyt_lua_chon,
				"ket_qua": kq.get("name"),
				"ket_luan": kq.get("ket_luan"),
				"da_hoi_ncc": loai_viec in (XAC_NHAN, PHAN_LOAI) and vao.get("ma_chuyen") == "T05",
				"ngay_vao": ngay_vao,
				"so_ngay_cho": da_dem[ngay_vao],
				"qua_han": da_dem[ngay_vao] > HAN_NGAY_LAM_VIEC,
			}
		)
	dong.sort(key=lambda d: (CAC_LOAI_VIEC.index(d["loai_viec"]), d["ngay_vao"], d["item_code"]))
	return dong


def _loai_viec(item: dict, co_ket_qua_cho: bool) -> str | None:
	trang_thai = item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI
	if trang_thai == TT_CHUA_PHAN_LOAI:
		# Còn lại gồm ô trống, và "Có" của mặt hàng được mở lại phân loại (T16).
		return XAC_NHAN if item.tbyt_lua_chon == CHON_KHONG else PHAN_LOAI
	if trang_thai == TT_CHO_TRA and co_ket_qua_cho:
		return DOI_CHIEU
	if trang_thai == TT_DU_DIEU_KIEN and cint(item.tbyt_can_duyet_lai):
		return XEM_LAI
	return None


def _ket_qua_dang_cho() -> dict[str, dict]:
	"""Kết luận chưa ai quyết, theo mặt hàng; có nhiều thì lấy cái mới nhất."""
	return {
		kq.mat_hang: kq
		for kq in frappe.get_all(
			KET_QUA_TRA,
			{"quyet_dinh": ("is", "not set")},
			["name", "mat_hang", "ket_luan", "thoi_diem"],
			order_by="creation",
		)
	}


def _chua_phan_loai(item):
	return Coalesce(NullIf(item.tbyt_trang_thai, ""), TT_CHUA_PHAN_LOAI) == TT_CHUA_PHAN_LOAI


def _mat_hang_cho(ket_qua: dict) -> list[dict]:
	item = frappe.qb.DocType("Item")
	can_lam = _chua_phan_loai(item) | (
		(item.tbyt_trang_thai == TT_DU_DIEU_KIEN) & (item.tbyt_can_duyet_lai == 1)
	)
	if ket_qua:
		can_lam |= (item.tbyt_trang_thai == TT_CHO_TRA) & item.name.isin(list(ket_qua))
	return (
		frappe.qb.from_(item)
		.select(
			item.name,
			item.item_name,
			item.item_group,
			item.creation,
			item.tbyt_trang_thai,
			item.tbyt_lua_chon,
			item.tbyt_can_duyet_lai,
		)
		.where(item.disabled == 0)
		.where(can_lam)
	).run(as_dict=True)


def _lan_vao_hang_cho() -> dict[str, dict]:
	"""Lần gần nhất mặt hàng vào Chưa phân loại (T01, T05, T14, T16) hoặc bị gắn cờ duyệt lại (T11).

	Hỏi thêm thông tin (T05) tính lại từ đầu. Mặt hàng có từ trước tính năng thì không có dòng nào.
	"""
	item, log = frappe.qb.DocType("Item"), frappe.qb.DocType(LICH_SU)
	dong = (
		frappe.qb.from_(log)
		.join(item)
		.on(item.name == log.mat_hang)
		.select(log.mat_hang, log.thoi_diem, log.ma_chuyen)
		.where(item.disabled == 0)
		.where(
			(_chua_phan_loai(item) & (log.den == TT_CHUA_PHAN_LOAI))
			| ((item.tbyt_can_duyet_lai == 1) & (log.ma_chuyen == "T11"))
		)
		.orderby(log.creation)
	).run(as_dict=True)
	return {d.mat_hang: d for d in dong}


def _ncc_mac_dinh(cac_item: list[dict]) -> dict[str, str]:
	"""NCC mặc định của từng mặt hàng, cùng thứ tự ưu tiên với `trang_thai._ncc_mac_dinh`."""
	theo_dong_ncc = dict(
		frappe.get_all(
			"Item Supplier",
			{"parenttype": "Item", "is_default": 1, "supplier": ("is", "set")},
			["parent", "supplier"],
			order_by="idx desc",  # dict giữ dòng cuối: dòng đứng đầu bảng thắng
			as_list=True,
		)
	)
	mac_dinh = {"Item": {}, "Item Group": {}}
	for d in frappe.get_all(
		"Item Default",
		{"parenttype": ("in", list(mac_dinh))},
		["parenttype", "parent", "default_supplier"],
		order_by="idx",
	):
		mac_dinh[d.parenttype].setdefault(d.parent, []).append(d.default_supplier)

	ncc = {}
	for item in cac_item:
		cac_ncc = mac_dinh["Item"].get(item.name) or mac_dinh["Item Group"].get(item.item_group) or []
		chon = theo_dong_ncc.get(item.name) or next(filter(None, cac_ncc), None)
		if chon:
			ncc[item.name] = chon
	return ncc


# --- Chi tiết một mặt hàng ---


def _ket_qua_gan_nhat(item: dict) -> dict | None:
	"""Kết luận đang chờ duyệt. Mặt hàng đã qua bước đó (đủ điều kiện, tạm ngưng, về chờ NCC vì không
	tìm thấy số) thì lần tra gần nhất của số đang gắn, đã có quyết định."""
	loc = {"mat_hang": item.item_code}
	if item.tbyt_trang_thai in (TT_DU_DIEU_KIEN, TT_TAM_NGUNG, TT_CHO_NCC):
		if not item.so_luu_hanh:
			return None
		loc |= {"so_luu_hanh": item.so_luu_hanh, "quyet_dinh": ("!=", QD_DA_HUY)}
	else:
		loc["quyet_dinh"] = ("is", "not set")
	dong = frappe.get_all(
		KET_QUA_TRA,
		loc,
		[
			"name",
			"creation",
			"so_luu_hanh",
			"thoi_diem",
			"ket_luan",
			"can_doc_file_goc",
			"vi_tri_phu_luc",
			"goi_y",
			"du_lieu",
			"url",
			"trang_thai_vimda",
			"bi_thu_hoi",
			"ma_ho_so",
			"ngay_cap",
			"phan_loai_vimda",
			"dong_phu_luc",
			"truong_lech",
			"tep",
			"quyet_dinh",
		],
		order_by="creation desc",
		limit=1,
	)
	if not dong:
		return None
	kq = dong[0]
	kq.phan_loai_vimda = cstr(kq.phan_loai_vimda).strip()
	kq.dong_phu_luc = _doc_json(kq.dong_phu_luc, dict)
	kq.co_dong = any(kq.dong_phu_luc.get(k) for k in ("ma", "chung_loai", "ten", "nguyen_van"))
	kq.truong_lech = _cac_dict(_doc_json(kq.truong_lech, list))
	kq.canh_bao = [
		{k: _chu(d.get(k)) for k in ("truong", "erp", "vimda", "ghi_chu")}
		for d in kq.truong_lech
		if d.get("truong") in CANH_BAO
	]
	# Cùng điều kiện với `duyet._dong_y`, để không mời người duyệt bấm một nút chắc chắn bị từ chối.
	kq.con_dung_duoc = not cint(kq.bi_thu_hoi) and con_hieu_luc_tren_vimda(kq.trang_thai_vimda)
	kq.dong_y_duoc = kq.con_dung_duoc and kq.ket_luan in KET_LUAN_DUYET_DUOC
	return kq


def _them_bang_chung(item: dict, kq: dict, *, can_xem_lai: bool) -> None:
	"""Tệp, bản trước, số gần giống, và với mặt hàng cần duyệt lại: lý do, nơi khác lần người duyệt đã xem.

	Thay `du_lieu` thô: người xem chỉ nhận những phần trang này hiện.
	"""
	du_lieu = _doc_json(kq.pop("du_lieu"), dict)
	creation = kq.pop("creation")
	so = kq.pop("so_luu_hanh")
	duoc_doc_so = _doc_duoc_so(so)
	if not duoc_doc_so:
		kq.tep = None
	kq.khong_luu_duoc_trang = bool(du_lieu.get("khong_luu_duoc_trang"))
	kq.phu_luc_tren_trang = kq.vi_tri_phu_luc == VAN_BAN_DE_NGHI and bool(du_lieu.get("phu_luc"))
	kq.cac_tep = _tep_de_doc(so, kq.vi_tri_phu_luc, du_lieu, duoc_doc_so)
	kq.ban_truoc = [
		{
			"lan": cint(b.get("lan")),
			"ma_ho_so": b.get("ma_ho_so"),
			"trang_thai": b.get("trang_thai"),
			"url": b.get("url"),
			"tep": b.get("tep") if duoc_doc_so else None,
			"loi": b.get("loi"),
		}
		for b in _cac_dict(du_lieu.get("ban_truoc"))
	]
	kq.goi_y = [
		{**{k: d.get(k) for k in ("so", "ten", "doanh_nghiep", "trang_thai")}, "url": d.get("url_chi_tiet")}
		for d in _cac_dict(_doc_json(kq.goi_y, list))
	]
	kq.ly_do_duyet_lai, kq.lan_truoc = [], None
	if can_xem_lai:
		da_xem = _lan_nguoi_duyet_xem(item.item_code)
		kq.ly_do_duyet_lai = _ly_do_duyet_lai(item.item_code, da_xem)
		kq.lan_truoc = _lan_truoc(item, kq, creation, du_lieu, da_xem)
		# Tác vụ tra lại ghi cùng lý do vào Ghi chú: hiện một lần
		da_hien = " ".join(cstr(d.ly_do) for d in kq.ly_do_duyet_lai)
		kq.canh_bao = [
			d
			for d in kq.canh_bao
			if d["truong"] != CB_GHI_CHU or not d["ghi_chu"] or d["ghi_chu"] not in da_hien
		]
		_dich_ly_do(kq.ly_do_duyet_lai)
	# Dịch sau cùng: bước bỏ trùng ở trên so bằng câu gốc
	for d in kq.canh_bao:
		d["ghi_chu"] = cau_ly_do.dich(d["ghi_chu"])


def _dich_ly_do(dong: list[dict]) -> list[dict]:
	"""Lý do hệ thống viết hiện theo ngôn ngữ người xem; lý do người dùng gõ giữ nguyên."""
	for d in dong:
		d.ly_do = cau_ly_do.dich(d.ly_do)
	return dong


def _doc_duoc_so(so: str | None) -> bool:
	"""Người đang xem có đọc được bản ghi số không; không thì trang này không đưa đường dẫn tệp nào của số."""
	return bool(so and frappe.has_permission(SO_LUU_HANH, "read", doc=so))


def _tep_de_doc(so: str, vi_tri: str | None, du_lieu: dict, duoc_doc_so: bool) -> list[dict]:
	"""File kết quả và phụ lục trên cổng, kèm bản đã lưu. `la_phu_luc`: file mà bảng kê nằm trong đó."""
	cac_tep = [
		t
		for t in _cac_dict(du_lieu.get("tep"))
		if t.get("nhan") in (THEO_PHU_LUC, NHAN_KET_QUA, NHAN_CAP_NHAT)
	]
	ban_luu = _ban_luu(so, {cstr(t.get("sha256")) for t in cac_tep} - {""}) if duoc_doc_so else {}
	return [
		{
			"nhan": t["nhan"],
			"url": t.get("url"),
			"la_phu_luc": t["nhan"] == NHAN_FILE_PHU_LUC.get(vi_tri),
			"ban_luu": ban_luu.get(t.get("sha256")),
			# Cùng chữ với `loi` của bản trước ở `luu_ho_so`
			"loi": "Không tải được"
			if not t.get("sha256")
			else ("Không lưu được" if not t.get("da_luu") else None),
		}
		for t in cac_tep
	]


def _ban_luu(so: str, cac_sha256: set[str]) -> dict[str, str]:
	"""{SHA-256: URL tệp đã lưu}: tệp gắn vào số, và tệp của các chứng từ mà người đang xem đọc được."""
	ban_luu = {}
	if not cac_sha256:
		return ban_luu
	if frappe.has_permission(CHUNG_TU, "read"):
		for d in frappe.get_list(
			CHUNG_TU, {"sha256": ("in", list(cac_sha256)), "file": ("is", "set")}, ["sha256", "file"], limit=0
		):
			ban_luu[d.sha256] = d.file
	for f in frappe.get_all(
		"File",
		{"attached_to_doctype": SO_LUU_HANH, "attached_to_name": so, "is_folder": 0},
		["file_name", "file_url"],
	):
		# `luu_ho_so.TepTai.ten` đặt 12 ký tự đầu của mã băm vào tên tệp
		for sha in cac_sha256:
			if f"__{sha[:12]}" in cstr(f.file_name):
				ban_luu.setdefault(sha, f.file_url)
	return ban_luu


def _lan_nguoi_duyet_xem(item_code: str):
	"""Lúc người duyệt chấp nhận mặt hàng lần gần nhất: Đồng ý (T06), hoặc Vẫn đạt (không có mã chuyển)."""
	log = frappe.qb.DocType(LICH_SU)
	dong = (
		frappe.qb.from_(log)
		.select(log.creation)
		.where(log.mat_hang == item_code)
		.where(log.den == TT_DU_DIEU_KIEN)
		# Tự xử lý NULL, không dựa vào cách từng bản Frappe thêm IFNULL cho `in`.
		.where(Coalesce(log.ma_chuyen, "").isin(["T06", ""]))
		.orderby(log.creation, order=Order.desc)
		.limit(1)
	).run()
	return dong[0][0] if dong else None


def _ly_do_duyet_lai(item_code: str, da_xem) -> list[dict]:
	"""Lý do của mọi lần bị gắn cờ (T11) mà người duyệt chưa xem, mới trước."""
	loc = {"mat_hang": item_code, "ma_chuyen": "T11"}
	if da_xem:
		loc["creation"] = (">=", da_xem)
	return frappe.get_all(
		LICH_SU, loc, ["thoi_diem", "ly_do"], order_by="creation desc", limit=SO_DONG_LICH_SU
	)


def _lan_truoc(item: dict, kq: dict, creation, du_lieu: dict, da_xem) -> dict | None:
	"""Lần tra thấy hồ sơ mà người duyệt đã xem, và nơi lần này khác nó.

	Không so với lần tra liền trước: cờ để qua kỳ tra sau thì hai lần tra cuối giống nhau, mà thay đổi vẫn
	chưa ai xem. Chưa có lần nào như vậy (duyệt bằng tệp quyết định) thì lấy lần tra đầu tiên.
	`so_duoc` là False khi một trong hai lần thiếu dữ liệu, kể cả lần này không tìm thấy hồ sơ.
	"""
	khong_du = (KL_KHONG_THAY, KL_HET_HIEU_LUC)
	loc = {
		"mat_hang": item.item_code,
		"so_luu_hanh": item.so_luu_hanh,
		"ket_luan": ("not in", khong_du),
		"name": ("!=", kq.name),
	}
	truong = ["thoi_diem", "url", "tep", "du_lieu"]
	dong = da_xem and frappe.get_all(
		KET_QUA_TRA, {**loc, "creation": ("<=", da_xem)}, truong, order_by="creation desc", limit=1
	)
	dong = dong or frappe.get_all(
		KET_QUA_TRA, {**loc, "creation": ("<=", creation)}, truong, order_by="creation", limit=1
	)
	if not dong:
		return None
	truoc = dong[0]
	cu = _doc_json(truoc.pop("du_lieu"), dict)
	truoc.so_duoc = kq.ket_luan not in khong_du and _du_de_so(cu) and _du_de_so(du_lieu)
	khac = noi_khac_lan_truoc(cu, du_lieu) if truoc.so_duoc else {}
	if not _doc_duoc_so(item.so_luu_hanh):
		truoc.tep = None
	truoc.khac = [
		{
			"muc": muc,
			"cu": bo[:SO_DONG_KHAC],
			"moi": them[:SO_DONG_KHAC],
			"so_cu": len(bo),
			"so_moi": len(them),
		}
		for muc, (bo, them) in khac.items()
	]
	return truoc


def _du_de_so(du_lieu: dict) -> bool:
	"""`du_lieu` của một lần tra có đủ phần để so: thiếu thì mọi mục đều thành "khác"."""
	phu_luc = du_lieu.get("phu_luc")
	return (
		bool(du_lieu.get("ten")) and isinstance(phu_luc, list) and all(isinstance(d, dict) for d in phu_luc)
	)


def _lich_su_tra(item_code: str) -> list[dict]:
	"""Các lần tra VIMDA của mặt hàng, mới trước."""
	dong = frappe.get_all(
		KET_QUA_TRA,
		{"mat_hang": item_code},
		[
			"name",
			"thoi_diem",
			"ket_luan",
			"trang_thai_vimda",
			"can_doc_file_goc",
			"url",
			"tep",
			"quyet_dinh",
			"nguoi_duyet",
			"truong_lech",
			"so_luu_hanh",
		],
		order_by="creation desc",
		limit=SO_LAN_TRA,
	)
	so_doc_duoc = {so for so in {d.so_luu_hanh for d in dong} if _doc_duoc_so(so)}
	for d in dong:
		if d.pop("so_luu_hanh") not in so_doc_duoc:
			d.tep = None
		cac_truong = {c.get("truong") for c in _cac_dict(_doc_json(d.pop("truong_lech"), list))}
		d.canh_bao = [cb for cb in (CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI) if cb in cac_truong]
	return dong


def _so_sanh(item: dict, so: dict, ket_qua: dict) -> list[dict]:
	"""Hai cột ERP và VIMDA; trường lệch lấy nguyên giá trị ghi lúc đối chiếu."""
	erp = {
		"ma": item.default_manufacturer_part_no,
		"ten": item.item_name,
		"model": item.tbyt_model,
		"chu_so_huu": so.get("chu_so_huu") or item.default_item_manufacturer,
		"co_so_san_xuat": item.tbyt_co_so_san_xuat,
		"loai": so.get("phan_loai") or item.phan_loai_tbyt,
	}
	lech = {}
	for d in ket_qua.truong_lech:
		if d.get("truong") in CANH_BAO:
			continue  # không phải trường lệch, đã nằm ở `canh_bao`
		lech.setdefault(cstr(d.get("truong")), []).append(d)

	dong = []
	for truong, khoa in TRUONG_SO_SANH.items():
		if truong in lech:
			dong.extend(_dong_lech(truong, d) for d in lech.pop(truong))
			continue
		vimda = ket_qua.phan_loai_vimda if truong == "loai" else ket_qua.dong_phu_luc.get(khoa)
		dong.append(
			{
				"truong": truong,
				"erp": erp[truong],
				# Số chưa ghi chủ sở hữu thì cột ERP là hãng sản xuất: trang phải nói rõ.
				"erp_la_hang": truong == "chu_so_huu" and bool(erp[truong]) and not so.get("chu_so_huu"),
				"vimda": _chu(vimda),
				"ghi_chu": None,
				"lech": False,
			}
		)
	for truong, cac_dong in lech.items():  # trường mà trang này chưa biết: vẫn phải cho thấy
		dong.extend(_dong_lech(truong, d) for d in cac_dong)
	return dong


def _dong_lech(truong: str, d: dict) -> dict:
	return {
		"truong": truong,
		"erp": _chu(d.get("erp")),
		"erp_la_hang": bool(d.get("erp_la_hang")),
		"vimda": _chu(d.get("vimda")),
		"ghi_chu": cau_ly_do.dich(_chu(d.get("ghi_chu"))),
		"lech": True,
	}


def _chu(gia_tri) -> str:
	return ", ".join(cstr(g) for g in gia_tri) if isinstance(gia_tri, list) else cstr(gia_tri)


def _cac_dict(gia_tri) -> list[dict]:
	return [d for d in gia_tri if isinstance(d, dict)] if isinstance(gia_tri, list) else []


def _doc_json(chuoi: str | None, kieu: type):
	try:
		gia_tri = json.loads(chuoi or "null")
	except ValueError:
		gia_tri = None
	return gia_tri if isinstance(gia_tri, kieu) else kieu()


def _ket_luan_phan_loai_gan_nhat(item_code: str) -> dict | None:
	dong = frappe.get_all(
		"TBYT Classification",
		{"mat_hang": item_code, "ket_luan": ("is", "set")},
		["ket_luan", "nhom", "loai", "may_chu", "ly_do", "cau_hoi", "nguoi", "thoi_diem"],
		order_by="creation desc",
		limit=1,
	)
	return dong[0] if dong else None


def _kiem_quyen_xem() -> None:
	# Không dùng `frappe.only_for`: hàm đó bỏ qua kiểm tra khi chạy test.
	if VAI_TRO_DUYET not in frappe.get_roles():
		frappe.throw(
			_("Only users with the {0} role can view this queue.").format(_(VAI_TRO_DUYET)),
			frappe.PermissionError,
		)
