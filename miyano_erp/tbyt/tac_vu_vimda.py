# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tác vụ nền tra VIMDA: mặt hàng mới ngay khi lưu và mỗi giờ (FR-05 đến FR-07), tra lại mỗi đêm (FR-11).

Mỗi số tra một lần, rồi ghi kết quả riêng cho từng mặt hàng dùng số đó. Mạng xong mới mở giao dịch
ghi, mỗi số một giao dịch: số nào lỗi thì mất phần của số đó. Gặp xung đột với phiên khác thì chỉ làm
lại phần ghi. Cả lượt dùng một `PhienVimda`, vốn giữ khoá không cho hai lượt chạy chồng.

`tra_lan_luot`, `tra_mot_so`, `ghi_co_lam_lai` dùng chung cho mọi tác vụ tra.
"""

import json
from collections.abc import Callable
from contextlib import nullcontext, suppress
from datetime import date, time
from typing import NamedTuple

import frappe
import redis
from frappe.utils import add_days, add_to_date, cint, get_datetime, getdate, now, today
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt import cau_ly_do, ho_so_ncc, tep_ho_so, thu_su_kien
from miyano_erp.tbyt.cai_dat import CAI_DAT, so_ngay_tra_lai
from miyano_erp.tbyt.constants import (
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	QD_DONG_Y,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
)
from miyano_erp.tbyt.doi_chieu import (
	SO_LUU_HANH,
	TAC_VU_TRA,
	TAC_VU_TRA_LAI,
	ghi_ket_qua_tra,
	ghi_so_mat_hieu_luc,
	khac_lan_truoc,
	xu_ly_tra_lai,
)
from miyano_erp.tbyt.duyet import quyet_tu_dong, vi_sao_chua_tu_duyet
from miyano_erp.tbyt.luu_ho_so import ban_truoc_da_luu, luu_ban_truoc, luu_tep, luu_trang, truong_ket_qua
from miyano_erp.tbyt.ngay_lam_viec import la_ngay_lam_viec
from miyano_erp.tbyt.phien import PhienKhacVuaDoi
from miyano_erp.tbyt.so_khop import (
	CB_GHI_CHU,
	CB_HAN_TREN_GIAY,
	CB_NGHI_THU_HOI,
	chon_ho_so,
	con_dong_da_duyet,
	ghi_nhieu_ho_so,
	mat_hieu_luc,
	so_khop,
)
from miyano_erp.tbyt.so_luu_hanh import la_giay_phep_cu, so_de_so_sanh
from miyano_erp.tbyt.trang_thai import lam_rieng
from miyano_erp.tbyt.vimda import doc_trang, tra_so
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, HoSo
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda, PhienVimda, TuChoiVimda
from miyano_erp.tbyt.vimda.phu_luc import NHAN_KET_QUA, PhuLuc, doc_phu_luc

GIO_BAT_DAU, GIO_DUNG = time(8), time(17, 30)
# Dài hơn khung giờ trên: lượt tự dừng theo giờ, không để rq cắt giữa chừng.
THOI_GIAN_TOI_DA = 10 * 60 * 60
# Lượt đêm: 22:00 tới 06:00 hôm sau.
GIO_DEM, GIO_SANG = time(22), time(6)
THOI_GIAN_DEM = 8 * 60 * 60 + 30 * 60  # dư nửa giờ cho số đang tra lúc 06:00 và thư gộp sau đó
# Hai lần không thấy cách nhau ít hơn mức này là trong cùng một đêm, chỉ tính một lần.
GIO_GIUA_HAI_DEM = 12
SO_LAN_GHI = 3
# Chừng này việc liên tiếp hỏng vì cổng thì coi như cổng đang sập.
SO_LOI_LIEN_TIEP = 3
# Khoá redis ghi ngày gần nhất một số bị lỗi. Mất cache chỉ là hỏi cổng thêm một lần.
KHOA_LOI = "tbyt_vimda_loi"
KHOA_LOI_NGAY = f"{KHOA_LOI}_ngay"  # lỗi của lần tra ngay khi lưu: chỉ để báo trên form, lượt giờ vẫn tra
KHOA_LOI_DEM = f"{KHOA_LOI}_dem"  # riêng: lỗi ban đêm không làm lượt hàng giờ bỏ số đó, và ngược lại
THOI_GIAN_TRA_NGAY = 30 * 60  # giây, cho một số
NHO_LOI = 36 * 60 * 60  # giây: quá hết ngày
# Tệp có thể chứa phụ lục: thiếu thì chưa kết luận được. Các tệp khác chỉ là hồ sơ kèm theo.
NHAN_SO_KHOP = (THEO_PHU_LUC, NHAN_KET_QUA)


class KetQuaSo(NamedTuple):
	"""Mọi thứ lấy được từ cổng cho một số; `tep` khoá theo `TepVimda.url`."""

	ho_so: HoSo
	phu_luc: PhuLuc
	tep: dict[str, bytes]
	khac: tuple["KetQuaSo", ...] = ()  # các hồ sơ khác mang cùng số
	da_doc: tuple[tep_ho_so.TepDaDoc, ...] = ()  # mọi tệp, kể cả của các bản trước, kèm chữ đọc được


class HoSoCuaMatHang(NamedTuple):
	kq: KetQuaSo
	chac: bool
	khac: list[HoSo]


# --- Mặt hàng mới ---


def tra_hang_moi() -> None:
	"""Cron mỗi giờ: xếp một lượt vào hàng đợi `long`; lượt trước chưa xong thì không xếp thêm."""
	if _duoc_chay():
		frappe.enqueue(
			"miyano_erp.tbyt.tac_vu_vimda.chay_hang_moi",
			queue="long",
			timeout=THOI_GIAN_TOI_DA,
			job_id="tbyt_vimda_hang_moi",
			deduplicate=True,
		)


def chay_hang_moi() -> dict:
	"""Tra các số của mặt hàng "chờ tra VIMDA" chưa có kết quả. Trả như `tra_lan_luot`.

	Có commit: chỉ gọi từ tác vụ nền hoặc console.
	"""
	cac_so = _cac_so_cho_tra() if _duoc_chay() else {}
	return tra_lan_luot(cac_so, _tra_so_moi_nho_loi, con_chay=_duoc_chay)


def xep_tra_ngay(ban_ghi_so: str | None) -> None:
	"""Xếp việc tra một bản ghi số, chạy sau khi giao dịch hiện tại commit. Không xét khung giờ."""
	if not ban_ghi_so or frappe.flags.in_install or frappe.flags.in_migrate or not bat_tra_vimda():
		return
	# Không `deduplicate`: việc đang chạy đã đọc dữ liệu trước lần lưu này nên phải có việc nữa. Việc thừa
	# thấy không còn mặt hàng nào chờ thì thôi, không hỏi cổng.
	frappe.enqueue(
		"miyano_erp.tbyt.tac_vu_vimda.tra_ngay",
		queue="long",
		timeout=THOI_GIAN_TRA_NGAY,
		enqueue_after_commit=True,
		ban_ghi_so=ban_ghi_so,
	)


def tra_ngay(ban_ghi_so: str) -> dict:
	"""Tra số của mặt hàng vừa lưu rồi quyết trạng thái. Trả như `tra_lan_luot`.

	Có commit: chỉ gọi từ tác vụ nền hoặc console. Lỗi thì lượt mỗi giờ tra lại.
	"""
	frappe.set_user("Administrator")  # như tác vụ định kỳ: người lưu mặt hàng có thể không có quyền trên số
	so = frappe.db.get_value(SO_LUU_HANH, ban_ghi_so, "so_luu_hanh")
	if not so_de_so_sanh(so):
		return _ket_qua_trong()
	cac_ma = _mat_hang_cho_quyet(ban_ghi_so)
	_quyet_ket_luan_dang_cho(ban_ghi_so)
	_quen_loi(so, KHOA_LOI_NGAY)
	cac_so = {so: ban_ghi_so} if _mat_hang_cho_tra(ban_ghi_so) else {}
	ket_qua = tra_lan_luot(cac_so, _tra_so_moi, con_chay=bat_tra_vimda)
	if ket_qua["so_loi"] or ket_qua["mat_hang_loi"]:
		_nho_loi(so, KHOA_LOI_NGAY)
	for ma in cac_ma:
		frappe.publish_realtime("tbyt_da_tra", {"mat_hang": ma}, doctype="Item", docname=ma)
	return ket_qua


def _mat_hang_cho_quyet(ban_ghi_so: str) -> list[str]:
	return frappe.get_all(
		"Item", {"so_luu_hanh": ban_ghi_so, "tbyt_trang_thai": TT_CHO_TRA, "disabled": 0}, pluck="name"
	)


def _quyet_ket_luan_dang_cho(ban_ghi_so: str) -> None:
	"""Kết luận đang chờ có thể vừa đủ điều kiện tự duyệt, ví dụ người dùng vừa điền nhóm thiết bị."""
	for ket_qua in frappe.get_all(
		"TBYT VIMDA Check",
		{
			"so_luu_hanh": ban_ghi_so,
			"mat_hang": ["in", _mat_hang_cho_quyet(ban_ghi_so)],
			"quyet_dinh": ["is", "not set"],
		},
		pluck="name",
	):
		ghi_co_lam_lai(lam_rieng, f"TBYT: không quyết được kết luận {ket_qua}", quyet_tu_dong, ket_qua)


@frappe.whitelist()
def tinh_trang_tra(item_code: str) -> dict | None:
	"""Mặt hàng Chờ tra đang ở bước nào, hoặc số đang gắn sai ở đâu, để form hiện.

	Trả `{"buoc", "ly_do", "lech"}`; `buoc` là `sai_so` khi mặt hàng Chờ NCC vì VIMDA không nhận số đang
	gắn, lúc đó có thêm `ket_luan`. Không có gì để báo thì None.
	"""
	frappe.has_permission("Item", "read", item_code, throw=True)
	item = frappe.db.get_value("Item", item_code, ["tbyt_trang_thai", "so_luu_hanh"], as_dict=True)
	if item and item.tbyt_trang_thai == TT_CHO_NCC:
		return _so_gan_sai(item_code, item.so_luu_hanh)
	if not item or item.tbyt_trang_thai != TT_CHO_TRA:
		return None
	dang_cho = frappe.db.get_value(
		"TBYT VIMDA Check",
		{"mat_hang": item_code, "so_luu_hanh": item.so_luu_hanh, "quyet_dinh": ["is", "not set"]},
	)
	if dang_cho:
		lech = frappe.db.get_value("TBYT VIMDA Check", dang_cho, "truong_lech")
		return {"buoc": "cho_duyet", "ly_do": vi_sao_chua_tu_duyet(dang_cho), "lech": _cac_truong_lech(lech)}
	if not bat_tra_vimda():
		return {"buoc": "tat", "ly_do": None}
	so = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, "so_luu_hanh")
	loi = _da_loi_hom_nay(so) or _da_loi_hom_nay(so, KHOA_LOI_NGAY)
	return {"buoc": "loi" if loi else "dang_tra", "ly_do": None}


def _so_gan_sai(item_code: str, ban_ghi_so: str | None) -> dict | None:
	"""Lần tra gần nhất của đúng số đang gắn cho thấy số không dùng được cho mặt hàng này."""
	if not ban_ghi_so:
		return None
	kq = frappe.db.get_value(
		"TBYT VIMDA Check",
		{"mat_hang": item_code, "so_luu_hanh": ban_ghi_so},
		["ket_luan", "truong_lech"],
		order_by="creation desc",
		as_dict=True,
	)
	if not kq or kq.ket_luan not in (KL_KHONG_KHOP, KL_KHONG_THAY, KL_HET_HIEU_LUC):
		return None
	return {
		"buoc": "sai_so",
		"ly_do": None,
		"ket_luan": kq.ket_luan,
		"lech": _cac_truong_lech(kq.truong_lech),
	}


def _cac_truong_lech(truong_lech: str | None) -> list[dict]:
	"""Các trường lệch thật, bỏ các dòng ghi chú chỉ dành cho người duyệt."""
	bo = (CB_GHI_CHU, CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI)
	return [d for d in json.loads(truong_lech or "[]") if d.get("truong") not in bo]


def bat_tra_vimda() -> bool:
	# Đọc thẳng tabSingles: `get_single_value` ném lỗi khi site chưa migrate, chưa có trường này.
	bat = frappe.db.get_value(
		"Singles", {"doctype": CAI_DAT, "field": "bat_tra_vimda"}, "value", order_by=None
	)
	return bool(cint(bat))


def _duoc_chay() -> bool:
	luc_nay = get_datetime()
	return bat_tra_vimda() and GIO_BAT_DAU <= luc_nay.time() < GIO_DUNG and la_ngay_lam_viec(luc_nay)


def _cac_so_cho_tra() -> dict[str, str]:
	"""{số lưu hành: bản ghi số} của các mặt hàng cần tra, trừ số đã lỗi hôm nay."""
	ban_ghi = frappe.get_all(
		SO_LUU_HANH,
		{"name": ["in", [dong.so_luu_hanh for dong in _mat_hang_cho_tra()]]},
		["name", "so_luu_hanh"],
		order_by="name",
	)
	return {
		dong.so_luu_hanh: dong.name
		for dong in ban_ghi
		if so_de_so_sanh(dong.so_luu_hanh) and not _da_loi_hom_nay(dong.so_luu_hanh)
	}


def _mat_hang_cho_tra(ban_ghi_so: str | None = None) -> list[dict]:
	"""Mặt hàng Chờ tra chưa có kết quả đang chờ duyệt cho số hiện tại."""
	return frappe.db.sql(
		"""
		select item.name, item.so_luu_hanh
		from `tabItem` item
		where item.tbyt_trang_thai = %(cho_tra)s
			and item.disabled = 0
			and ifnull(item.so_luu_hanh, '') != ''
			and (%(ban_ghi_so)s is null or item.so_luu_hanh = %(ban_ghi_so)s)
			and not exists (
				select 1 from `tabTBYT VIMDA Check` kq
				where kq.mat_hang = item.name
					and kq.so_luu_hanh = item.so_luu_hanh
					and ifnull(kq.quyet_dinh, '') = ''
			)
		order by item.name
		""",
		{"cho_tra": TT_CHO_TRA, "ban_ghi_so": ban_ghi_so},
		as_dict=True,
	)


def _tra_so_moi_nho_loi(phien: PhienVimda, so: str, ban_ghi_so: str) -> list[str]:
	"""Số lỗi, kể cả chỉ hỏng ở một mặt hàng, để ngày làm việc sau mới tra lại (SRS mục 8)."""
	try:
		hong = _tra_so_moi(phien, so, ban_ghi_so)
	except Exception:
		_nho_loi(so)
		raise
	if hong:
		_nho_loi(so)
	return hong


# Lệnh redis thô như ở `ket_noi`: `get_value` có thể trả bản nhớ của chính tiến trình.
def _nho_loi(so: str, khoa: str = KHOA_LOI) -> None:
	with suppress(redis.exceptions.RedisError):
		frappe.cache.set(_khoa_loi(so, khoa), today(), ex=NHO_LOI)


def _quen_loi(so: str, khoa: str) -> None:
	with suppress(redis.exceptions.RedisError):
		frappe.cache.delete(_khoa_loi(so, khoa))


def _da_loi_hom_nay(so: str, khoa: str = KHOA_LOI) -> bool:
	with suppress(redis.exceptions.RedisError):
		return (frappe.cache.get(_khoa_loi(so, khoa)) or b"").decode() == today()
	return False


def _khoa_loi(so: str, khoa: str = KHOA_LOI) -> bytes:
	return frappe.cache.make_key(f"{khoa}:{so_de_so_sanh(so)}")


def _tra_so_moi(phien: PhienVimda, so: str, ban_ghi_so: str) -> list[str]:
	truoc = {dong.name: _anh_chup(dong.name) for dong in _mat_hang_cho_tra(ban_ghi_so)}
	if not truoc:  # vừa đổi trong lúc tra các số trước
		return []
	ten = next(iter(truoc.values()))["ten"]
	doanh_nghiep = frappe.db.get_value(SO_LUU_HANH, ban_ghi_so, "chu_so_huu_so")
	frappe.db.commit()  # không giữ giao dịch đọc trong lúc chờ mạng

	kq = tra_mot_so(phien, so, ten=ten, doanh_nghiep=doanh_nghiep)
	_doc_them_de_tim_ma(ban_ghi_so, list(truoc), kq)
	return ghi_co_lam_lai(_ghi_so_moi, so, ban_ghi_so, kq, truoc)


def _ghi_so_moi(so: str, ban_ghi_so: str, kq: KetQuaSo, truoc: dict[str, dict]) -> list[str]:
	"""Ghi kết quả của một số cho các mặt hàng còn đúng như lúc tra; trả các mặt hàng không ghi được.

	Số đã thu hồi hoặc hết hiệu lực thì tạm ngưng luôn mọi mặt hàng đang Đủ điều kiện dùng số đó.
	Khoá theo thứ tự chung của module: số, hãng, mặt hàng. Phải chạy trong giao dịch mới mở.
	"""
	# Khoá số và hãng trước mọi phép đọc: đọc thường mở ảnh chụp của giao dịch, và ảnh chụp có trước
	# khoá thì không thấy chứng từ mà phiên giữ khoá trước đó vừa ghi.
	hien_tai = frappe.db.get_value(
		SO_LUU_HANH, ban_ghi_so, ["so_luu_hanh", "chu_so_huu"], as_dict=True, for_update=True
	)
	if hien_tai and hien_tai.chu_so_huu:
		frappe.db.get_value("Manufacturer", hien_tai.chu_so_huu, "name", for_update=True)
	if not hien_tai or so_de_so_sanh(hien_tai.so_luu_hanh) != so_de_so_sanh(so):
		return []
	cung_so = frappe.get_all("Item", {"so_luu_hanh": ban_ghi_so}, pluck="name", order_by="name")
	if not cung_so:
		return []
	so_het = _moi_ho_so_het(kq)
	cua = _ho_so_cua_mat_hang(ban_ghi_so, cung_so, kq)

	def can_ghi() -> list[str]:
		return [
			ma
			for ma, trang_thai in frappe.get_all(
				"Item",
				{"name": ["in", cung_so], "so_luu_hanh": ban_ghi_so},
				["name", "tbyt_trang_thai"],
				order_by="name",
				as_list=True,
			)
			if (ma in truoc and _anh_chup(ma) == truoc[ma])
			or (trang_thai == TT_DU_DIEU_KIEN and mat_hieu_luc(cua[ma].kq.ho_so))
		]

	if not can_ghi() and not so_het:
		return []
	tep_trang = _luu_bang_chung_cua(ban_ghi_so, [cua[ma].kq for ma in can_ghi()] or [kq])
	# Phiên khác đổi mặt hàng sau lần đọc trên thì MariaDB báo xung đột ở đây, và phần ghi làm lại.
	frappe.db.get_values("Item", {"name": ["in", cung_so]}, "name", order_by="name", for_update=True)
	ghi = can_ghi()
	hong = [
		ma
		for ma in ghi
		if not lam_rieng(
			f"TBYT: không ghi được kết quả tra VIMDA của {ma}"[:140],
			_cho_khoa_qua_gio_thi_lam_lai,
			_ghi_mot_mat_hang,
			ma,
			ban_ghi_so,
			cua[ma],
			tep_trang.get(cua[ma].kq.ho_so.ma_ho_so),
		)
	]
	_ghi_mat_hieu_luc(ban_ghi_so, kq, {ma: cua[ma] for ma in ghi if ma not in truoc}, TAC_VU_TRA)
	return hong


def _ghi_mot_mat_hang(item_code: str, ban_ghi_so: str, cua: HoSoCuaMatHang, tep_trang: str | None) -> None:
	kq = cua.kq
	ket_luan = so_khop(mat_hang_so_khop(item_code), kq.ho_so, kq.phu_luc, kq.da_doc)
	ket_luan = ghi_nhieu_ho_so(ket_luan, kq.ho_so, cua.khac, cua.chac)
	ket_qua = ghi_ket_qua_tra(
		item_code,
		ket_luan.ket_luan,
		so_luu_hanh=ban_ghi_so,
		**truong_ket_qua(kq.ho_so, kq.phu_luc if kq.ho_so.chi_tiet else None, ket_luan.dong, kq.tep),
		truong_lech=json.dumps(ket_luan.truong_lech, ensure_ascii=False, indent=1),
		tep=tep_trang,
	)
	quyet_tu_dong(ket_qua)


def _anh_chup(item_code: str) -> dict:
	"""Những gì lượt tra dựa vào; khác đi là kết quả không còn đúng cho mặt hàng này."""
	item = frappe.db.get_value(
		"Item", item_code, ["so_luu_hanh", "tbyt_trang_thai", "disabled"], as_dict=True
	)
	so = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, "so_luu_hanh")
	return {**item, "so": so_de_so_sanh(so), **mat_hang_so_khop(item_code)}


# --- Một số có nhiều hồ sơ ---


def _ho_so_cua_mat_hang(ban_ghi_so: str, cac_ma: list[str], kq: KetQuaSo) -> dict[str, HoSoCuaMatHang]:
	"""Hồ sơ của từng mặt hàng. Mặt hàng Đủ điều kiện giữ hồ sơ đã duyệt; còn lại lấy hồ sơ khớp nhất."""
	cac_kq = [kq, *kq.khac]
	if not kq.khac:
		return dict.fromkeys(cac_ma, HoSoCuaMatHang(kq, True, []))
	da_duyet = _ma_ho_so_da_duyet(ban_ghi_so)
	cua = {}
	for ma in cac_ma:
		vi_tri, chac = chon_ho_so(
			mat_hang_so_khop(ma), [(k.ho_so, k.phu_luc) for k in cac_kq], da_duyet.get(ma)
		)
		khac = [k.ho_so for i, k in enumerate(cac_kq) if i != vi_tri]
		cua[ma] = HoSoCuaMatHang(cac_kq[vi_tri], chac, khac)
	return cua


def _ma_ho_so_da_duyet(ban_ghi_so: str) -> dict[str, str]:
	"""{mặt hàng Đủ điều kiện: mã hồ sơ của lần duyệt gần nhất với số này}."""
	dang_ban = _mat_hang_dang_ban(ban_ghi_so)
	return dict(
		frappe.get_all(
			"TBYT VIMDA Check",
			{"so_luu_hanh": ban_ghi_so, "mat_hang": ["in", dang_ban], "quyet_dinh": QD_DONG_Y},
			["mat_hang", "ma_ho_so"],
			order_by="creation",
			as_list=True,
		)
	)


def _moi_ho_so_het(kq: KetQuaSo) -> bool:
	return all(mat_hieu_luc(k.ho_so) for k in (kq, *kq.khac))


def _ghi_mat_hieu_luc(
	ban_ghi_so: str, kq: KetQuaSo, dang_ban: dict[str, HoSoCuaMatHang], tac_vu: str
) -> None:
	"""Mọi hồ sơ đều hết thì số hết; còn hồ sơ hiệu lực thì chỉ tạm ngưng mặt hàng của hồ sơ đã hết."""
	if _moi_ho_so_het(kq):
		bi_thu_hoi = any(k.ho_so.bi_thu_hoi for k in (kq, *kq.khac))
		ghi_so_mat_hieu_luc(ban_ghi_so, bi_thu_hoi=bi_thu_hoi, tac_vu=tac_vu)
		return
	for bi_thu_hoi in (True, False):
		cac_ma = [
			ma
			for ma, cua in dang_ban.items()
			if mat_hieu_luc(cua.kq.ho_so) and cua.kq.ho_so.bi_thu_hoi == bi_thu_hoi
		]
		if cac_ma:
			ghi_so_mat_hieu_luc(ban_ghi_so, bi_thu_hoi=bi_thu_hoi, tac_vu=tac_vu, chi_mat_hang=cac_ma)


def _luu_bang_chung_cua(ban_ghi_so: str, cac_kq: list[KetQuaSo]) -> dict[str, str | None]:
	"""Chỉ lưu các hồ sơ có mặt hàng dùng: chứng từ của công ty khác không được gắn vào số."""
	theo_ma = {k.ho_so.ma_ho_so: k for k in cac_kq}
	return {ma: _luu_bang_chung(ban_ghi_so, k) for ma, k in theo_ma.items()}


# --- Tra lại định kỳ, số ngày theo TBYT Settings ---


def tra_lai_dinh_ky() -> None:
	"""Cron 22:00: xếp lượt tra lại của đêm nay vào hàng đợi `long`."""
	if bat_tra_vimda():
		frappe.enqueue(
			"miyano_erp.tbyt.tac_vu_vimda.chay_tra_lai",
			queue="long",
			timeout=THOI_GIAN_DEM,
			job_id="tbyt_vimda_tra_lai",
			deduplicate=True,
		)


def chay_tra_lai(ngay=None) -> dict:
	"""Tra lại các số đến hạn ở ngày `ngay` (trống: hôm nay); tới 06:00 thì dừng, phần còn lại để đêm sau.

	Sau các số lưu hành là số CBMB của NCC đến hạn (FR-17), trong cùng phiên. Cuối lượt gửi thư gộp
	(FR-19), kể cả khi cổng bận hoặc lỗi: mặt hàng quá hạn tra, số sắp hết hạn vẫn phải báo.

	Trả `so_da_tra`: các số đã tra; `chuyen`: các `(mặt hàng, mã chuyển)` T09, T11, T12; `so_loi`,
	`mat_hang_loi` như `tra_lan_luot`; `cbmb_moi_het`: các NCC có số CBMB vừa chuyển sang không
	còn hiệu lực; `cbmb_van_het`: các NCC lần trước đã vậy, nay vẫn vậy; `ncc_loi`: các NCC tra lỗi.
	Có commit: chỉ gọi từ tác vụ nền hoặc console.
	"""
	chuyen, moi_het, van_het = [], [], []

	def tra(phien: PhienVimda, so: str, ban_ghi_so: str) -> list[str]:
		try:
			da_chuyen, hong = _tra_lai_so(phien, so, ban_ghi_so)
		except Exception:
			_nho_loi(so, KHOA_LOI_DEM)
			raise
		chuyen.extend(da_chuyen)
		return hong

	def tra_ncc(phien: PhienVimda, ncc: str, _du_lieu) -> None:
		truoc = frappe.db.get_value("Supplier", ncc, "tbyt_cbmb_trang_thai")
		try:
			trang_thai = ho_so_ncc.tra_cbmb(phien, ncc)
		except Exception:
			_nho_loi(_ten_loi_ncc(ncc), KHOA_LOI_DEM)
			raise
		if trang_thai == ho_so_ncc.CBMB_HET_HIEU_LUC:
			(van_het if truoc == trang_thai else moi_het).append(ncc)

	ket_qua, ket_qua_ncc = _ket_qua_trong(), _ket_qua_trong()
	trong_dem, dem = _trong_dem(), _ngay_cua_dem()
	if trong_dem:
		cac_so = _cac_so_den_han(getdate(ngay))
		with suppress(DangTraVimda), PhienVimda() as phien:
			ket_qua = tra_lan_luot(cac_so, tra, con_chay=_trong_dem, phien=phien)
			# Đếm lỗi liên tiếp lại từ đầu: vài số lưu hành hỏng mãi không được chặn phần NCC
			ket_qua_ncc = tra_lan_luot(
				_cac_ncc_den_han(getdate(ngay)), tra_ncc, con_chay=_trong_dem, phien=phien
			)
		_gui_thu_gop(dem, moi_het)
	return {
		"so_da_tra": ket_qua["da_tra"],
		"chuyen": chuyen,
		"so_loi": ket_qua["so_loi"],
		"mat_hang_loi": ket_qua["mat_hang_loi"],
		"cbmb_moi_het": moi_het,
		"cbmb_van_het": van_het,
		"ncc_loi": ket_qua_ncc["so_loi"],
	}


def _gui_thu_gop(dem: date, moi_het: list[str]) -> None:
	"""Thư gộp trong giao dịch riêng: lỗi ở đây không đụng kết quả của lượt, vốn đã commit."""
	try:
		ghi_co_lam_lai(thu_su_kien.gui_tong_hop_dem, dem, moi_het)
	except JobTimeoutException:
		raise
	except Exception:
		frappe.db.rollback()
		_ghi_loi("TBYT: không gửi được email tổng hợp lượt tra đêm")
		frappe.db.commit()


def _ngay_cua_dem() -> date:
	"""Ngày bắt đầu của đêm đang chạy: sau 00:00 vẫn là đêm hôm trước, nên chạy lại trong đêm không gửi trùng."""
	luc_nay = get_datetime()
	return getdate(add_days(luc_nay, -1) if luc_nay.time() < GIO_SANG else luc_nay)


def _cac_ncc_den_han(ngay: date) -> dict[str, None]:
	"""NCC đến hạn tra số CBMB, NCC lỗi gần đây xếp cuối như ở `_cac_so_den_han`.

	Lỗi ở đây chỉ mất phần NCC: các số lưu hành đã tra xong, kết quả còn phải trả về.
	"""
	try:
		den_han = ho_so_ncc.den_han(ngay)
	except JobTimeoutException:
		raise
	except Exception:
		frappe.db.rollback()
		_ghi_loi("TBYT: không tìm được NCC đến hạn tra số CBMB")
		frappe.db.commit()
		return {}
	return dict.fromkeys(sorted(den_han, key=lambda ncc: _loi_gan_day(_ten_loi_ncc(ncc))))


def _ten_loi_ncc(ncc: str) -> str:
	return f"NCC:{ncc}"


def _trong_dem() -> bool:
	gio = get_datetime().time()
	return bat_tra_vimda() and (gio >= GIO_DEM or gio < GIO_SANG)


def _cac_so_den_han(ngay: date) -> dict[str, str]:
	"""{số lưu hành: bản ghi số} có mặt hàng Đủ điều kiện đến hạn tra lại, lâu chưa tra nhất đi trước.

	Số lỗi gần đây xếp cuối: vài số hỏng mãi ở đầu hàng sẽ làm `tra_lan_luot` dừng mọi lượt.
	"""
	dong = frappe.db.sql(
		"""
		select so.name, so.so_luu_hanh
		from `tabItem` item
		inner join `tabTBYT Marketing Authorization` so on so.name = item.so_luu_hanh
		where item.tbyt_trang_thai = %(du_dieu_kien)s
			and item.disabled = 0
			and (item.tbyt_ngay_tra is null or item.tbyt_ngay_tra <= %(han)s)
			and (so.vimda_khong_thay_tu is null or so.vimda_khong_thay_tu <= %(dem_truoc)s)
		group by so.name, so.so_luu_hanh
		order by min(ifnull(item.tbyt_ngay_tra, '1900-01-01')), so.name
		""",
		{
			"du_dieu_kien": TT_DU_DIEU_KIEN,
			"han": add_days(ngay, -so_ngay_tra_lai()),
			"dem_truoc": add_to_date(now(), hours=-GIO_GIUA_HAI_DEM),
		},
		as_dict=True,
	)
	dong = [d for d in dong if so_de_so_sanh(d.so_luu_hanh)]
	return {d.so_luu_hanh: d.name for d in sorted(dong, key=lambda d: _loi_gan_day(d.so_luu_hanh))}


def _loi_gan_day(so: str) -> bool:
	"""Lượt đêm đã gặp lỗi ở số này trong `NHO_LOI` vừa qua."""
	with suppress(redis.exceptions.RedisError):
		return bool(frappe.cache.get(_khoa_loi(so, KHOA_LOI_DEM)))
	return False


def _tra_lai_so(phien: PhienVimda, so: str, ban_ghi_so: str) -> tuple[list[tuple[str, str]], list[str]]:
	dang_ban = _mat_hang_dang_ban(ban_ghi_so)
	if not dang_ban:  # vừa đổi trong lúc tra các số trước
		return [], []
	ten = frappe.db.get_value("Item", dang_ban[0], "item_name")
	doanh_nghiep = frappe.db.get_value(SO_LUU_HANH, ban_ghi_so, "chu_so_huu_so")
	ma_da_duyet = set(_ma_ho_so_da_duyet(ban_ghi_so).values())
	frappe.db.commit()  # không giữ giao dịch đọc trong lúc chờ mạng

	kq = tra_mot_so(phien, so, ten=ten, doanh_nghiep=doanh_nghiep, ma_da_duyet=ma_da_duyet)
	_doc_them_de_tim_ma(ban_ghi_so, dang_ban, kq)
	return ghi_co_lam_lai(_ghi_tra_lai, so, ban_ghi_so, kq)


def _mat_hang_dang_ban(ban_ghi_so: str) -> list[str]:
	loc = {"so_luu_hanh": ban_ghi_so, "tbyt_trang_thai": TT_DU_DIEU_KIEN}
	return frappe.get_all("Item", loc, pluck="name", order_by="name")


def _ghi_tra_lai(so: str, ban_ghi_so: str, kq: KetQuaSo) -> tuple[list[tuple[str, str]], list[str]]:
	"""Ghi kết quả tra lại cho mọi mặt hàng Đủ điều kiện của số; trả (các lần chuyển, mặt hàng không ghi được).

	Mặt hàng được so theo thông tin lúc ghi, nên đổi trong lúc tra cũng không sao. Khoá như `_ghi_so_moi`:
	số, hãng trước mọi phép đọc, rồi tới mặt hàng.
	"""
	hien_tai = frappe.db.get_value(
		SO_LUU_HANH,
		ban_ghi_so,
		["so_luu_hanh", "chu_so_huu", "vimda_khong_thay_tu"],
		as_dict=True,
		for_update=True,
	)
	if hien_tai and hien_tai.chu_so_huu:
		frappe.db.get_value("Manufacturer", hien_tai.chu_so_huu, "name", for_update=True)
	if not hien_tai or so_de_so_sanh(hien_tai.so_luu_hanh) != so_de_so_sanh(so):
		return [], []
	dang_ban = _mat_hang_dang_ban(ban_ghi_so)
	if not dang_ban:
		return [], []

	ho_so = kq.ho_so
	# FR-12 điểm 4: giấy phép nhập khẩu cũ mà VIMDA không có thì không còn dùng được
	giay_phep_het = not ho_so.tim_thay and la_giay_phep_cu(so)
	so_het = giay_phep_het or _moi_ho_so_het(kq)
	lan_dau_khong_thay = _dem_khong_thay(ban_ghi_so, ho_so.tim_thay, hien_tai.vimda_khong_thay_tu)
	if lan_dau_khong_thay and not so_het and not ho_so.nghi_thu_hoi:
		return [], []  # chưa ghi ngày tra: đêm sau hỏi lại

	cua = _ho_so_cua_mat_hang(ban_ghi_so, dang_ban, kq)
	tep_trang = _luu_bang_chung_cua(ban_ghi_so, [cua[ma].kq for ma in dang_ban])
	da_het = [ma for ma in dang_ban if so_het or mat_hieu_luc(cua[ma].kq.ho_so)]
	frappe.db.get_values("Item", {"name": ["in", dang_ban]}, "name", order_by="name", for_update=True)
	chuyen, hong = [], []
	for ma in dang_ban:
		ma_chuyen = []
		if not lam_rieng(
			f"TBYT: không ghi được kết quả tra lại VIMDA của {ma}"[:140],
			_cho_khoa_qua_gio_thi_lam_lai,
			lambda ma=ma, ra=ma_chuyen: ra.append(
				_tra_lai_mot_mat_hang(
					ma, ban_ghi_so, cua[ma], tep_trang.get(cua[ma].kq.ho_so.ma_ho_so), ma in da_het
				)
			),
		):
			hong.append(ma)
		elif ma_chuyen[0]:
			chuyen.append((ma, ma_chuyen[0]))
	if giay_phep_het:
		ghi_so_mat_hieu_luc(ban_ghi_so, bi_thu_hoi=False, tac_vu=TAC_VU_TRA_LAI)
	else:
		_ghi_mat_hieu_luc(ban_ghi_so, kq, cua, TAC_VU_TRA_LAI)
	return chuyen + [(ma, "T09") for ma in da_het], hong


def _dem_khong_thay(ban_ghi_so: str, tim_thay: bool, tu) -> bool:
	"""Nhớ lúc bắt đầu không thấy số, xoá khi thấy lại. Trả True nếu đây là lần đầu không thấy.

	Tác vụ hàng giờ có thể đã thấy số này cho một mặt hàng khác sau lúc đó: khi ấy đếm lại từ đầu.
	"""
	if tim_thay:
		if tu:
			frappe.db.set_value(SO_LUU_HANH, ban_ghi_so, "vimda_khong_thay_tu", None, update_modified=False)
		return False
	if tu and not frappe.db.exists(
		"TBYT VIMDA Check",
		{"so_luu_hanh": ban_ghi_so, "ket_luan": ["!=", KL_KHONG_THAY], "thoi_diem": [">", tu]},
	):
		return False
	frappe.db.set_value(SO_LUU_HANH, ban_ghi_so, "vimda_khong_thay_tu", now(), update_modified=False)
	return True


def _tra_lai_mot_mat_hang(
	item_code: str, ban_ghi_so: str, cua: HoSoCuaMatHang, tep_trang: str | None, da_het: bool
) -> str | None:
	"""Ghi kết quả rồi chuyển mặt hàng nếu cần, trả mã chuyển. Số mất hiệu lực thì người gọi lo T09."""
	kq = cua.kq
	ho_so = kq.ho_so
	mat_hang = mat_hang_so_khop(item_code)
	ket_luan = ghi_nhieu_ho_so(so_khop(mat_hang, ho_so, kq.phu_luc, kq.da_doc), ho_so, cua.khac, cua.chac)
	truong = truong_ket_qua(ho_so, kq.phu_luc if ho_so.chi_tiet else None, ket_luan.dong, kq.tep)
	con_dong, ly_do = True, []
	if not ho_so.tim_thay:
		ly_do.append(cau_ly_do.KHONG_THAY if ho_so.nghi_thu_hoi else cau_ly_do.KHONG_THAY_HAI_LAN)
	elif not da_het:
		con_dong = con_dong_da_duyet(_dong_da_duyet(item_code, ban_ghi_so), mat_hang, ho_so, kq.phu_luc)
		if not con_dong:
			ly_do.append(cau_ly_do.MAT_DONG)
		cu = _lan_thay_truoc(item_code, ban_ghi_so)
		khac = khac_lan_truoc(cu, json.loads(truong["du_lieu"])) if cu else []
		if khac:
			ly_do.append(cau_ly_do.KHAC_LAN_TRUOC.format(", ".join(khac)))
	if not cua.chac:
		ly_do.append(cau_ly_do.CHUA_RO_HO_SO)
	if ho_so.nghi_thu_hoi:
		ly_do.append(cau_ly_do.DONG_THU_HOI)
	# Người duyệt đọc lý do ngay trong bảng đối chiếu
	ghi_chu = [{"truong": CB_GHI_CHU, "erp": "", "vimda": "", "ghi_chu": ld} for ld in ly_do]
	ket_qua = ghi_ket_qua_tra(
		item_code,
		ket_luan.ket_luan,
		so_luu_hanh=ban_ghi_so,
		**truong,
		truong_lech=json.dumps(ghi_chu + ket_luan.truong_lech, ensure_ascii=False, indent=1),
		tep=tep_trang,
	)
	if da_het:
		return None
	return xu_ly_tra_lai(
		item_code,
		ket_qua,
		thay_doi=bool(ly_do),
		con_trong_phu_luc=con_dong,
		ly_do="; ".join(ly_do),
	)


def _dong_da_duyet(item_code: str, ban_ghi_so: str) -> dict:
	"""Dòng phụ lục của kết quả gần nhất mà người duyệt đồng ý cho đúng mặt hàng và số."""
	return _ket_qua_gan_nhat(item_code, ban_ghi_so, "dong_phu_luc", {"quyet_dinh": QD_DONG_Y})


def _lan_thay_truoc(item_code: str, ban_ghi_so: str) -> dict:
	"""`du_lieu` của lần gần nhất thấy hồ sơ đầy đủ."""
	khong_du = (KL_KHONG_THAY, KL_HET_HIEU_LUC)
	return _ket_qua_gan_nhat(item_code, ban_ghi_so, "du_lieu", {"ket_luan": ["not in", khong_du]})


def _ket_qua_gan_nhat(item_code: str, ban_ghi_so: str, truong: str, loc: dict) -> dict:
	loc = {"mat_hang": item_code, "so_luu_hanh": ban_ghi_so, **loc}
	return json.loads(frappe.db.get_value("TBYT VIMDA Check", loc, truong, order_by="creation desc") or "{}")


# --- Dùng chung cho mọi tác vụ tra ---


def tra_lan_luot(
	cac_viec: dict[str, object],
	lam: Callable[[PhienVimda, str, object], list[str] | None],
	*,
	con_chay: Callable[[], bool],
	phien: PhienVimda | None = None,
) -> dict[str, list[str]]:
	"""Làm lần lượt từng việc trong một phiên; việc nào hỏng thì rollback, ghi Error Log, đi tiếp.

	`cac_viec` là {tên việc (số lưu hành, nhà cung cấp): dữ liệu của việc}. `lam(phien, tên, dữ liệu)`
	tự commit phần nó ghi, trả tên các phần con hỏng nếu có. `con_chay` được hỏi trước mỗi việc.
	Trả `da_tra`: các việc xong; `so_loi`: các việc hỏng; `mat_hang_loi`: các phần con hỏng của việc xong.
	Lượt khác đang tra thì bỏ lượt. `SO_LOI_LIEN_TIEP` việc liên tiếp ném LoiVimda thì dừng lượt; việc
	chưa tới không nằm trong kết quả. `phien` là phiên người gọi đang mở; trống thì tự mở một phiên.
	"""
	ket_qua = _ket_qua_trong()
	loi_cong = 0
	if not cac_viec:
		return ket_qua
	try:
		with nullcontext(phien) if phien else PhienVimda() as phien:
			for ten, du_lieu in cac_viec.items():
				if loi_cong >= SO_LOI_LIEN_TIEP or not con_chay():
					break
				so_thong_bao = len(frappe.local.message_log)
				try:
					ket_qua["mat_hang_loi"] += lam(phien, ten, du_lieu) or []
					ket_qua["da_tra"].append(ten)
					loi_cong = 0
				except JobTimeoutException:
					raise
				except Exception as e:
					do_cong = isinstance(e, LoiVimda) and not isinstance(e, TuChoiVimda)
					loi_cong = loi_cong + 1 if do_cong else 0
					frappe.db.rollback()
					del frappe.local.message_log[so_thong_bao:]
					_ghi_loi(f"TBYT: tra VIMDA lỗi: {ten}")
					ket_qua["so_loi"].append(ten)
				frappe.db.commit()
	except DangTraVimda:
		pass
	return ket_qua


def _ket_qua_trong() -> dict[str, list[str]]:
	return {"da_tra": [], "so_loi": [], "mat_hang_loi": []}


def _ghi_loi(tieu_de: str) -> None:
	"""Error Log của lỗi đang xử lý, không kèm biến cục bộ: trong đó có trang của cổng với dữ liệu cá nhân."""
	frappe.log_error(title=tieu_de[:140], message=frappe.get_traceback())


def tra_mot_so(
	phien: PhienVimda,
	so: str,
	*,
	ten: str | None = None,
	doanh_nghiep: str | None = None,
	ma_da_duyet=(),
) -> KetQuaSo:
	"""Tra một số, tải và đọc mọi tệp của hồ sơ, kể cả tệp và trang của các bản trước chưa lưu. Không ghi mặt hàng hay hồ sơ.

	`ten`, `doanh_nghiep`, `ma_da_duyet`: xem `tra_so.tra`. Số có nhiều hồ sơ thì tải đủ từng hồ sơ.
	Không lấy được tệp để so khớp thì ném LoiVimda như mọi lỗi của cổng; tệp kèm theo lỗi thì có Error Log
	và thiếu trong `tep`.
	"""
	ho_so = tra_so.tra(phien, so, ten=ten, doanh_nghiep=doanh_nghiep, ma_da_duyet=ma_da_duyet)
	khac = tuple(_tai_ho_so(phien, so, h) for h in ho_so.ho_so_khac)
	return _tai_ho_so(phien, so, ho_so)._replace(khac=khac)


def _tai_ho_so(phien: PhienVimda, so: str, ho_so: HoSo) -> KetQuaSo:
	if not ho_so.chi_tiet:
		return KetQuaSo(ho_so, PhuLuc(), {})
	tep = {}
	for t in ho_so.chi_tiet.tep:
		try:
			tep[t.url] = phien.lay_tep(t.url)
		except LoiVimda as e:
			# Bị từ chối (quá lớn, ngoài cổng) thì lần sau cũng vậy: để `doc_phu_luc` báo cần đọc file gốc.
			if t.nhan in NHAN_SO_KHOP and not isinstance(e, TuChoiVimda):
				raise
			_ghi_loi(f"TBYT: không tải được tệp VIMDA của {so}: {t.nhan}")
	_tai_ban_truoc(phien, so, ho_so)
	da_doc = tuple(tep_ho_so.doc_moi_tep(phien, so, ho_so, tep))
	return KetQuaSo(ho_so, doc_phu_luc(ho_so.chi_tiet, tep), tep, da_doc=da_doc)


def _doc_them_de_tim_ma(ban_ghi_so: str, cac_ma: list[str], kq: KetQuaSo) -> None:
	"""Mặt hàng không có trong phụ lục: đọc tiếp các trang scan còn lại để tìm mã trước khi ra Không khớp.

	Làm trước khi khoá số để ghi. Hỏng thì có Error Log; tệp còn dở nên kết luận để người duyệt xem.
	"""
	try:
		cac_ma = frappe.get_all("Item", {"name": ["in", cac_ma], "so_luu_hanh": ban_ghi_so}, pluck="name")
		viec = []
		for ma, cua in _ho_so_cua_mat_hang(ban_ghi_so, cac_ma, kq).items():
			mat_hang = mat_hang_so_khop(ma)
			if so_khop(mat_hang, cua.kq.ho_so, cua.kq.phu_luc).thieu_dong:
				viec.append((mat_hang, cua.kq))
		frappe.db.commit()  # không giữ giao dịch đọc trong lúc OCR
		for k in (kq, *kq.khac):
			if can_tim := [mat_hang for mat_hang, cua_no in viec if cua_no is k]:
				tep_ho_so.doc_them(can_tim, k.da_doc, k.tep)
	except JobTimeoutException:
		raise
	except Exception:
		_ghi_loi(f"TBYT: không đọc thêm được tệp VIMDA của {ban_ghi_so}")


def _tai_ban_truoc(phien: PhienVimda, so: str, ho_so: HoSo) -> None:
	"""Tải trang chi tiết các bản trước vào `ho_so.html_ban_truoc` (FR-05 điểm 3).

	Bản trước không đổi nữa nên đã lưu cho số này thì thôi. Lỗi thì có Error Log, kết luận vẫn làm được.
	"""
	ban_ghi_so = frappe.db.get_value(SO_LUU_HANH, {"so_luu_hanh": so})
	can_tai = [b for b in ho_so.ban_truoc if not (ban_ghi_so and ban_truoc_da_luu(ban_ghi_so, b))]
	frappe.db.commit()  # không giữ giao dịch đọc trong lúc chờ mạng
	for ban in can_tai:
		try:
			ho_so.html_ban_truoc[ban.url_chi_tiet] = phien.lay_trang(
				ban.url_chi_tiet, kiem=doc_trang.doc_chi_tiet
			)
		except LoiVimda:
			_ghi_loi(f"TBYT: không tải được bản trước {ban.lan_cap_nhat} của {so}")


def ghi_co_lam_lai(ham: Callable, *args):
	"""Chạy `ham` trong giao dịch mới rồi commit. Xung đột với phiên khác thì rollback, chạy lại `ham`, không gọi mạng lại."""
	frappe.db.commit()
	for lan in range(1, SO_LAN_GHI + 1):
		try:
			ket_qua = ham(*args)
			frappe.db.commit()
			return ket_qua
		except (frappe.QueryDeadlockError, frappe.QueryTimeoutError, PhienKhacVuaDoi):
			frappe.db.rollback()
			if lan == SO_LAN_GHI:
				raise


def _cho_khoa_qua_gio_thi_lam_lai(ham: Callable, *args) -> None:
	"""Cho `lam_rieng`: chờ khoá quá giờ cũng là xung đột, không phải lỗi riêng của mặt hàng."""
	try:
		ham(*args)
	except frappe.QueryTimeoutError as e:
		raise PhienKhacVuaDoi(str(e)) from e


def mat_hang_so_khop(item_code: str) -> dict:
	"""Thông tin của mặt hàng cho `so_khop.so_khop`."""
	item = frappe.db.get_value(
		"Item",
		item_code,
		[
			"item_name",
			"default_manufacturer_part_no",
			"default_item_manufacturer",
			"tbyt_model",
			"tbyt_co_so_san_xuat",
			"tbyt_nhom",
			"so_luu_hanh",
		],
		as_dict=True,
	)
	so = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, ["chu_so_huu", "phan_loai"], as_dict=True) or {}
	chu = so.get("chu_so_huu")
	hang = item.default_item_manufacturer

	def ten(ma: str | None) -> str | None:
		return (ma and frappe.db.get_value("Manufacturer", ma, "full_name")) or ma

	return {
		"ma": item.default_manufacturer_part_no,
		"model": item.tbyt_model,
		"ten": item.item_name,
		"chu_so_huu": ten(chu or hang),
		"chu_so_huu_la_hang": bool(hang and not chu),
		"hang": ten(hang) if chu else None,
		"co_so_san_xuat": item.tbyt_co_so_san_xuat,
		"loai": so.get("phan_loai"),
		"nhom": item.tbyt_nhom,
	}


def _luu_bang_chung(ban_ghi_so: str, kq: KetQuaSo) -> str | None:
	"""Lưu tệp, trang chi tiết và các bản trước vào bản ghi số, trả URL của trang.

	Không lưu được thì có Error Log và dấu trong `du_lieu` mà vẫn kết luận: hồ sơ hỏng không được cản
	việc tạm ngưng.
	"""
	trang = []
	if not lam_rieng(
		f"TBYT: không lưu được tệp VIMDA của {ban_ghi_so}",
		_cho_khoa_qua_gio_thi_lam_lai,
		luu_tep,
		ban_ghi_so,
		kq.ho_so,
		kq.tep,
	):
		kq.ho_so.tep_da_luu = set()  # phần đã lưu cũng bị lùi
	lam_rieng(
		f"TBYT: không lưu được trang VIMDA của {ban_ghi_so}",
		_cho_khoa_qua_gio_thi_lam_lai,
		lambda: trang.append(luu_trang(ban_ghi_so, kq.ho_so)),
	)
	url_trang = trang[0] if trang else None
	kq.ho_so.khong_luu_duoc_trang = url_trang is None  # rỗng là hồ sơ không có trang
	if not lam_rieng(
		f"TBYT: không lưu được các bản trước của {ban_ghi_so}",
		_cho_khoa_qua_gio_thi_lam_lai,
		luu_ban_truoc,
		ban_ghi_so,
		kq.ho_so,
	):
		kq.ho_so.ban_truoc_da_luu = {}
	if kq.da_doc:
		lam_rieng(
			f"TBYT: không ghi được danh sách tệp VIMDA của {ban_ghi_so}",
			_cho_khoa_qua_gio_thi_lam_lai,
			tep_ho_so.ghi,
			ban_ghi_so,
			kq.ho_so,
			kq.da_doc,
		)
	return url_trang or None
