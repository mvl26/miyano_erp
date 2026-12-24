# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email khi trạng thái mặt hàng thay đổi (FR-19, SRS mục 7).

Ba loại thư: gửi ngay khi một mặt hàng bị Tạm ngưng (T09) hoặc về Chờ NCC do tra lại (T12); thư gộp
cuối lượt tra đêm; thư báo số sắp hết hạn của tác vụ hằng ngày, không cần bật tra VIMDA. Hai loại sau
gửi mỗi nhóm hàng một thư. Thư nằm trong giao dịch của người gọi: giao dịch bị lùi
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
DAU_TOI_DA = 60_000  # ô `defvalue` là Text, chứa được 65.535 byte
# `parent` của các dòng DefaultValue ghi những dòng đã báo trong đêm gần nhất, mỗi bản thư (nhóm hàng,
# quyền xem đối tác) một dòng: bản nào không xếp được thì chạy lại trong đêm chỉ gửi bù bản đó.
DA_BAO = "tbyt_thu_tong_hop_dem"

DUYET_LAI, SAP_HET_HAN, CBMB, QUA_HAN = "duyet_lai", "sap_het_han", "cbmb", "qua_han"


# --- Một mặt hàng, gửi ngay ---


def khi_chuyen(item_code: str, ma: str, tu: str, den: str, ly_do: str | None) -> None:
	"""Gọi từ `trang_thai.chuyen`, trong savepoint riêng, khi `ma` thuộc `MA_GUI_NGAY`.

	Chờ khoá quá giờ ở đây thì mất thư, có Error Log, mặt hàng vẫn chuyển trạng thái. Cố ý: chặn mua bán
	quan trọng hơn thư, làm lại cả việc chuyển chỉ để gửi thư thì có thể mất cả hai.
	"""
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


def gui_tong_hop_dem(ngay: date, cbmb_moi_het: list[str]) -> int:
	"""Thư gộp của lượt tra đêm `ngay` (ngày bắt đầu của đêm đó); trả số thư đã xếp.

	`cbmb_moi_het` lấy từ `tac_vu_vimda.chay_tra_lai`. Các dòng khác đọc từ DB, nên lượt trước bị cắt
	trước khi gửi thì lần chạy lại trong đêm vẫn báo đủ.
	"""
	if not thu.dang_bat():
		return 0
	ngay = getdate(ngay)
	thu_hai = ngay.weekday() == THU_HAI
	# Thứ Hai nhắc mọi NCC đang hết hiệu lực, dù đêm nay có tra được không: đêm vừa chuyển có thể mất thư.
	cac_ncc = ho_so_ncc.cbmb_het_hieu_luc(None if thu_hai else cbmb_moi_het)
	return gui_tong_hop(
		ngay, [*_dong_duyet_lai(ngay), *_dong_cbmb(ngay, cac_ncc), *_dong_qua_han(ngay, thu_hai)]
	)


def gui_tong_hop(ngay, dong: list[dict]) -> int:
	"""Mỗi nhóm hàng một thư, có dòng T11 thì thêm người duyệt; trả số thư đã xếp.

	Mỗi dòng: `loai`, `nhom` (None nếu không thuộc nhóm nào), `mat_hang`, `ban_ghi_so`, `ten`, `ncc`
	(mã NCC), `so`, `trang_thai`, `luc`, `ly_do`, `viec`. Dòng đã báo trong cùng đêm thì bỏ. Nhóm nào lỗi
	thì có Error Log, các nhóm khác vẫn được gửi. Xung đột với phiên khác, kể cả chờ khoá quá giờ, thì
	ném ra: người gọi phải làm lại cả lượt gửi.
	"""
	if not dong or not thu.dang_bat():
		return 0
	from miyano_erp.tbyt.tac_vu_vimda import _cho_khoa_qua_gio_thi_lam_lai

	theo_nhom = {}
	for d in dong:
		theo_nhom.setdefault(d["nhom"], []).append(d)
	so_thu = []
	for nhom, cua_nhom in theo_nhom.items():
		lam_rieng(
			f"TBYT: không gửi được email tổng hợp lượt tra: {nhom or 'chưa có nhóm hàng'}"[:140],
			_cho_khoa_qua_gio_thi_lam_lai,
			lambda n=nhom, d=cua_nhom: so_thu.append(_gui_mot_nhom(getdate(ngay), n, d)),
		)
	return sum(so_thu)


def _gui_mot_nhom(ngay: date, nhom: str | None, dong: list[dict]) -> int:
	nhan = thu.nguoi_nhan(nhom or "")
	phu_trach = {*nhan["cc"], nhan["to"]}
	duyet = thu.email_nguoi_duyet() if any(d["loai"] == DUYET_LAI for d in dong) else []
	theo_quyen = _chia_theo_quyen([nhan["to"]], [*nhan["cc"], *duyet])
	if not theo_quyen:
		_ghi_khong_ai_nhan(nhom)
		return 0
	tieu_de = _("[SLH-TBYT] Summary of the check on {0} – {1}", lang=NGON_NGU_THU).format(
		_ngay(ngay), nhom or _("Not in any item group", lang=NGON_NGU_THU)
	)
	so_thu = 0
	for quyen, (to, cc) in theo_quyen.items():
		khoa, da_bao = _doc_dau(ngay, nhom, quyen)
		if da_bao is None:
			continue
		moi = [d for d in dong if _dau_cua(d) not in da_bao]
		if not any(d["loai"] == DUYET_LAI for d in moi):  # người chỉ duyệt không cần các dòng khác
			cc = [dia_chi for dia_chi in cc if dia_chi in phu_trach]
		if not moi or not (to or cc):
			continue
		liet_ke = [_them_don_va_link(d) for d in moi[:SO_DONG_TOI_DA]]
		if thu.gui(to or cc, tieu_de, _soan_tong_hop(liet_ke, len(moi), *quyen), cc=cc):
			_ghi_dau(khoa, ngay, [*da_bao, *map(_dau_cua, moi)])
			so_thu += 1
	return so_thu


def _doc_dau(ngay: date, nhom: str | None, quyen: tuple[bool, bool]) -> tuple[str, list[str] | None]:
	"""(khoá, dấu các dòng đã báo trong đêm `ngay`). None là coi như đã báo hết, xem `_ghi_dau`."""
	chu = json.dumps([cstr(nhom), *quyen])
	khoa = hashlib.sha256(chu.encode()).hexdigest()[:32]  # tên nhóm có thể dài hơn ô `defkey`
	# Đọc có khoá: hai lượt chạy chồng thì lượt sau chờ, rồi thấy dấu của lượt trước.
	dau = json.loads(
		frappe.db.get_value("DefaultValue", {"parent": DA_BAO, "defkey": khoa}, "defvalue", for_update=True)
		or "{}"
	)
	return khoa, dau["dong"] if dau.get("ngay") == str(ngay) else []


def _ghi_dau(khoa: str, ngay: date, dau: list[str]) -> None:
	"""Quá dài thì ghi None: thà bỏ dòng mới của lần chạy lại trong đêm còn hơn lỗi ghi dấu làm mất thư."""
	chu = json.dumps({"ngay": str(ngay), "dong": dau})
	if len(chu) > DAU_TOI_DA:
		chu = json.dumps({"ngay": str(ngay), "dong": None})
	frappe.defaults.set_default(khoa, chu, DA_BAO)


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


def _soan_tong_hop(
	dong: list[dict], tong: int, xem_ncc: bool, xem_khach: bool, mo_dau: str | None = None
) -> str:
	lang = NGON_NGU_THU
	su_kien = {
		DUYET_LAI: _("Needs re-approval", lang=lang),
		SAP_HET_HAN: _("Number is about to expire", lang=lang),
		CBMB: _("CBMB number of the supplier is not valid", lang=lang),
		QUA_HAN: _("Not checked for more than {0} days", lang=lang).format(SO_NGAY_CANH_BAO),
	}
	nho_nguoi_xem = _(
		"You cannot view suppliers: ask someone who can open the Supplier Dossier report which supplier this is.",
		lang=lang,
	)

	def viec(d):
		return f"{d['viec']} {nho_nguoi_xem}" if d["loai"] == CBMB and not xem_ncc else d["viec"]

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
		(_("What to Do", lang=lang), viec),
	]
	if xem_ncc:
		cot.insert(5, (_("Supplier", lang=lang), lambda d: _ten_ncc(d["ncc"]) or TRONG))
	bang = _bang([ten for ten, _lay in cot], [[lay(d) for _ten, lay in cot] for d in dong], tong)
	mo_dau = mo_dau or _("These items need attention after the nightly VIMDA check:", lang=lang)
	phan = [_doan(mo_dau), bang]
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


# --- Số sắp hết hạn, theo tác vụ hằng ngày ---


def gui_so_sap_het_han(ngay) -> int:
	"""Báo các số còn từ 1 tới `SO_NGAY_BAO_TRUOC` ngày là hết hạn, mỗi nhóm hàng một thư; trả số thư đã xếp.

	Mỗi (số, ngày hết hạn) báo một lần: `da_bao_het_han` trên bản ghi số giữ ngày hết hạn đã báo, ghi
	cùng giao dịch với thư, chỉ khi có thư đã xếp và mọi mặt hàng của số đã nằm trong bảng. Hôm trước không chạy, số mới duyệt còn dưới 30 ngày hay
	số chưa có mặt hàng nào dùng thì các ngày sau vẫn báo. Chỉ gọi qua `ghi_co_lam_lai`.
	"""
	from miyano_erp.tbyt.tac_vu_vimda import _cho_khoa_qua_gio_thi_lam_lai

	if not thu.dang_bat():
		return 0
	ngay = getdate(ngay)
	theo_nhom = {}
	for dong in _dong_sap_het_han(ngay, _cac_so_sap_het_han(ngay)):
		theo_nhom.setdefault(dong["nhom"], []).append(dong)
	so_thu, da_bao, bi_cat = [], {}, set()

	def gui(nhom, dong):
		so = _gui_nhom_sap_het_han(nhom, dong)
		if so:
			so_thu.append(so)
			xong, cat = _so_da_liet_ke(dong)
			da_bao.update(xong)
			bi_cat.update(cat)

	for nhom, dong in theo_nhom.items():
		lam_rieng(
			f"TBYT: không gửi được email số sắp hết hạn: {nhom}"[:140],
			_cho_khoa_qua_gio_thi_lam_lai,
			gui,
			nhom,
			dong,
		)
	for so, het_han in da_bao.items():
		if so not in bi_cat:
			frappe.db.set_value(SO_LUU_HANH, so, "da_bao_het_han", het_han, update_modified=False)
	return sum(so_thu)


def _so_da_liet_ke(dong: list[dict]) -> tuple[dict[str, date], set[str]]:
	"""({số có mọi dòng trong bảng: ngày hết hạn}, các số bị cắt bớt dòng) của thư một nhóm hàng.

	Số bị cắt chưa được đánh dấu, hôm sau báo tiếp. Riêng số đứng đầu bảng thì luôn tính là xong: một mình
	nó đã dài hơn bảng, để lại thì ngày nào cũng báo và chặn các số sau. Thư có ghi số dòng còn lại.
	"""
	bi_cat = {d["ban_ghi_so"] for d in dong[SO_DONG_TOI_DA:]} - {dong[0]["ban_ghi_so"]}
	return {d["ban_ghi_so"]: d["het_han"] for d in dong if d["ban_ghi_so"] not in bi_cat}, bi_cat


def _gui_nhom_sap_het_han(nhom: str, dong: list[dict]) -> int:
	nhan = thu.nguoi_nhan(nhom)
	if not nhan["to"] and not nhan["cc"]:
		_ghi_khong_ai_nhan(nhom)
		return 0
	mo_dau = _(
		"The marketing authorization numbers of these items expire within {0} days:", lang=NGON_NGU_THU
	).format(SO_NGAY_BAO_TRUOC)
	liet_ke = [_them_don_va_link(d) for d in dong[:SO_DONG_TOI_DA]]
	return _gui_theo_quyen(
		_("[SLH-TBYT] Marketing authorization number about to expire – {0}", lang=NGON_NGU_THU).format(nhom),
		lambda *quyen: _soan_tong_hop(liet_ke, len(dong), *quyen, mo_dau),
		[nhan["to"]],
		nhan["cc"],
	)


def _cac_so_sap_het_han(ngay: date) -> list[str]:
	"""Các số còn hiệu lực sắp hết hạn mà ngày hết hạn đó chưa báo."""
	return [
		so.name
		for so in frappe.get_all(
			SO_LUU_HANH,
			{
				"trang_thai": AUTH_STATUS_VALID,
				"khong_thoi_han": 0,
				"ngay_het_han": ("between", [add_days(ngay, 1), add_days(ngay, SO_NGAY_BAO_TRUOC)]),
			},
			["name", "ngay_het_han", "da_bao_het_han"],
			order_by="name",
		)
		if so.da_bao_het_han != so.ngay_het_han
	]


def _dong_sap_het_han(ngay: date, cac_so: list[str]) -> list[dict]:
	"""Mặt hàng dùng các số `cac_so`, kể cả đang chờ tra. Khoá và đọc lại số: người dùng có thể vừa gia hạn."""
	het_han = {}
	for so in cac_so:
		hien_tai = frappe.db.get_value(
			SO_LUU_HANH, so, ["trang_thai", "ngay_het_han", "da_bao_het_han"], as_dict=True, for_update=True
		)
		if (
			hien_tai
			and hien_tai.trang_thai == AUTH_STATUS_VALID
			and hien_tai.ngay_het_han
			and ngay < hien_tai.ngay_het_han <= getdate(add_days(ngay, SO_NGAY_BAO_TRUOC))
			and hien_tai.da_bao_het_han != hien_tai.ngay_het_han
		):
			het_han[so] = hien_tai.ngay_het_han
	if not het_han:
		return []
	lang = NGON_NGU_THU
	ly_do = _("The number expires on {0}. The items using it are suspended on that date.", lang=lang)
	viec = _("Person in charge: ask the supplier for a renewed or new number before {0}.", lang=lang)
	cac_dong = _dong_mat_hang(
		SAP_HET_HAN,
		ngay,
		{"so_luu_hanh": ("in", list(het_han)), "tbyt_trang_thai": ("in", (TT_DU_DIEU_KIEN, TT_CHO_TRA))},
	)
	for dong in cac_dong:
		han = het_han[dong["ban_ghi_so"]]
		dong.update(het_han=han, ly_do=ly_do.format(_ngay(han)), viec=viec.format(_ngay(han)))
	return sorted(cac_dong, key=lambda d: (d["het_han"], d["ban_ghi_so"]))  # xem `_so_da_liet_ke`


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
	if not nhat_ky:
		return []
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


def _dong_qua_han(ngay: date, thu_hai: bool) -> list[dict]:
	"""Mặt hàng đang bán mà lần tra được gần nhất đã quá 30 ngày: đêm đầu tiên vượt hạn, rồi mỗi thứ Hai.

	Đọc sau khi lượt tra xong, nên mặt hàng vừa tra được không còn ở đây. Chưa tra lần nào thì không có đêm
	đầu tiên, chỉ báo thứ Hai: `<=` của Frappe coi ngày trống là 0001-01-01 nên đã gồm các mặt hàng đó.
	"""
	dem_dau = add_days(ngay, -SO_NGAY_CANH_BAO - 1)
	loc = {"tbyt_trang_thai": TT_DU_DIEU_KIEN, "tbyt_ngay_tra": ("<=" if thu_hai else "=", dem_dau)}
	dong = _dong_mat_hang(QUA_HAN, ngay, loc)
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


def _dong_cbmb(ngay: date, cac_ncc: list[dict]) -> list[dict]:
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
		for ncc in cac_ncc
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
	return sum(
		thu.gui(chinh or ban_sao, tieu_de, soan(*quyen), cc=ban_sao, tham_chieu=tham_chieu)
		for quyen, (chinh, ban_sao) in _chia_theo_quyen(to, cc).items()
	)


def _chia_theo_quyen(
	to: list[str | None], cc: list[str]
) -> dict[tuple[bool, bool], tuple[list[str], list[str]]]:
	"""`{(xem được NCC, xem được khách hàng): (to, cc)}`."""
	theo_quyen = {}
	for vai, cac_email in enumerate((to, cc)):
		for dia_chi in filter(None, cac_email):
			theo_quyen.setdefault(_quyen_xem_doi_tac(dia_chi), ([], []))[vai].append(dia_chi)
	return theo_quyen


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
