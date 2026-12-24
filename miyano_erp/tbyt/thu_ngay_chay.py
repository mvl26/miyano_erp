# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Thư của Ngày chạy: đơn đang mở có mặt hàng bị chặn (FR-15 điểm 4), và báo khi không kích hoạt được."""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.core.doctype.custom_role.custom_role import get_custom_allowed_roles
from frappe.utils import cint, get_url, getdate, strip_html, today

from miyano_erp.tbyt import thu
from miyano_erp.tbyt.cai_dat import CAI_DAT, doc_ngay_chay, don_cho_duyet
from miyano_erp.tbyt.thu_hang_ngay import _bang, _doan, _ghi_bo_qua, _link, _ngay
from miyano_erp.tbyt.yeu_cau_ncc import NGON_NGU_THU

BAO_CAO = "San Sang Ngay Chay TBYT"
SO_DONG_TOI_DA = 200  # mỗi loại đơn


def gui_danh_sach_don(ngay) -> int:
	"""Người chính và người dự phòng của nhóm hàng đều nhận; mỗi người một thư gộp các nhóm của mình."""
	if not cint(frappe.db.get_single_value(CAI_DAT, "bat_email")):
		return 0
	dong = don_cho_duyet(ngay)
	nguoi_nhan = {nhom: thu.nguoi_nhan(nhom) for nhom in dict.fromkeys(d.item_group for d in dong)}
	theo_nguoi, khong_ai = {}, {}
	for d in dong:
		nhan = nguoi_nhan[d.item_group]
		cac_email = [email for email in (nhan["to"], *nhan["cc"]) if email]
		if not cac_email:
			khong_ai[d.item_group] = None
		for email in cac_email:
			theo_nguoi.setdefault(email, []).append(d)
	if khong_ai:
		_ghi_bo_qua("TBYT: nhóm hàng không có ai nhận danh sách đơn của Ngày chạy", list(khong_ai))
	return sum(
		thu.gui([email], *_thu_danh_sach(cua_nguoi, ngay, email)) for email, cua_nguoi in theo_nguoi.items()
	)


def _thu_danh_sach(dong: list[dict], ngay, email: str) -> tuple[str, str]:
	lang = NGON_NGU_THU
	user = frappe.db.get_value("User", {"email": email, "enabled": 1}, "name")
	so_don = len({(d.loai, d.name) for d in dong})
	tieu_de = _("[SLH-TBYT] Go-live on {0}: {1} open orders with blocked items", lang=lang).format(
		_ngay(ngay), so_don
	)
	phan = [
		_doan(
			_(
				"The medical device control is now active. The items in these open orders cannot be bought (purchase orders) or sold (sales orders) yet. The Control Status column shows why. Please handle them first.",
				lang=lang,
			)
		)
	]
	for loai, ten_loai, doi_tac, ten_doi_tac in (
		("Purchase Order", _("Purchase Order", lang=lang), "Supplier", _("Supplier", lang=lang)),
		("Sales Order", _("Sales Order", lang=lang), "Customer", _("Customer", lang=lang)),
	):
		cua_loai = [d for d in dong if d.loai == loai]
		if cua_loai:
			duoc_xem = bool(user) and frappe.has_permission(doi_tac, "read", user=user)
			phan.append(_doan(ten_loai) + _bang_don(cua_loai, ten_doi_tac if duoc_xem else None))
	if user and _mo_duoc_bao_cao(user):
		phan.append(
			_link(
				get_url(f"/app/query-report/{quote(BAO_CAO)}"),
				_("Open the go-live readiness report", lang=lang),
			)
		)
	return tieu_de, "".join(phan)


def _bang_don(dong: list[dict], ten_doi_tac: str | None) -> str:
	"""Bảng đơn của một loại. `ten_doi_tac` là None khi người nhận không đọc được NCC, khách hàng."""
	lang = NGON_NGU_THU
	cot = [
		(_("Order Number", lang=lang), lambda d: d.name),
		(_("Order Date", lang=lang), lambda d: _ngay(d.ngay)),
		(_("Order Status", lang=lang), lambda d: _ten_trang_thai(d.trang_thai)),
		(_("Item Code", lang=lang), lambda d: d.item_code),
		(_("Item Name", lang=lang), lambda d: d.item_name),
		(_("Item Group", lang=lang), lambda d: d.item_group),
		(_("Control Status", lang=lang), _trang_thai_va_ly_do),
	]
	if ten_doi_tac:
		cot.insert(1, (ten_doi_tac, lambda d: d.doi_tac))
	return _bang(
		[ten for ten, _lay in cot], [[lay(d) for _ten, lay in cot] for d in dong[:SO_DONG_TOI_DA]], len(dong)
	)


def _mo_duoc_bao_cao(user: str) -> bool:
	"""Như `Report.is_permitted` và `query_report`, nhưng cho `user` chứ không cho người đang đăng nhập."""
	if not frappe.db.exists("Report", BAO_CAO):
		return False
	vai_tro = get_custom_allowed_roles("report", BAO_CAO) or frappe.get_all(
		"Has Role", filters={"parenttype": "Report", "parent": BAO_CAO}, pluck="role"
	)
	if vai_tro and not set(vai_tro) & set(frappe.get_roles(user)):
		return False
	return bool(frappe.has_permission("Item", "report", user=user))


def _trang_thai_va_ly_do(d: dict) -> str:
	"""Trạng thái kiểm soát, kèm lý do khi mặt hàng bị chặn vì cờ tay hoặc số bị thu hồi."""
	lang = NGON_NGU_THU
	if d.chan.tat_den:
		cau = _("Purchase off until {0}", lang=lang) if d.co == "mua" else _("Sales off until {0}", lang=lang)
		return f"{d.kiem_soat}; {cau.format(_ngay(d.chan.tat_den))}"
	if d.chan.bi_thu_hoi:
		return f"{d.kiem_soat}; {_('Marketing authorization revoked', lang=lang)}"
	return d.kiem_soat


def _ten_trang_thai(trang_thai: str) -> str:
	return _(trang_thai, lang=NGON_NGU_THU)


def bao_job_dem_hong(ly_do: str, chi_tiet: str) -> None:
	"""Tác vụ nền do `co_mua_ban.tac_vu_hang_dem` xếp khi hỏng: ghi Error Log; đã tới Ngày chạy mà chưa
	kích hoạt thì gửi thư cho người nhận mặc định, không có thì người duyệt.

	Chờ khoá Settings rồi mới xét gửi thư: trong lúc đó có người đã kích hoạt được, hoặc đã bỏ Ngày
	chạy, thì thôi.
	"""
	frappe.log_error(title="TBYT: tác vụ đêm kích hoạt, tính cờ mua bán bị lỗi", message=chi_tiet)
	ngay_chay, da_kich_hoat = doc_ngay_chay()
	if da_kich_hoat or not ngay_chay or ngay_chay > getdate(today()):
		return

	lang = NGON_NGU_THU
	mac_dinh = frappe.db.get_single_value(CAI_DAT, "nguoi_nhan_mac_dinh")
	thu.gui(
		list(thu.email_con_lam([mac_dinh]).values()) or thu.email_nguoi_duyet(),
		_("[SLH-TBYT] The control could not be activated on {0}", lang=lang).format(_ngay(today())),
		_doan(
			_(
				"The Go-live Date is {0} but the medical device control is still off. Items that are not cleared can still be bought and sold.",
				lang=lang,
			).format(_ngay(ngay_chay))
		)
		+ _doan(_("Reason: {0}", lang=lang).format(strip_html(ly_do)))
		+ _doan(
			_(
				"The system tries again every night. After fixing the cause, a System Manager can open TBYT Settings and press the Activate Now button.",
				lang=lang,
			)
		)
		+ _link(get_url("/app/tbyt-settings"), _("Open TBYT Settings", lang=lang)),
	)
