# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email khi trạng thái mặt hàng thay đổi (FR-19, SRS mục 7).

Hai loại thư: gửi ngay khi một mặt hàng bị Tạm ngưng (T09) hoặc về Chờ NCC do tra lại (T12), và thư
gộp cuối lượt tra đêm, mỗi nhóm hàng một thư. Thư nằm trong giao dịch của người gọi: giao dịch bị lùi
thì thư cũng mất, làm lại thì xếp lại đúng một lần.

Người không đọc được NCC, khách hàng thì nhận bản không có tên đối tác. Vì vậy một sự kiện có thể
thành vài thư, mỗi người vẫn chỉ nhận một.
"""

import hashlib
import json
from collections.abc import Callable
from datetime import date

import frappe
from frappe import _
from frappe.utils import (
	add_days,
	cint,
	cstr,
	escape_html,
	format_datetime,
	get_url,
	get_url_to_form,
	getdate,
	now,
)

from miyano_erp.miyano_material_code.default_supplier import get_default_supplier
from miyano_erp.tbyt import ho_so_ncc, thu
from miyano_erp.tbyt.cai_dat import dang_kiem_soat, don_dang_mo
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_REVOKED,
	AUTH_STATUS_VALID,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	YC_NHAP,
)
from miyano_erp.tbyt.doi_chieu import TAC_VU_TRA_LAI
from miyano_erp.tbyt.don_hang import SO_NGAY_CANH_BAO
from miyano_erp.tbyt.thu_hang_ngay import TRONG, _bang, _doan, _ghi_bo_qua, _link, _ngay, _so_luu_hanh
from miyano_erp.tbyt.trang_thai import lam_rieng
from miyano_erp.tbyt.yeu_cau_ncc import (
	KET_QUA_TRA,
	NGON_NGU_THU,
	SO_LUU_HANH,
	YEU_CAU,
	_ket_qua_gan_nhat,
	dang_mo,
)

MA_GUI_NGAY = ("T09", "T12")
SO_NGAY_BAO_TRUOC = 30  # FR-12 điểm 2
THU_HAI = 0
SO_DONG_TOI_DA = 200  # mỗi bảng
SO_DON_MOI_DONG = 20
# `parent` của các dòng DefaultValue ghi những dòng đã báo trong đêm gần nhất, mỗi nhóm hàng một dòng.
DA_BAO = "tbyt_thu_tong_hop_dem"

DUYET_LAI, SAP_HET_HAN, CBMB, QUA_HAN = "duyet_lai", "sap_het_han", "cbmb", "qua_han"


# --- Một mặt hàng, gửi ngay ---


def khi_chuyen(item_code: str, ma: str, tu: str, den: str, ly_do: str | None) -> None:
	"""Gọi từ `trang_thai.chuyen`, trong savepoint riêng, khi `ma` thuộc `MA_GUI_NGAY`."""
	if not thu.dang_bat():
		return
	ket_qua = _ket_qua_gan_nhat(item_code, ma)
	tra = (
		frappe.db.get_value(KET_QUA_TRA, ket_qua, ["url", "bi_thu_hoi", "ma_ho_so"], as_dict=True)
		if ket_qua
		else frappe._dict()
	)
	ly_do = cstr(ly_do)
	if cint(tra.bi_thu_hoi) and tra.ma_ho_so:
		cau = _("Dossier {0} is on the list of revoked documents on VIMDA.", lang=NGON_NGU_THU)
		ly_do = f"{ly_do}. {cau.format(tra.ma_ho_so)}"
	gui_mot_mat_hang(item_code, ma, tu, den, ly_do, tra.url)


def gui_mot_mat_hang(item_code: str, ma: str, tu: str, den: str, ly_do: str, link: str | None) -> bool:
	"""Thư báo mặt hàng vừa chuyển từ `tu` sang `den`; `link` là trang bằng chứng trên VIMDA.

	Trả False khi `bat_email` tắt, không còn ai nhận hoặc không xếp được thư.
	"""
	if not thu.dang_bat():
		return False
	item = frappe.db.get_value(
		"Item", item_code, ["name", "item_name", "item_group", "so_luu_hanh"], as_dict=True
	)
	nhan = thu.nguoi_nhan(item.item_group)
	if not nhan["to"]:
		_ghi_khong_ai_nhan(item.item_group)
		return False

	so = _so_luu_hanh([item_code]).get(item_code, TRONG)
	don = don_dang_mo([item_code])
	luc = format_datetime(now(), "dd/MM/yyyy HH:mm")
	ncc = _ten_ncc(get_default_supplier(item_code))
	# Đúng mẫu tiêu đề ở SRS mục 7, không có chữ nào cần dịch ngoài tên trạng thái.
	tieu_de = f"[SLH-TBYT] {_(den, lang=NGON_NGU_THU)} – {item_code} – {so}"

	def soan(xem_ncc: bool, xem_khach: bool) -> str:
		lang = NGON_NGU_THU
		thong_tin = [
			(_("Item Code", lang=lang), item_code),
			(_("Item Name", lang=lang), item.item_name),
			(_("Item Group", lang=lang), item.item_group),
			(_("Marketing Authorization Number", lang=lang), so),
			(_("Supplier", lang=lang), (ncc or TRONG) if xem_ncc else None),
			(_("Control Status", lang=lang), _buoc_chuyen(tu, den, ma)),
			(_("Occurred On", lang=lang), luc),
			(_("Reason", lang=lang), ly_do or TRONG),
		]
		phan = [
			"<ul>"
			+ "".join(f"<li>{escape_html(nhan)}: {escape_html(cstr(o))}</li>" for nhan, o in thong_tin if o)
			+ "</ul>"
		]
		if thu.la_link(link):
			phan.append(_link(link, _("Evidence Link", lang=lang)))
		phan.append(_phan_don(don, xem_ncc, xem_khach))
		phan.append(_phan_viec(item, ma, bool(don["don_mua"] or don["don_ban"]), nhan["to"], xem_ncc))
		return "".join(phan)

	return bool(_gui_theo_quyen(tieu_de, soan, [nhan["to"]], nhan["cc"], ("Item", item_code)))


def _phan_don(don: dict[str, list[dict]], xem_ncc: bool, xem_khach: bool) -> str:
	lang = NGON_NGU_THU
	phan = []
	for khoa, ten_loai, doi_tac in (
		("don_mua", _("Purchase Order", lang=lang), _("Supplier", lang=lang) if xem_ncc else None),
		("don_ban", _("Sales Order", lang=lang), _("Customer", lang=lang) if xem_khach else None),
	):
		cac_don = don[khoa]
		if not cac_don:
			continue
		cot = [
			_("Order Number", lang=lang),
			_("Order Date", lang=lang),
			_("Order Status", lang=lang),
			*([doi_tac] if doi_tac else []),
		]
		dong = [
			[d.name, _ngay(d.ngay), _ten(d.trang_thai), *([d.doi_tac] if doi_tac else [])]
			for d in cac_don[:SO_DONG_TOI_DA]
		]
		phan.append(_doan(ten_loai) + _bang(cot, dong, len(cac_don)))
	if phan:
		return _doan(_("Draft or open orders with this item:", lang=lang)) + "".join(phan)
	return _doan(_("No draft or open purchase or sales order has this item.", lang=lang))


def _phan_viec(item: dict, ma: str, co_don: bool, nguoi_lam: str, xem_ncc: bool) -> str:
	lang = NGON_NGU_THU
	viec_ncc, yeu_cau = _viec_voi_ncc(item.name, xem_ncc)
	cac_viec = [viec_ncc]
	if co_don:
		cac_viec.append(
			_(
				"Handle the orders above: remove this item, or hold them until the item is approved again.",
				lang=lang,
			)
		)
	thu_hoi = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, "trang_thai") == AUTH_STATUS_REVOKED
	if ma == "T09" and thu_hoi:
		cac_viec.append(_("Handle the remaining stock according to the revocation decision.", lang=lang))
	if not dang_kiem_soat():
		cac_viec.append(
			_(
				"The control is not active yet: the system still lets this item be bought and sold, so please stop it by hand.",
				lang=lang,
			)
		)
	phan = [
		_doan(_("What to do:", lang=lang)),
		"<ul>" + "".join(f"<li>{escape_html(viec)}</li>" for viec in cac_viec) + "</ul>",
		_doan(_("Person responsible: {0}", lang=lang).format(nguoi_lam)),
	]
	if yeu_cau:
		phan.append(
			_link(
				get_url_to_form(YEU_CAU, yeu_cau), _("Open supplier request {0}", lang=lang).format(yeu_cau)
			)
		)
	return "".join(phan)


def _viec_voi_ncc(item_code: str, xem_ncc: bool) -> tuple[str, str | None]:
	"""(việc cần làm với NCC, tên yêu cầu). Còn nháp thì phải gửi nháp, dù đã có yêu cầu khác gửi trước đó."""
	lang = NGON_NGU_THU
	nhap = frappe.db.get_value(
		YEU_CAU,
		{"mat_hang": item_code, "trang_thai": YC_NHAP},
		["name", "supplier"],
		as_dict=True,
		order_by="creation desc",
	)
	if nhap:
		ncc = _ten_ncc(nhap.supplier) if xem_ncc else None
		if ncc:
			return _("Send supplier request {0} to {1}.", lang=lang).format(nhap.name, ncc), nhap.name
		return _("Send supplier request {0}.", lang=lang).format(nhap.name), nhap.name
	da_gui = dang_mo(item_code)
	if da_gui:
		cau = _("Follow up on supplier request {0}, reply due by {1}.", lang=lang)
		return cau.format(da_gui.name, _ngay(da_gui.han_phan_hoi)), da_gui.name
	return _("Create a supplier request for this item.", lang=lang), None


# --- Gộp theo lượt tra đêm ---


def gui_tong_hop_dem(ngay: date, cbmb_moi_het: list[str], cbmb_van_het: list[str]) -> int:
	"""Thư gộp của lượt tra đêm `ngay` (ngày bắt đầu của đêm đó); trả số thư đã xếp.

	`cbmb_moi_het`, `cbmb_van_het` lấy từ `tac_vu_vimda.chay_tra_lai`. Các dòng khác đọc từ DB, nên lượt
	trước bị cắt trước khi gửi thì lần chạy lại trong đêm vẫn báo đủ.
	"""
	if not thu.dang_bat():
		return 0
	ngay = getdate(ngay)
	thu_hai = ngay.weekday() == THU_HAI
	# NCC vẫn hết hiệu lực được nhắc mỗi thứ Hai: đêm vừa chuyển có thể đã mất thư.
	cac_ncc = [*cbmb_moi_het, *(cbmb_van_het if thu_hai else [])]
	return gui_tong_hop(
		ngay,
		[
			*_dong_duyet_lai(ngay),
			*_dong_sap_het_han(ngay),
			*(_dong_cbmb(ngay, cac_ncc) if cac_ncc else []),
			*_dong_qua_han(ngay, thu_hai),
		],
	)


def gui_tong_hop(ngay, dong: list[dict]) -> int:
	"""Mỗi nhóm hàng một thư, có dòng T11 thì thêm người duyệt; trả số thư đã xếp.

	Mỗi dòng: `loai`, `nhom` (None nếu không thuộc nhóm nào), `mat_hang`, `ban_ghi_so`, `ten`, `ncc`
	(mã NCC), `so`, `trang_thai`, `luc`, `ly_do`, `viec`. Dòng đã báo trong cùng đêm thì bỏ. Nhóm nào lỗi
	thì có Error Log, các nhóm khác vẫn được gửi.
	"""
	if not dong or not thu.dang_bat():
		return 0
	theo_nhom = {}
	for d in dong:
		theo_nhom.setdefault(d["nhom"], []).append(d)
	so_thu = []
	for nhom, cua_nhom in theo_nhom.items():
		lam_rieng(
			f"TBYT: không gửi được email tổng hợp lượt tra: {nhom or 'chưa có nhóm hàng'}"[:140],
			lambda n=nhom, d=cua_nhom: so_thu.append(_gui_mot_nhom(getdate(ngay), n, d)),
		)
	return sum(so_thu)


def _gui_mot_nhom(ngay: date, nhom: str | None, dong: list[dict]) -> int:
	khoa = hashlib.sha256(cstr(nhom).encode()).hexdigest()[:32]  # tên nhóm có thể dài hơn ô `defkey`
	# Đọc có khoá: hai lượt chạy chồng thì lượt sau chờ, rồi thấy dấu của lượt trước.
	dau = json.loads(
		frappe.db.get_value("DefaultValue", {"parent": DA_BAO, "defkey": khoa}, "defvalue", for_update=True)
		or "{}"
	)
	da_bao = dau["dong"] if dau.get("ngay") == str(ngay) else []
	dong = [d for d in dong if _dau_cua(d) not in da_bao]
	if not dong:
		return 0

	nhan = thu.nguoi_nhan(nhom or "")
	cc = [*nhan["cc"], *(thu.email_nguoi_duyet() if any(d["loai"] == DUYET_LAI for d in dong) else [])]
	if not nhan["to"] and not cc:
		_ghi_khong_ai_nhan(nhom)
		return 0
	tieu_de = _("[SLH-TBYT] Summary of the check on {0} – {1}", lang=NGON_NGU_THU).format(
		_ngay(ngay), nhom or _("Not in any item group", lang=NGON_NGU_THU)
	)
	liet_ke = [_them_don_va_link(d) for d in dong[:SO_DONG_TOI_DA]]
	so_thu = _gui_theo_quyen(
		tieu_de, lambda *quyen: _soan_tong_hop(liet_ke, len(dong), *quyen), [nhan["to"]], cc
	)
	if so_thu:
		moi = {"ngay": str(ngay), "dong": [*da_bao, *map(_dau_cua, dong)]}
		frappe.defaults.set_default(khoa, json.dumps(moi), DA_BAO)
	return so_thu


def _dau_cua(dong: dict) -> str:
	chu = json.dumps([dong["loai"], dong["mat_hang"] or dong["ncc"], dong["so"]])
	return hashlib.sha256(chu.encode()).hexdigest()[:10]


def _them_don_va_link(dong: dict) -> dict:
	if not dong["mat_hang"]:
		return {**dong, "don": {"don_mua": [], "don_ban": []}, "link": None}
	url = frappe.get_all(
		KET_QUA_TRA,
		{"mat_hang": dong["mat_hang"], "so_luu_hanh": dong["ban_ghi_so"]},
		pluck="url",
		order_by="thoi_diem desc, creation desc",
		limit=1,
	)
	return {
		**dong,
		"don": don_dang_mo([dong["mat_hang"]]),
		"link": url[0] if url else None,
		"ncc": get_default_supplier(dong["mat_hang"]),
	}


def _soan_tong_hop(dong: list[dict], tong: int, xem_ncc: bool, xem_khach: bool) -> str:
	lang = NGON_NGU_THU
	su_kien = {
		DUYET_LAI: _("Needs re-approval", lang=lang),
		SAP_HET_HAN: _("Number expires in {0} days", lang=lang).format(SO_NGAY_BAO_TRUOC),
		CBMB: _("CBMB number of the supplier is not valid", lang=lang),
		QUA_HAN: _("Not checked for more than {0} days", lang=lang).format(SO_NGAY_CANH_BAO),
	}
	cot = [
		(_("Event", lang=lang, context="TBYT Alert Log"), lambda d: su_kien[d["loai"]]),
		(_("Item Code", lang=lang), lambda d: d["mat_hang"] or TRONG),
		(_("Item Name", lang=lang), lambda d: d["ten"] or TRONG),
		(_("Item Group", lang=lang), lambda d: d["nhom"] or TRONG),
		(_("Marketing Authorization Number", lang=lang), lambda d: d["so"] or TRONG),
		(_("Control Status", lang=lang), lambda d: d["trang_thai"]),
		(_("Occurred On", lang=lang), lambda d: d["luc"]),
		(_("Reason", lang=lang), lambda d: d["ly_do"]),
		(
			_("Evidence Link", lang=lang),
			lambda d: thu.Lien(d["link"], "VIMDA") if thu.la_link(d["link"]) else TRONG,
		),
		(_("Draft or Open Orders", lang=lang), lambda d: _cac_don(d["don"], xem_ncc, xem_khach)),
		(_("What to Do", lang=lang), lambda d: d["viec"]),
	]
	if xem_ncc:
		cot.insert(5, (_("Supplier", lang=lang), lambda d: _ten_ncc(d["ncc"]) or TRONG))
	bang = _bang([ten for ten, _lay in cot], [[lay(d) for _ten, lay in cot] for d in dong], tong)
	phan = [_doan(_("These items need attention after the nightly VIMDA check:", lang=lang)), bang]
	if any(d["loai"] == DUYET_LAI for d in dong):
		phan.append(_link(get_url("/app/hang-cho-duyet-tbyt"), _("Open the approval queue", lang=lang)))
	return "".join(phan)


def _cac_don(don: dict[str, list[dict]], xem_ncc: bool, xem_khach: bool) -> str:
	"""Một dòng chữ: số đơn (đối tác, ngày, trạng thái); …"""
	cac_don = [(d, xem_ncc) for d in don["don_mua"]] + [(d, xem_khach) for d in don["don_ban"]]
	chu = [
		f"{d.name} ({', '.join([*([d.doi_tac] if xem else []), _ngay(d.ngay), _ten(d.trang_thai)])})"
		for d, xem in cac_don[:SO_DON_MOI_DONG]
	]
	if len(cac_don) > SO_DON_MOI_DONG:
		con_lai = len(cac_don) - SO_DON_MOI_DONG
		chu.append(_("{0} more rows are not listed here.", lang=NGON_NGU_THU).format(con_lai))
	return "; ".join(chu) or TRONG


# --- Các dòng của thư gộp ---


def _dong_duyet_lai(ngay: date) -> list[dict]:
	"""T11 của đêm `ngay` còn chờ duyệt lại."""
	nhat_ky = {
		log.mat_hang: log
		for log in frappe.get_all(
			"TBYT Status Log",
			# Từ trưa: sáng sớm ngày `ngay` là của đêm trước.
			{"ma_chuyen": "T11", "tac_vu": TAC_VU_TRA_LAI, "creation": (">=", f"{ngay} 12:00:00")},
			["mat_hang", "tu", "den", "ly_do", "creation"],
			order_by="creation",
		)
	}
	viec = _("Approver: review the change, then choose Still Compliant or Not Compliant.", lang=NGON_NGU_THU)
	cac_dong = _dong_mat_hang(
		DUYET_LAI,
		ngay,
		{"name": ("in", list(nhat_ky)), "tbyt_trang_thai": TT_DU_DIEU_KIEN, "tbyt_can_duyet_lai": 1},
	)
	for dong in cac_dong:
		log = nhat_ky[dong["mat_hang"]]
		dong.update(
			trang_thai=_buoc_chuyen(log.tu, log.den, "T11"),
			luc=format_datetime(log.creation, "dd/MM/yyyy HH:mm"),
			ly_do=log.ly_do or TRONG,
			viec=viec,
		)
	return cac_dong


def _dong_sap_het_han(ngay: date) -> list[dict]:
	"""Mặt hàng dùng số có thời hạn còn đúng `SO_NGAY_BAO_TRUOC` ngày, kể cả đang chờ tra."""
	het_han = add_days(ngay, SO_NGAY_BAO_TRUOC)
	cac_so = frappe.get_all(
		SO_LUU_HANH,
		{"trang_thai": AUTH_STATUS_VALID, "khong_thoi_han": 0, "ngay_het_han": het_han},
		pluck="name",
	)
	lang = NGON_NGU_THU
	ly_do = _("The number expires on {0}. The items using it are suspended on that date.", lang=lang)
	viec = _("Person in charge: ask the supplier for a renewed or new number before {0}.", lang=lang)
	return [
		{**dong, "ly_do": ly_do.format(_ngay(het_han)), "viec": viec.format(_ngay(het_han))}
		for dong in _dong_mat_hang(
			SAP_HET_HAN,
			ngay,
			{"so_luu_hanh": ("in", cac_so), "tbyt_trang_thai": ("in", (TT_DU_DIEU_KIEN, TT_CHO_TRA))},
		)
	]


def _dong_qua_han(ngay: date, thu_hai: bool) -> list[dict]:
	"""Mặt hàng đang bán mà lần tra được gần nhất đã quá 30 ngày: đêm đầu tiên vượt hạn, rồi mỗi thứ Hai.

	Đọc sau khi lượt tra xong, nên mặt hàng vừa tra được không còn ở đây.
	"""
	dem_dau = add_days(ngay, -SO_NGAY_CANH_BAO - 1)
	loc = {"tbyt_trang_thai": TT_DU_DIEU_KIEN, "tbyt_ngay_tra": ("<=" if thu_hai else "=", dem_dau)}
	dong = _dong_mat_hang(QUA_HAN, ngay, loc)
	if thu_hai:  # chưa tra lần nào thì không có đêm đầu tiên
		dong += _dong_mat_hang(QUA_HAN, ngay, {**loc, "tbyt_ngay_tra": ("is", "not set")})
	lang = NGON_NGU_THU
	da_tra = _("Last checked on VIMDA on {0}.", lang=lang)
	chua_tra = _("The marketing authorization has not been checked on VIMDA yet.", lang=lang)
	viec = _(
		"Person in charge: check the number on VIMDA by hand, and tell the system administrator if it keeps failing.",
		lang=lang,
	)
	return [
		{**d, "ly_do": da_tra.format(_ngay(d["ngay_tra"])) if d["ngay_tra"] else chua_tra, "viec": viec}
		for d in dong
	]


def _dong_cbmb(ngay: date, cac_ncc: list[str]) -> list[dict]:
	"""Mỗi NCC một dòng ở từng nhóm hàng của NCC đó; không có nhóm nào thì vào thư của người mặc định."""
	lang = NGON_NGU_THU
	ly_do = _(
		"CBMB number {0} of the supplier is no longer valid on VIMDA. Its items are not suspended.", lang=lang
	)
	viec = _("Person in charge: ask the supplier for a valid CBMB number.", lang=lang)
	return [
		{
			"loai": CBMB,
			"nhom": nhom,
			"mat_hang": None,
			"ban_ghi_so": None,
			"ten": None,
			"ncc": ncc["supplier"],
			"so": ncc["so_cbmb"],
			"trang_thai": TRONG,
			"luc": _ngay(ngay),
			"ly_do": ly_do.format(ncc["so_cbmb"]),
			"viec": viec,
		}
		for ncc in ho_so_ncc.cbmb_het_hieu_luc(cac_ncc)
		for nhom in ncc["nhom_hang"] or [None]
	]


def _dong_mat_hang(loai: str, ngay: date, loc: dict) -> list[dict]:
	"""Phần chung của các dòng mặt hàng đang dùng khớp `loc`, lâu chưa tra nhất đi trước."""
	mat_hang = frappe.get_all(
		"Item",
		{"disabled": 0, **loc},
		["name", "item_name", "item_group", "tbyt_trang_thai", "tbyt_ngay_tra", "so_luu_hanh"],
		order_by="tbyt_ngay_tra, name",
	)
	so = _so_luu_hanh([item.name for item in mat_hang]) if mat_hang else {}
	return [
		{
			"loai": loai,
			"nhom": item.item_group,
			"mat_hang": item.name,
			"ban_ghi_so": item.so_luu_hanh,
			"ten": item.item_name,
			"ncc": None,  # `_them_don_va_link` điền cho các dòng được liệt kê
			"so": so.get(item.name),
			"trang_thai": _ten(item.tbyt_trang_thai),
			"luc": _ngay(ngay),
			"ngay_tra": item.tbyt_ngay_tra,
		}
		for item in mat_hang
	]


# --- Dùng chung ---


def _gui_theo_quyen(
	tieu_de: str,
	soan: Callable[[bool, bool], str],
	to: list[str | None],
	cc: list[str],
	tham_chieu: tuple[str, str] | None = None,
) -> int:
	"""Gửi mỗi người một thư, chung thư với người cùng quyền; trả số thư đã xếp.

	`soan(xem_ncc, xem_khach)` dựng nội dung theo quyền đọc NCC, khách hàng của người nhận.
	"""
	theo_quyen = {}
	for vai, cac_email in enumerate((to, cc)):
		for dia_chi in filter(None, cac_email):
			theo_quyen.setdefault(_quyen_xem_doi_tac(dia_chi), ([], []))[vai].append(dia_chi)
	return sum(
		thu.gui(chinh or ban_sao, tieu_de, soan(*quyen), cc=ban_sao, tham_chieu=tham_chieu)
		for quyen, (chinh, ban_sao) in theo_quyen.items()
	)


def _quyen_xem_doi_tac(dia_chi: str) -> tuple[bool, bool]:
	user = frappe.db.get_value("User", {"email": dia_chi, "enabled": 1}, "name")
	return tuple(
		bool(user) and bool(frappe.has_permission(loai, "read", user=user))
		for loai in ("Supplier", "Customer")
	)


def _ghi_khong_ai_nhan(nhom: str | None) -> None:
	_ghi_bo_qua("TBYT: nhóm hàng không có ai nhận email cảnh báo", [nhom or "chưa có nhóm hàng"])


def _ten_ncc(supplier: str | None) -> str | None:
	return (supplier and frappe.db.get_value("Supplier", supplier, "supplier_name")) or supplier


def _buoc_chuyen(tu: str, den: str, ma: str) -> str:
	return f"{_ten(tu)} → {_ten(den)} ({ma})"


def _ten(trang_thai: str) -> str:
	return _(trang_thai, lang=NGON_NGU_THU)
