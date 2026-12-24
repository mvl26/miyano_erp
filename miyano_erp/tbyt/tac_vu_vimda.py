# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tác vụ nền tra VIMDA (FR-05 đến FR-07).

Mỗi số tra một lần, rồi ghi kết quả riêng cho từng mặt hàng dùng số đó. Mạng xong mới mở giao dịch
ghi, mỗi số một giao dịch: số nào lỗi thì mất phần của số đó. Gặp xung đột với phiên khác thì chỉ làm
lại phần ghi. Cả lượt dùng một `PhienVimda`, vốn giữ khoá không cho hai lượt chạy chồng.

`tra_lan_luot`, `tra_mot_so`, `ghi_co_lam_lai` dùng chung cho mọi tác vụ tra.
"""

import json
from collections.abc import Callable
from contextlib import suppress
from datetime import time
from typing import NamedTuple

import frappe
import redis
from frappe.utils import cint, get_datetime, today
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt.cai_dat import CAI_DAT
from miyano_erp.tbyt.constants import TT_CHO_TRA, TT_DU_DIEU_KIEN
from miyano_erp.tbyt.doi_chieu import (
	SO_LUU_HANH,
	TAC_VU_TRA,
	con_hieu_luc_tren_vimda,
	ghi_ket_qua_tra,
	ghi_so_mat_hieu_luc,
)
from miyano_erp.tbyt.luu_ho_so import ban_truoc_da_luu, luu_ban_truoc, luu_tep, luu_trang, truong_ket_qua
from miyano_erp.tbyt.ngay_lam_viec import la_ngay_lam_viec
from miyano_erp.tbyt.phien import PhienKhacVuaDoi
from miyano_erp.tbyt.so_khop import so_khop
from miyano_erp.tbyt.so_luu_hanh import so_de_so_sanh
from miyano_erp.tbyt.trang_thai import lam_rieng
from miyano_erp.tbyt.vimda import doc_trang, tra_so
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, HoSo
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda, PhienVimda, TuChoiVimda
from miyano_erp.tbyt.vimda.phu_luc import NHAN_KET_QUA, PhuLuc, doc_phu_luc

GIO_BAT_DAU, GIO_DUNG = time(8), time(17, 30)
# Dài hơn khung giờ trên: lượt tự dừng theo giờ, không để rq cắt giữa chừng.
THOI_GIAN_TOI_DA = 10 * 60 * 60
SO_LAN_GHI = 3
# Chừng này việc liên tiếp hỏng vì cổng thì coi như cổng đang sập.
SO_LOI_LIEN_TIEP = 3
# Khoá redis ghi ngày gần nhất một số bị lỗi. Mất cache chỉ là hỏi cổng thêm một lần.
KHOA_LOI = "tbyt_vimda_loi"
NHO_LOI = 36 * 60 * 60  # giây: quá hết ngày
# Tệp có thể chứa phụ lục: thiếu thì chưa kết luận được. Các tệp khác chỉ là hồ sơ kèm theo.
NHAN_SO_KHOP = (THEO_PHU_LUC, NHAN_KET_QUA)


class KetQuaSo(NamedTuple):
	"""Mọi thứ lấy được từ cổng cho một số; `tep` khoá theo `TepVimda.url`."""

	ho_so: HoSo
	phu_luc: PhuLuc
	tep: dict[str, bytes]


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
def _nho_loi(so: str) -> None:
	with suppress(redis.exceptions.RedisError):
		frappe.cache.set(_khoa_loi(so), today(), ex=NHO_LOI)


def _da_loi_hom_nay(so: str) -> bool:
	with suppress(redis.exceptions.RedisError):
		return (frappe.cache.get(_khoa_loi(so)) or b"").decode() == today()
	return False


def _khoa_loi(so: str) -> bytes:
	return frappe.cache.make_key(f"{KHOA_LOI}:{so_de_so_sanh(so)}")


def _tra_so_moi(phien: PhienVimda, so: str, ban_ghi_so: str) -> list[str]:
	truoc = {dong.name: _anh_chup(dong.name) for dong in _mat_hang_cho_tra(ban_ghi_so)}
	if not truoc:  # vừa đổi trong lúc tra các số trước
		return []
	ten = next(iter(truoc.values()))["ten"]
	doanh_nghiep = frappe.db.get_value(SO_LUU_HANH, ban_ghi_so, "chu_so_huu_so")
	frappe.db.commit()  # không giữ giao dịch đọc trong lúc chờ mạng

	kq = tra_mot_so(phien, so, ten=ten, doanh_nghiep=doanh_nghiep)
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
	mat_hieu_luc = _mat_hieu_luc(kq.ho_so)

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
			or (mat_hieu_luc and trang_thai == TT_DU_DIEU_KIEN)
		]

	if not can_ghi() and not mat_hieu_luc:
		return []
	tep_trang = _luu_bang_chung(ban_ghi_so, kq)
	# Phiên khác đổi mặt hàng sau lần đọc trên thì MariaDB báo xung đột ở đây, và phần ghi làm lại.
	frappe.db.get_values("Item", {"name": ["in", cung_so]}, "name", order_by="name", for_update=True)
	hong = [
		ma
		for ma in can_ghi()
		if not lam_rieng(
			f"TBYT: không ghi được kết quả tra VIMDA của {ma}"[:140],
			_cho_khoa_qua_gio_thi_lam_lai,
			_ghi_mot_mat_hang,
			ma,
			ban_ghi_so,
			kq,
			tep_trang,
		)
	]
	if mat_hieu_luc:
		ghi_so_mat_hieu_luc(ban_ghi_so, bi_thu_hoi=kq.ho_so.bi_thu_hoi, tac_vu=TAC_VU_TRA)
	return hong


def _ghi_mot_mat_hang(item_code: str, ban_ghi_so: str, kq: KetQuaSo, tep_trang: str | None) -> None:
	ket_luan = so_khop(mat_hang_so_khop(item_code), kq.ho_so, kq.phu_luc)
	ghi_ket_qua_tra(
		item_code,
		ket_luan.ket_luan,
		so_luu_hanh=ban_ghi_so,
		**truong_ket_qua(kq.ho_so, kq.phu_luc if kq.ho_so.chi_tiet else None, ket_luan.dong, kq.tep),
		truong_lech=json.dumps(ket_luan.truong_lech, ensure_ascii=False, indent=1),
		tep=tep_trang,
	)


def _anh_chup(item_code: str) -> dict:
	"""Những gì lượt tra dựa vào; khác đi là kết quả không còn đúng cho mặt hàng này."""
	item = frappe.db.get_value(
		"Item", item_code, ["so_luu_hanh", "tbyt_trang_thai", "disabled"], as_dict=True
	)
	so = frappe.db.get_value(SO_LUU_HANH, item.so_luu_hanh, "so_luu_hanh")
	return {**item, "so": so_de_so_sanh(so), **mat_hang_so_khop(item_code)}


def _mat_hieu_luc(ho_so: HoSo) -> bool:
	return ho_so.tim_thay and (ho_so.bi_thu_hoi or not con_hieu_luc_tren_vimda(ho_so.trang_thai))


# --- Dùng chung cho mọi tác vụ tra ---


def tra_lan_luot(
	cac_viec: dict[str, object],
	lam: Callable[[PhienVimda, str, object], list[str] | None],
	*,
	con_chay: Callable[[], bool],
) -> dict[str, list[str]]:
	"""Làm lần lượt từng việc trong một phiên; việc nào hỏng thì rollback, ghi Error Log, đi tiếp.

	`cac_viec` là {tên việc (số lưu hành, nhà cung cấp): dữ liệu của việc}. `lam(phien, tên, dữ liệu)`
	tự commit phần nó ghi, trả tên các phần con hỏng nếu có. `con_chay` được hỏi trước mỗi việc.
	Trả `da_tra`: các việc xong; `so_loi`: các việc hỏng; `mat_hang_loi`: các phần con hỏng của việc xong.
	Lượt khác đang tra thì bỏ lượt. `SO_LOI_LIEN_TIEP` việc liên tiếp ném LoiVimda thì dừng lượt; việc
	chưa tới không nằm trong kết quả.
	"""
	ket_qua = {"da_tra": [], "so_loi": [], "mat_hang_loi": []}
	loi_cong = 0
	if not cac_viec:
		return ket_qua
	try:
		with PhienVimda() as phien:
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
					frappe.log_error(title=f"TBYT: tra VIMDA lỗi: {ten}"[:140])
					ket_qua["so_loi"].append(ten)
				frappe.db.commit()
	except DangTraVimda:
		pass
	return ket_qua


def tra_mot_so(
	phien: PhienVimda, so: str, *, ten: str | None = None, doanh_nghiep: str | None = None
) -> KetQuaSo:
	"""Tra một số, tải mọi tệp của hồ sơ và trang của các bản trước chưa lưu. Không ghi mặt hàng hay hồ sơ.

	`ten`, `doanh_nghiep` chỉ để tìm gợi ý khi không thấy số. Không lấy được tệp để so khớp thì ném
	LoiVimda như mọi lỗi của cổng; tệp kèm theo lỗi thì có Error Log và thiếu trong `tep`.
	"""
	ho_so = tra_so.tra(phien, so, ten=ten, doanh_nghiep=doanh_nghiep)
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
			frappe.log_error(title=f"TBYT: không tải được tệp VIMDA của {so}: {t.nhan}"[:140])
	_tai_ban_truoc(phien, so, ho_so)
	return KetQuaSo(ho_so, doc_phu_luc(ho_so.chi_tiet, tep), tep)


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
			frappe.log_error(title=f"TBYT: không tải được bản trước {ban.lan_cap_nhat} của {so}"[:140])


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
	hang = so.get("chu_so_huu") or item.default_item_manufacturer
	return {
		"ma": item.default_manufacturer_part_no,
		"model": item.tbyt_model,
		"ten": item.item_name,
		"chu_so_huu": (hang and frappe.db.get_value("Manufacturer", hang, "full_name")) or hang,
		"chu_so_huu_la_hang": bool(hang and not so.get("chu_so_huu")),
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
	kq.ho_so.khong_luu_duoc_trang = not lam_rieng(
		f"TBYT: không lưu được trang VIMDA của {ban_ghi_so}",
		_cho_khoa_qua_gio_thi_lam_lai,
		lambda: trang.append(luu_trang(ban_ghi_so, kq.ho_so)),
	)
	luu_ban_truoc(ban_ghi_so, kq.ho_so)
	return trang[0] or None if trang else None
