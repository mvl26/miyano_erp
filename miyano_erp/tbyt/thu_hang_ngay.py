# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email tổng hợp 08:00 ngày làm việc (FR-19): việc chờ người duyệt, yêu cầu NCC quá hạn phản hồi.

Cả lượt nằm trong một giao dịch, do scheduler commit: thư và dấu "đã gửi hôm nay" cùng có hoặc cùng
mất, nên chạy lại trong ngày chỉ gửi bù phần chưa gửi được.
"""

import json
from datetime import date
from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import cint, escape_html, formatdate, get_url, get_url_to_list, getdate, today

from miyano_erp.tbyt import thu
from miyano_erp.tbyt.cai_dat import CAI_DAT, doc_ngay_chay
from miyano_erp.tbyt.constants import YC_DA_GUI
from miyano_erp.tbyt.ngay_lam_viec import la_ngay_lam_viec, ngay_nghi, so_ngay_lam_viec
from miyano_erp.tbyt.page.hang_cho_duyet_tbyt.hang_cho_duyet_tbyt import (
	CAC_LOAI_VIEC,
	DOI_CHIEU,
	HAN_NGAY_LAM_VIEC,
	PHAN_LOAI,
	XAC_NHAN,
	XEM_LAI,
	hang_cho,
)
from miyano_erp.tbyt.trang_thai import lam_rieng
from miyano_erp.tbyt.yeu_cau_ncc import NGON_NGU_THU, SO_LUU_HANH, YEU_CAU

SO_DONG_TOI_DA = 50
SO_LAN_CHAY = 3
TRONG = "—"
# `parent` của các dòng DefaultValue ghi ngày gửi gần nhất, mỗi người nhận mỗi loại thư một dòng.
DA_GUI = "tbyt_thu_hang_ngay"
# Mặt hàng nhập bằng script do các tài khoản này tạo: không phải người để nhắc việc.
TAI_KHOAN_HE_THONG = ("Administrator", "Guest")


def gui_hang_ngay(ngay=None) -> None:
	"""Chỉ gọi từ scheduler: gặp deadlock thì rollback cả giao dịch rồi chạy lại từ đầu.

	Scheduler không tự chạy lại job hỏng. Thư chưa commit mất theo rollback, thư đã commit còn dấu đã
	gửi, nên chạy lại không gửi trùng.
	"""
	for lan in range(1, SO_LAN_CHAY + 1):
		try:
			return _chay(ngay)
		except frappe.QueryDeadlockError:
			if lan == SO_LAN_CHAY:
				raise
			frappe.db.rollback()


def _chay(ngay) -> None:
	"""Thoát êm khi site chưa migrate, chưa bật email, hoặc không phải ngày làm việc."""
	if not _san_sang():
		return
	ngay, nghi = getdate(ngay or today()), ngay_nghi()
	if not la_ngay_lam_viec(ngay, nghi):
		return
	# Khoá Settings đến hết giao dịch: hai lượt chạy chồng thì lượt sau chờ, rồi thấy dấu đã gửi.
	ngay_chay, _da_kich_hoat = doc_ngay_chay()
	lam_rieng("TBYT: email hàng chờ duyệt 08:00 bị lỗi", _gui_nguoi_duyet, ngay, ngay_chay, nghi)
	lam_rieng("TBYT: email nhắc yêu cầu NCC quá hạn bị lỗi", _nhac_yeu_cau, ngay)


def _san_sang() -> bool:
	# Đọc thẳng tabSingles: `get_single_value` ném lỗi khi DocType hoặc trường chưa có trên site.
	bat = frappe.db.get_value("Singles", {"doctype": CAI_DAT, "field": "bat_email"}, "value", order_by=None)
	return bool(cint(bat)) and frappe.db.table_exists(YEU_CAU)


# --- Người duyệt ---


def _gui_nguoi_duyet(ngay: date, ngay_chay: date | None, nghi: set[date]) -> None:
	viec = _tinh_qua_han(hang_cho(), ngay, ngay_chay, nghi)
	if not viec:
		return
	tieu_de, noi_dung = _thu_nguoi_duyet(viec, ngay, ngay_chay)
	nguoi_nhan = thu.email_nguoi_duyet()
	for email in nguoi_nhan:
		_gui_mot_nguoi("duyet", email, ngay, tieu_de, noi_dung)

	users = [dong.user for dong in frappe.get_cached_doc(CAI_DAT).nguoi_duyet]
	co_email = thu.email_con_lam(users)
	bo_qua = [user for user in users if co_email.get(user) not in nguoi_nhan]
	if bo_qua or not users:
		_ghi_bo_qua(
			"TBYT: người duyệt không nhận được email hàng chờ",
			[f"{user}: đã tắt, không có email hoặc không có vai trò duyệt" for user in bo_qua]
			or ["TBYT Settings chưa có người duyệt nào"],
		)


def _tinh_qua_han(viec: list[dict], ngay: date, ngay_chay: date | None, nghi: set[date]) -> list[dict]:
	"""Tính lại `so_ngay_cho`, `qua_han` từ Ngày chạy trở đi, rồi đưa việc quá hạn lên đầu, chờ lâu nhất trước.

	Mặt hàng có từ trước vào hàng chờ từ ngày tạo mã: tính như trang hàng chờ thì ngay ngày đầu cả
	nghìn dòng quá hạn. Chưa có Ngày chạy, hoặc chưa tới, thì chưa việc nào quá hạn.
	"""
	da_dem = {}
	ket_qua = []
	for dong in viec:
		tu = max(dong["ngay_vao"], ngay_chay) if ngay_chay else ngay
		if tu not in da_dem:
			da_dem[tu] = so_ngay_lam_viec(tu, ngay, nghi)
		ket_qua.append({**dong, "so_ngay_cho": da_dem[tu], "qua_han": da_dem[tu] > HAN_NGAY_LAM_VIEC})
	# Bằng nhau, và việc chưa quá hạn, thì giữ thứ tự của hàng chờ.
	return sorted(ket_qua, key=lambda d: (not d["qua_han"], -d["so_ngay_cho"] if d["qua_han"] else 0))


def _thu_nguoi_duyet(viec: list[dict], ngay: date, ngay_chay: date | None) -> tuple[str, str]:
	lang = NGON_NGU_THU
	ten_loai = {
		DOI_CHIEU: _("Check Result", lang=lang),
		XEM_LAI: _("Re-review", lang=lang),
		XAC_NHAN: _("Confirm Not a Medical Device", lang=lang),
		PHAN_LOAI: _("Classify", lang=lang),
	}
	qua_han = sum(d["qua_han"] for d in viec)
	trong_bang = viec[:SO_DONG_TOI_DA]
	so = _so_luu_hanh([d["item_code"] for d in trong_bang])
	tieu_de = _("[SLH-TBYT] Approval queue on {0}: {1} tasks, {2} overdue", lang=lang).format(
		_ngay(ngay), len(viec), qua_han
	)
	dem = "".join(
		f"<li>{escape_html(ten_loai[loai])}: {sum(d['loai_viec'] == loai for d in viec)}</li>"
		for loai in CAC_LOAI_VIEC
	)
	phan = [
		_doan(_("Medical device tasks waiting for approval:", lang=lang)),
		f"<ul>{dem}</ul>",
		_doan(
			_("Tasks waiting more than {0} working days: {1}.", lang=lang).format(HAN_NGAY_LAM_VIEC, qua_han)
		),
	]
	if ngay_chay and any(d["ngay_vao"] < ngay_chay for d in viec):
		phan.append(
			_doan(
				_(
					"For tasks from before the Go-live Date, waiting days are counted from {0}.", lang=lang
				).format(_ngay(ngay_chay))
			)
		)
	phan += [
		_bang(
			[
				_("Overdue", lang=lang),
				_("Task Type", lang=lang),
				_("Item Code", lang=lang),
				_("Item Name", lang=lang),
				_("Item Group", lang=lang),
				_("Marketing Authorization Number", lang=lang),
				_("Supplier", lang=lang),
				_("In Queue Since", lang=lang),
				_("Working Days Waiting", lang=lang),
			],
			[
				[
					_("Overdue", lang=lang) if d["qua_han"] else None,
					ten_loai[d["loai_viec"]],
					d["item_code"],
					d["item_name"],
					d["item_group"],
					so.get(d["item_code"], TRONG),
					d["ten_ncc"] or d["supplier"],
					_ngay(d["ngay_vao"]),
					d["so_ngay_cho"],
				]
				for d in trong_bang
			],
			len(viec),
		),
		# v16 chuyển `/app` sang `/desk`; v15 chỉ có `/app`.
		_link(get_url("/app/hang-cho-duyet-tbyt"), _("Open the approval queue", lang=lang)),
	]
	return tieu_de, "".join(phan)


# --- Yêu cầu NCC quá hạn ---


def _nhac_yeu_cau(ngay: date) -> None:
	yeu_cau = _yeu_cau_qua_han(ngay)
	if not yeu_cau:
		return
	mac_dinh = frappe.db.get_single_value(CAI_DAT, "nguoi_nhan_mac_dinh")
	co_email = thu.email_con_lam(
		list({user for yc in yeu_cau for user in (yc.nguoi_phu_trach, yc.nguoi_tao, mac_dinh) if user})
	)
	theo_nguoi, bo_qua = {}, {}
	for yc in yeu_cau:
		nguoi_tao = None if yc.nguoi_tao in TAI_KHOAN_HE_THONG else yc.nguoi_tao
		for user in filter(None, (yc.nguoi_phu_trach, nguoi_tao, mac_dinh)):
			if user in co_email:
				theo_nguoi.setdefault(co_email[user], []).append(yc)
				break
			bo_qua.setdefault(f"{user}: đã tắt hoặc không có email", []).append(yc.name)
		else:
			bo_qua.setdefault("Không còn ai để nhắc", []).append(yc.name)

	for email, cua_nguoi in theo_nguoi.items():
		_gui_mot_nguoi("yeu_cau", email, ngay, *_thu_nhac(cua_nguoi, ngay))
	if bo_qua:
		_ghi_bo_qua(
			"TBYT: người phụ trách không nhận được email nhắc yêu cầu NCC",
			[f"{ly_do} ({', '.join(cac_ten)})" for ly_do, cac_ten in bo_qua.items()],
		)


def _yeu_cau_qua_han(ngay: date) -> list[dict]:
	yc, item, ncc = (frappe.qb.DocType(ten) for ten in (YEU_CAU, "Item", "Supplier"))
	return (
		frappe.qb.from_(yc)
		.left_join(item)
		.on(item.name == yc.mat_hang)
		.left_join(ncc)
		.on(ncc.name == yc.supplier)
		.select(
			yc.name,
			yc.mat_hang,
			yc.supplier,
			yc.nguoi_phu_trach,
			yc.ngay_gui,
			yc.han_phan_hoi,
			item.item_name,
			item.item_group,
			item.owner.as_("nguoi_tao"),
			ncc.supplier_name,
		)
		.where((yc.trang_thai == YC_DA_GUI) & (yc.han_phan_hoi < ngay))
		.orderby(yc.han_phan_hoi)
		.orderby(yc.name)
	).run(as_dict=True)


def _thu_nhac(yeu_cau: list[dict], ngay: date) -> tuple[str, str]:
	lang = NGON_NGU_THU
	tieu_de = _("[SLH-TBYT] Supplier requests past the reply due date on {0}: {1}", lang=lang).format(
		_ngay(ngay), len(yeu_cau)
	)
	trong_bang = yeu_cau[:SO_DONG_TOI_DA]
	so = _so_luu_hanh([yc.mat_hang for yc in trong_bang])
	link = get_url_to_list(YEU_CAU)
	if len(yeu_cau) > len(trong_bang):
		loc = {"trang_thai": YC_DA_GUI, "han_phan_hoi": json.dumps(["<", str(ngay)])}
		link += f"?{urlencode(loc)}"
	noi_dung = [
		_doan(_("The suppliers have not replied to these requests by the due date.", lang=lang)),
		_bang(
			[
				_("TBYT Supplier Request", lang=lang),
				_("Item Code", lang=lang),
				_("Item Name", lang=lang),
				_("Item Group", lang=lang),
				_("Marketing Authorization Number", lang=lang),
				_("Supplier", lang=lang),
				_("Sent On", lang=lang, context="TBYT Supplier Request"),
				_("Reply Due Date", lang=lang, context="TBYT Supplier Request"),
			],
			[
				[
					yc.name,
					yc.mat_hang,
					yc.item_name,
					yc.item_group,
					so.get(yc.mat_hang, TRONG),
					yc.supplier_name or yc.supplier,
					_ngay(yc.ngay_gui),
					_ngay(yc.han_phan_hoi),
				]
				for yc in trong_bang
			],
			len(yeu_cau),
		),
		_link(link, _("Open the supplier requests", lang=lang)),
	]
	return tieu_de, "".join(noi_dung)


# --- Gửi, chống trùng, dấu vết ---


def _gui_mot_nguoi(loai: str, email: str, ngay: date, tieu_de: str, noi_dung: str) -> None:
	lam_rieng(
		f"TBYT: không gửi được email 08:00 cho {email}", _gui_mot_lan, loai, email, ngay, tieu_de, noi_dung
	)


def _gui_mot_lan(loai: str, email: str, ngay: date, tieu_de: str, noi_dung: str) -> None:
	khoa = f"{loai}:{email}"
	# Đọc có khoá để thấy dấu của lượt vừa xong, dù giao dịch này bắt đầu trước đó.
	da_gui = frappe.db.get_value(
		"DefaultValue", {"parent": DA_GUI, "defkey": khoa}, "defvalue", for_update=True
	)
	if da_gui != str(ngay) and thu.gui([email], tieu_de, noi_dung):
		frappe.defaults.set_default(khoa, str(ngay), DA_GUI)


def _ghi_bo_qua(tieu_de: str, cac_dong: list[str]) -> None:
	frappe.log_error(title=tieu_de, message="\n".join(cac_dong))


# --- Dựng thư ---


def _so_luu_hanh(cac_ma: list[str]) -> dict[str, str]:
	"""Số lưu hành theo mã mặt hàng. Bản ghi chưa được cấp số thì coi là chưa có, như `co_so`."""
	item, so = frappe.qb.DocType("Item"), frappe.qb.DocType(SO_LUU_HANH)
	dong = (
		frappe.qb.from_(item)
		.join(so)
		.on(so.name == item.so_luu_hanh)
		.select(item.name, so.so_luu_hanh)
		.where(item.name.isin(cac_ma))
	).run()
	return {ma: chu for ma, chu in dong if any(ky_tu.isdigit() for ky_tu in chu or "")}


def _bang(cot: list[str], dong: list[list], tong: int) -> str:
	html = thu.bang_html(cot, dong)
	if tong > len(dong):
		html += _doan(_("{0} more rows are not listed here.", lang=NGON_NGU_THU).format(tong - len(dong)))
	return html


def _doan(chu: str) -> str:
	return f"<p>{escape_html(chu)}</p>"


def _link(url: str, nhan: str) -> str:
	return f'<p><a href="{escape_html(url)}">{escape_html(nhan)}</a></p>'


def _ngay(ngay) -> str:
	return formatdate(ngay, "dd/MM/yyyy")
