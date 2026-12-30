# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tiện ích dựng tình huống cho các bài test kiểm soát số lưu hành.

Cài đặt và trạng thái ghi thẳng DB: test cần đặt được cả ngày chạy trong quá khứ và trạng thái
mà luật nghiệp vụ không cho người dùng tự đặt.

Lớp test nào đổi TBYT Settings thì gọi trong `setUp`:

	self.addCleanup(tra_cai_dat, chup_cai_dat())
"""

from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.utils import get_datetime, today

from miyano_erp.tbyt.vimda.doc_chu import ChuTep

CAI_DAT = "TBYT Settings"
TRUONG_DON = (
	"ngay_chay",
	"da_kich_hoat",
	"nguoi_nhan_mac_dinh",
	"bat_email",
	"bat_tra_vimda",
	"so_ngay_tra_lai",
)


@contextmanager
def vao_ngay(ngay, gio="00:05:00"):
	"""Đặt "bây giờ" của Frappe (`today`, `now`, `getdate()`) vào `ngay`. Bench dev không có freezegun."""
	with patch("frappe.utils.data.now_datetime", return_value=get_datetime(f"{ngay} {gio}")):
		yield


def doc_tep_mau(chu: dict[bytes, list[str]]):
	"""Thay `doc_chu.doc_tep`: chữ của tệp mẫu (khoá là nội dung tệp), tệp khác coi như đã đọc mà không có gì."""
	return lambda noi_dung, so_giay=0, che_do=None: ChuTep("\f".join(chu.get(noi_dung) or ["tep mau"]), True)


def tao_nguoi(email, *roles) -> str:
	"""Người dùng có đúng các vai trò `roles` (ngoài vai trò Frappe tự gán)."""
	if frappe.db.exists("User", email):
		nguoi = frappe.get_doc("User", email)
		nguoi.set("roles", [])
	else:
		nguoi = frappe.new_doc("User")
		nguoi.email = email
		nguoi.first_name = email.split("@")[0]
		nguoi.send_welcome_email = 0
	for vai_tro in roles:
		nguoi.append("roles", {"role": vai_tro})
	nguoi.save(ignore_permissions=True)
	return nguoi.name


def dat_nguoi_duyet(*users):
	"""Thay toàn bộ danh sách người duyệt trong TBYT Settings."""
	_dat()
	cai_dat = frappe.get_doc(CAI_DAT)
	cai_dat.set("nguoi_duyet", [{"user": user} for user in users])
	cai_dat.update_child_table("nguoi_duyet")
	frappe.clear_document_cache(CAI_DAT, CAI_DAT)


def bat_kiem_soat(ngay_chay=None):
	_dat(ngay_chay=ngay_chay or today(), da_kich_hoat=1)


def tat_kiem_soat():
	_dat(ngay_chay=None, da_kich_hoat=0)


def dat_so_ngay_tra_lai(so_ngay):
	_dat(so_ngay_tra_lai=so_ngay)


def dat_trang_thai(item_code, trang_thai):
	frappe.db.set_value("Item", item_code, "tbyt_trang_thai", trang_thai, update_modified=False)


def chup_cai_dat() -> dict:
	"""TBYT Settings hiện tại, để `tra_cai_dat` trả lại sau bài test."""
	cai_dat = frappe.get_doc(CAI_DAT)
	return {
		**{truong: cai_dat.get(truong) for truong in TRUONG_DON},
		"nguoi_duyet": [dong.user for dong in cai_dat.nguoi_duyet],
	}


def tra_cai_dat(chup: dict):
	_dat(**{truong: chup[truong] for truong in TRUONG_DON})
	dat_nguoi_duyet(*chup["nguoi_duyet"])


def _dat(**gia_tri):
	# Site chưa lưu Settings lần nào thì tabSingles thiếu `name`: Frappe nạp ra bản ghi tên None và
	# không thấy các dòng người duyệt. Lưu qua form luôn ghi `name`, nên ở đây ghi theo.
	for truong, gia_tri_moi in {"name": CAI_DAT, **gia_tri}.items():
		frappe.db.set_single_value(CAI_DAT, truong, gia_tri_moi)
	frappe.clear_document_cache(CAI_DAT, CAI_DAT)


def chi_so_cua_bai(bai, co_san: set[str]) -> None:
	"""Tác vụ hằng ngày trong bài `bai` không xử lý các bản ghi số `co_san` trên site."""
	from miyano_erp.tbyt import expiry, thu_su_kien

	for mo_dun, ten in ((expiry, "_cac_so_het_han"), (thu_su_kien, "_cac_so_sap_het_han")):
		that = getattr(mo_dun, ten)
		va = patch.object(mo_dun, ten, lambda ngay, that=that: [so for so in that(ngay) if so not in co_san])
		va.start()
		bai.addCleanup(va.stop)


def gia_giao_dich(bai) -> None:
	"""Thay `commit`, `rollback` cả giao dịch bằng một savepoint chạy theo, tới hết bài `bai`.

	Bài vẫn thấy đúng phần nào còn, phần nào mất, mà tác vụ tự commit không để lại gì trên site.
	"""
	rollback = frappe.db.rollback

	def commit():
		frappe.db.savepoint("tbyt_giao_dich")

	def lui(*, save_point=None):
		rollback(save_point=save_point or "tbyt_giao_dich")

	for ten, gia in (("commit", commit), ("rollback", lui)):
		va = patch.object(frappe.db, ten, gia)
		va.start()
		bai.addCleanup(va.stop)
	commit()


def thu_tu_khoa(ham, *doctype) -> list[str]:
	"""Chạy `ham`, trả các `doctype` có dòng bị khoá hoặc sửa, theo thứ tự lần đầu.

	Chỉ ghi lần khoá đầu của mỗi bảng: không thấy lần khoá sau, cũng không thấy thứ tự các dòng trong
	cùng một bảng.
	"""
	thu_tu = []
	goc = frappe.db.sql

	def ghi_lai(query, *args, **kwargs):
		cau = str(query).strip().lower()
		if cau.startswith("update") or "for update" in cau:
			for ten in doctype:
				if f"`tab{ten}`".lower() in cau and ten not in thu_tu:
					thu_tu.append(ten)
		return goc(query, *args, **kwargs)

	with patch.object(frappe.db, "sql", ghi_lai):
		ham()
	return thu_tu
