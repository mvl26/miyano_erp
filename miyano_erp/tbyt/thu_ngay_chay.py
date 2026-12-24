# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Thư của Ngày chạy: đơn đang mở có mặt hàng chưa duyệt (FR-15 điểm 4), và báo khi không kích hoạt được."""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import cint, get_url, getdate, strip_html, today

from miyano_erp.tbyt import thu
from miyano_erp.tbyt.cai_dat import CAI_DAT, doc_ngay_chay, don_cho_duyet
from miyano_erp.tbyt.thu_hang_ngay import _doan, _ghi_bo_qua, _link, _ngay
from miyano_erp.tbyt.yeu_cau_ncc import NGON_NGU_THU

BAO_CAO = "San Sang Ngay Chay TBYT"
SO_DONG_TOI_DA = 200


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
	return sum(thu.gui([email], *_thu_danh_sach(cua_nguoi, ngay)) for email, cua_nguoi in theo_nguoi.items())


def _thu_danh_sach(dong: list[dict], ngay) -> tuple[str, str]:
	lang = NGON_NGU_THU
	so_don = len({(d.loai, d.name) for d in dong})
	tieu_de = _("[SLH-TBYT] Go-live on {0}: {1} open orders with items not yet cleared", lang=lang).format(
		_ngay(ngay), so_don
	)
	ten_loai = {
		"Purchase Order": _("Purchase Order", lang=lang),
		"Sales Order": _("Sales Order", lang=lang),
	}
	trong_bang = dong[:SO_DONG_TOI_DA]
	phan = [
		_doan(
			_(
				"The medical device control is now active. These open orders have items that are not cleared yet. Please get these items approved first.",
				lang=lang,
			)
		),
		thu.bang_html(
			[
				_("Order Type", lang=lang),
				_("Order Number", lang=lang),
				_("Supplier or Customer", lang=lang),
				_("Order Date", lang=lang),
				_("Order Status", lang=lang),
				_("Item Code", lang=lang),
				_("Item Name", lang=lang),
				_("Item Group", lang=lang),
				_("Control Status", lang=lang),
			],
			[
				[
					ten_loai[d.loai],
					d.name,
					d.doi_tac,
					_ngay(d.ngay),
					_ten_trang_thai(d.trang_thai),
					d.item_code,
					d.item_name,
					d.item_group,
					d.kiem_soat,
				]
				for d in trong_bang
			],
		),
	]
	if len(dong) > len(trong_bang):
		phan.append(
			_doan(_("{0} more rows are not listed here.", lang=lang).format(len(dong) - len(trong_bang)))
		)
	phan.append(
		_link(
			get_url(f"/app/query-report/{quote(BAO_CAO)}"), _("Open the go-live readiness report", lang=lang)
		)
	)
	return tieu_de, "".join(phan)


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
				"The system tries again every night. After fixing the cause, a System Manager can set the Go-live Date in TBYT Settings to today to activate it now.",
				lang=lang,
			)
		)
		+ _link(get_url("/app/tbyt-settings"), _("Open TBYT Settings", lang=lang)),
	)
