# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khung gửi email của kiểm soát số lưu hành: ai nhận, và xếp thư vào hàng đợi (FR-18)."""

from typing import NamedTuple

import frappe
from frappe.utils import cint, cstr, escape_html
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt.cai_dat import CAI_DAT, la_nguoi_duyet

PHU_TRACH = "TBYT Item Group Owner"
DIEM_LUU = "tbyt_gui_thu"


class Lien(NamedTuple):
	"""Ô của `bang_html` hiện thành đường dẫn."""

	url: str
	nhan: str


def dang_bat() -> bool:
	"""Công tắc `bat_email`. Đọc thẳng tabSingles: site chưa migrate chưa có trường này."""
	bat = frappe.db.get_value("Singles", {"doctype": CAI_DAT, "field": "bat_email"}, "value", order_by=None)
	return bool(cint(bat))


def nguoi_nhan(item_group: str) -> dict:
	"""`{"to": email | None, "cc": [email]}` cho mặt hàng thuộc `item_group`.

	Lấy người phụ trách của nhóm, không có thì của nhóm cha gần nhất. Người chính đã nghỉ thì gửi
	dự phòng; nhóm chưa giao ai, hoặc cả hai đã nghỉ, thì gửi người nhận mặc định.
	"""
	phu_trach = _phu_trach(item_group)
	if phu_trach:
		email = email_con_lam([phu_trach.nguoi_chinh, phu_trach.du_phong])
		chinh = email.get(phu_trach.nguoi_chinh)
		du_phong = email.get(phu_trach.du_phong)
		if chinh:
			return {"to": chinh, "cc": [du_phong] if du_phong and du_phong != chinh else []}
		if du_phong:
			return {"to": du_phong, "cc": []}

	mac_dinh = frappe.db.get_single_value(CAI_DAT, "nguoi_nhan_mac_dinh")
	return {"to": email_con_lam([mac_dinh]).get(mac_dinh), "cc": []}


def email_nguoi_duyet() -> list[str]:
	users = [dong.user for dong in frappe.get_cached_doc(CAI_DAT).nguoi_duyet]
	return list(email_con_lam([user for user in users if la_nguoi_duyet(user)]).values())


def gui(
	to: list[str],
	tieu_de: str,
	noi_dung: str,
	*,
	cc: list[str] | None = None,
	tham_chieu: tuple[str, str] | None = None,
) -> bool:
	"""Xếp một thư vào Email Queue trong giao dịch đang chạy (rollback thì thư cũng mất).

	Trả False, không xếp gì, khi `bat_email` tắt, không còn người nhận, hoặc không xếp được thư
	(khi đó có Error Log). `noi_dung` là HTML: nơi gọi tự thoát ký tự (bảng thì dùng `bang_html`).
	"""
	if not dang_bat():
		return False

	to = _bo_nguoi_da_nghi(to)
	cc = [email for email in _bo_nguoi_da_nghi(cc) if email not in to]
	if not to and not cc:
		return False

	doctype, name = tham_chieu or (None, None)
	return _xep_hang_doi(
		recipients=to,
		cc=cc,
		subject=tieu_de,
		message=noi_dung,
		reference_doctype=doctype,
		reference_name=name,
		add_unsubscribe_link=0,
	)


def _xep_hang_doi(**thu) -> bool:
	"""`frappe.sendmail`, nhưng lỗi email không làm hỏng giao dịch đang chạy.

	`gui` nằm trong cùng giao dịch với việc nghiệp vụ (vd. chuyển mặt hàng sang Tạm ngưng): ném lỗi
	ra ngoài là hoàn tác cả việc đó. Deadlock, quá giờ truy vấn thì DB đã hỏng giao dịch, tác vụ nền
	hết giờ thì phải dừng: ném tiếp. Error Log không kèm biến cục bộ, trong đó có địa chỉ và nội dung thư.
	"""
	so_thong_bao = len(frappe.local.message_log)
	frappe.db.savepoint(DIEM_LUU)
	try:
		frappe.sendmail(**thu)
	except (frappe.QueryDeadlockError, frappe.QueryTimeoutError, JobTimeoutException):
		raise
	except Exception:
		frappe.db.rollback(save_point=DIEM_LUU)
		# Bỏ popup do sendmail thêm, giữ thông báo có từ trước.
		del frappe.local.message_log[so_thong_bao:]
		frappe.log_error(
			title="TBYT: không xếp được email vào hàng đợi",
			message=frappe.get_traceback(),
			reference_doctype=thu["reference_doctype"],
			reference_name=thu["reference_name"],
		)
		return False
	frappe.db.release_savepoint(DIEM_LUU)
	return True


def bang_html(cot: list[str], dong: list[list]) -> str:
	"""Bảng HTML cho thư. Mọi ô, kể cả tiêu đề cột và `Lien`, được thoát ký tự."""
	kieu = 'style="border:1px solid #d1d8dd;padding:4px 8px;text-align:left"'

	def o_html(o):
		if isinstance(o, Lien):
			return f'<a href="{escape_html(o.url)}">{escape_html(o.nhan)}</a>'
		return escape_html(cstr(o)) if o is not None else ""

	def hang(the, cac_o):
		return "<tr>" + "".join(f"<{the} {kieu}>{o_html(o)}</{the}>" for o in cac_o) + "</tr>"

	than = "".join(hang("td", d) for d in dong)
	return f'<table style="border-collapse:collapse"><thead>{hang("th", cot)}</thead><tbody>{than}</tbody></table>'


def la_link(url: str | None) -> bool:
	"""Chỉ địa chỉ web mới được thành link: `javascript:` thì không."""
	return cstr(url).startswith(("https://", "http://"))


def _phu_trach(item_group):
	vi_tri = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"], as_dict=True)
	if not vi_tri:
		return None
	# Nhóm này và các nhóm cha, gần nhất trước.
	cac_nhom = frappe.get_all(
		"Item Group",
		filters={"lft": ["<=", vi_tri.lft], "rgt": [">=", vi_tri.rgt]},
		order_by="lft desc",
		pluck="name",
	)
	da_giao = {
		dong.item_group: dong
		for dong in frappe.get_all(
			PHU_TRACH,
			filters={"item_group": ["in", cac_nhom]},
			fields=["item_group", "nguoi_chinh", "du_phong"],
		)
	}
	return next((da_giao[nhom] for nhom in cac_nhom if nhom in da_giao), None)


def email_con_lam(users) -> dict[str, str]:
	"""`{user: email}` của những người còn đang hoạt động, giữ thứ tự `users`."""
	users = [user for user in users if user]
	if not users:
		return {}
	email = dict(
		frappe.get_all(
			"User", filters={"name": ["in", users], "enabled": 1}, fields=["name", "email"], as_list=True
		)
	)
	return {user: email[user] for user in users if email.get(user)}


def _bo_nguoi_da_nghi(cac_email) -> list[str]:
	"""Bỏ ô trống, trùng và địa chỉ của User đã tắt. Địa chỉ ngoài hệ thống được giữ."""
	cac_email = list(dict.fromkeys(email for email in cac_email or [] if email))
	if not cac_email:
		return []
	da_nghi = {
		email.lower()
		for email in frappe.get_all("User", filters={"email": ["in", cac_email], "enabled": 0}, pluck="email")
	}
	return [email for email in cac_email if email.lower() not in da_nghi]
