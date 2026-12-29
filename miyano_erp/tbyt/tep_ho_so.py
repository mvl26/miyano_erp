# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mọi tệp trong hồ sơ VIMDA của một số, kể cả tệp của các bản trước, để không sót giấy tờ nào.

`doc_moi_tep` tải và đọc chữ (có gọi mạng, chưa ghi gì); `ghi` lưu vào TBYT VIMDA File. Tệp mà nhóm trên
cổng nói rõ là giấy gì thì thành chứng từ như `luu_ho_so`. Tệp khác chỉ có gợi ý của máy: nằm ở "Chờ xác
nhận" trên form số lưu hành tới khi người dùng xác nhận loại và hạn, hoặc bỏ qua (quyết định 28/12/2026).
"""

import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin

import frappe
from frappe import _
from frappe.utils import cint, cstr, now

from miyano_erp.tbyt.constants import SCOPE_AUTHORIZATION, SCOPE_DOCTYPE, SCOPE_OWNER
from miyano_erp.tbyt.luu_ho_so import (
	CHUNG_TU,
	ISO,
	SO_LUU_HANH,
	TepTai,
	_chung_tu_da_co,
	_gan_vao_so,
	_luu_chung_tu,
	_luu_rieng,
	_ngay,
	ban_truoc_da_luu,
	ma_chung_tu,
)
from miyano_erp.tbyt.vimda import doc_chu, doc_trang, nhan_dang
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, HoSo, TepVimda
from miyano_erp.tbyt.vimda.ket_noi import CONG, LoiVimda, PhienVimda, TuChoiVimda
from miyano_erp.tbyt.vimda.phu_luc import NHAN_CAP_NHAT, NHAN_KET_QUA

TEP_HO_SO = "TBYT VIMDA File"
CHO_XAC_NHAN, DA_NHAN, BO_QUA = "Chờ xác nhận", "Đã nhận", "Bỏ qua"
BAN_CU, KHONG_CAN = "Bản cũ", "Không cần"
CC_NHOM, CC_TEN, CC_CHU = "Nhóm trên cổng", "Tên tệp", "Nội dung"

# Tệp của chính cổng, hoặc đơn của người nộp: đã rõ là gì, không phải giấy cần lưu riêng.
NHAN_KHONG_CAN = (THEO_PHU_LUC, NHAN_KET_QUA, NHAN_CAP_NHAT)
DAU_NHAN_KHONG_CAN = ("văn bản đề nghị", "văn bản công bố")
# Tổng cho một lần tra một hồ sơ. Phần chưa kịp thì lần tra sau làm tiếp.
GIAY_DOC = 8 * 60
TOI_DA_TAI = 200 * 1024 * 1024


@dataclass
class TepDaDoc:
	nhan: str
	url: str
	ten: str
	ma_ho_so: str
	lan: int
	hien_hanh: bool
	noi_dung: bytes | None = field(default=None, repr=False)
	chu: str = field(default="", repr=False)
	du: bool = False
	doc_lai: bool = False
	co_san: str | None = None  # bản ghi TBYT VIMDA File đã có; `noi_dung` trống là không có gì mới

	@property
	def ten_hien(self) -> str:
		return self.ten or self.nhan


def la_khong_can(nhan: str) -> bool:
	return nhan in NHAN_KHONG_CAN or nhan.casefold().startswith(DAU_NHAN_KHONG_CAN)


# --- Tải và đọc ---


def doc_moi_tep(phien: PhienVimda, so: str, ho_so: HoSo, tep: dict[str, bytes]) -> list[TepDaDoc]:
	"""Mọi tệp của hồ sơ, bản mới nhất trước, kèm chữ đọc được.

	`tep` là các tệp của bản hiện hành vừa tải. Tệp đã đọc ở lần tra trước thì lấy lại chữ đã lưu. Tệp của
	bản trước không tải được thì có Error Log và nằm trong danh sách với `doc_lai`, lần tra sau tải lại.
	Tự commit để không giữ giao dịch đọc trong lúc chờ mạng.
	"""
	ban_ghi_so = frappe.db.get_value(SO_LUU_HANH, {"so_luu_hanh": so})
	da_co = _tep_da_co(ban_ghi_so)
	cac_tep = _liet_ke(ban_ghi_so, ho_so)
	frappe.db.commit()

	het_gio = time.monotonic() + GIAY_DOC
	con_tai = TOI_DA_TAI
	for t in cac_tep:
		cu = da_co.get(t.url)
		if cu:
			t.co_san, t.chu, t.du, t.doc_lai = cu.name, cu.chu or "", bool(cu.da_doc), bool(cu.doc_lai)
			if not t.doc_lai:
				continue
		if t.hien_hanh:
			t.noi_dung = tep.get(t.url)
		else:
			t.noi_dung = cu and _tren_dia(cu.tep)
			if t.noi_dung is None and con_tai > 0:
				try:
					t.noi_dung = phien.lay_tep(t.url)
					con_tai -= len(t.noi_dung)
				except LoiVimda as e:
					t.doc_lai = not isinstance(e, TuChoiVimda)
					frappe.log_error(
						title=f"TBYT: không tải được tệp VIMDA bản {t.lan} của {so}: {t.ten_hien}"[:140],
						message=frappe.get_traceback(),
					)
					continue
		if t.noi_dung is None:
			t.doc_lai = True
			continue
		kq = doc_chu.doc_tep(t.noi_dung, min(doc_chu.THOI_GIAN_MOT_TEP, het_gio - time.monotonic()))
		t.chu, t.du, t.doc_lai = kq.chu, kq.du, kq.doc_lai
	return cac_tep


def _liet_ke(ban_ghi_so: str | None, ho_so: HoSo) -> list[TepDaDoc]:
	cac_ban = [(ho_so.ma_ho_so, max((b.lan_cap_nhat for b in ho_so.ban_truoc), default=-1) + 1, True)]
	cac_tep = [ho_so.chi_tiet.tep]
	for ban in ho_so.ban_truoc:
		cac_ban.append((ban.ma_ho_so, ban.lan_cap_nhat, False))
		cac_tep.append(_tep_cua_ban_truoc(ban_ghi_so, ho_so, ban))
	theo_url = {}
	for (ma, lan, hien_hanh), ds in zip(cac_ban, cac_tep, strict=True):
		for t in ds:
			url = urljoin(CONG, t.url)
			if url not in theo_url and (hien_hanh or not la_khong_can(t.nhan)):
				# giữ địa chỉ như trên trang cho bản hiện hành: `tep` khoá theo địa chỉ đó
				theo_url[url] = TepDaDoc(t.nhan, t.url if hien_hanh else url, t.ten, ma, lan, hien_hanh)
	return list(theo_url.values())


def _tep_cua_ban_truoc(ban_ghi_so: str | None, ho_so: HoSo, ban) -> list[TepVimda]:
	if html := ho_so.html_ban_truoc.get(ban.url_chi_tiet):
		return doc_trang.doc_chi_tiet(html).tep
	da_luu = ban_ghi_so and ban_truoc_da_luu(ban_ghi_so, ban)
	trang = da_luu and _tren_dia(da_luu["tep"])
	return doc_trang.doc_tep_ban_luu(trang.decode("utf-8", "replace")) if trang else []


def _tep_da_co(ban_ghi_so: str | None) -> dict[str, dict]:
	if not ban_ghi_so:
		return {}
	truong = ["name", "url", "tep", "chu", "da_doc", "doc_lai"]
	theo_url = {d.url: d for d in frappe.get_all(TEP_HO_SO, {"so_luu_hanh": ban_ghi_so}, truong)}
	return theo_url | {d.url.removeprefix(CONG): d for d in theo_url.values()}


def _tren_dia(url: str | None) -> bytes | None:
	"""Nội dung tệp đã lưu, None khi không còn."""
	ten = url and frappe.db.get_value("File", {"file_url": url})
	if not ten:
		return None
	duong_dan = Path(frappe.get_doc("File", ten).get_full_path())
	return duong_dan.read_bytes() if duong_dan.is_file() else None


# --- Lưu ---


def ghi(ban_ghi_so: str, ho_so: HoSo, cac_tep: list[TepDaDoc]) -> None:
	"""Lưu các tệp vừa đọc, tạo chứng từ cho tệp của bản trước mà nhóm trên cổng đã nói rõ loại.

	Gọi sau `luu_ho_so.luu_tep`, trong cùng giao dịch: khoá số và hãng đã giữ, chứng từ của bản hiện hành
	đã có. Mỗi loại chỉ lấy tệp mới nhất; tệp cũ hơn cùng loại là "Bản cũ". Không đụng tệp người dùng đã xử lý.
	"""
	so = frappe.get_doc(SO_LUU_HANH, ban_ghi_so)
	cu = {
		d.name: d
		for d in frappe.get_all(
			TEP_HO_SO,
			{"so_luu_hanh": ban_ghi_so},
			["name", "url", "trang_thai", "loai_doan", "sha256", "lan_cap_nhat", "ma_ho_so", "nguoi_xu_ly"],
		)
	}
	da_co_url = {d.url for d in cu.values()}
	# {loại: các lần cập nhật đã có tệp của loại đó}, để biết tệp nào là bản cũ
	co_loai = {}
	for d in cu.values():
		if d.trang_thai in (CHO_XAC_NHAN, DA_NHAN) and d.loai_doan:
			co_loai.setdefault(d.loai_doan, set()).add(cint(d.lan_cap_nhat))
	da_thay = {d.sha256 for d in cu.values() if d.sha256}

	for t in cac_tep:
		dong = cu.get(t.co_san)
		if (t.co_san and (not dong or dong.nguoi_xu_ly or t.noi_dung is None)) or (
			not t.co_san and urljoin(CONG, t.url) in da_co_url
		):
			continue
		_luu_rieng(
			f"TBYT: không ghi được tệp VIMDA của {ban_ghi_so}: {t.ten_hien}"[:140],
			_ghi_mot_tep,
			so,
			ho_so,
			t,
			dong,
			cac_tep,
			co_loai,
			da_thay,
		)


def _ghi_mot_tep(so, ho_so: HoSo, t: TepDaDoc, dong, cac_tep, co_loai: dict, da_thay: set) -> None:
	loai, can_cu, trai_nhom = _doan(t)
	tep = TepTai(t.nhan, t.url, t.noi_dung) if t.noi_dung else None
	moi_hon = any(lan > t.lan for lan in co_loai.get(loai, ()))
	chung_tu = None
	if la_khong_can(t.nhan):
		trang_thai = KHONG_CAN
	elif moi_hon or (tep and not dong and tep.sha256 in da_thay):
		trang_thai = BAN_CU
	elif can_cu == CC_NHOM and not trai_nhom and not _nhieu_iso(t, loai, cac_tep):
		trang_thai, chung_tu = _nhan_theo_nhom(so, ho_so, t, loai, tep)
	else:
		trang_thai = CHO_XAC_NHAN
		# nội dung trái với nhóm: `luu_tep` có thể đã ghi tệp này thành chứng từ của nhóm đó
		hien_tai = _chung_tu_hien_tai(so, loai) if tep and trai_nhom else None
		chung_tu = hien_tai.name if hien_tai and hien_tai.sha256 == tep.sha256 else None

	if trang_thai in (CHO_XAC_NHAN, DA_NHAN) and loai:
		co_loai.setdefault(loai, set()).add(t.lan)
		_cat_ban_cu(so.name, loai, t.lan)
	if tep:
		da_thay.add(tep.sha256)
	doc = frappe.get_doc(TEP_HO_SO, dong.name) if dong else frappe.new_doc(TEP_HO_SO)
	doc.update(
		{
			"so_luu_hanh": so.name,
			"trang_thai": trang_thai,
			"loai_doan": loai,
			"can_cu": can_cu,
			"trai_nhom": cint(trai_nhom),
			"ngay_cap_doan": nhan_dang.ngay_cap(t.chu),
			"ngay_het_han_doan": nhan_dang.ngay_het_han(t.chu),
			"nhom": t.nhan,
			"ten_goc": t.ten[:255],
			"tep": _noi_luu(so, chung_tu, tep),
			"url": urljoin(CONG, t.url),
			"ma_ho_so": t.ma_ho_so,
			"lan_cap_nhat": t.lan,
			"sha256": tep and tep.sha256,
			"chung_tu": chung_tu,
			"da_doc": cint(t.du),
			"doc_lai": cint(t.doc_lai),
			"chu": t.chu,
		}
	)
	doc.save(ignore_permissions=True)


def _cat_ban_cu(ban_ghi_so: str, loai: str, lan: int) -> None:
	"""Hồ sơ vừa cập nhật giấy mới: tệp cùng loại của bản trước đang chờ thì không phải xem nữa."""
	loc = {
		"so_luu_hanh": ban_ghi_so,
		"loai_doan": loai,
		"trang_thai": CHO_XAC_NHAN,
		"lan_cap_nhat": ["<", lan],
	}
	for ten in frappe.get_all(TEP_HO_SO, loc, pluck="name"):
		frappe.db.set_value(TEP_HO_SO, ten, "trang_thai", BAN_CU)


def _doan(t: TepDaDoc) -> tuple[str | None, str | None, bool]:
	"""(loại, căn cứ, nội dung có trái với nhóm trên cổng không). Nhóm trên cổng thắng, máy chỉ cảnh báo."""
	if la_khong_can(t.nhan):
		return None, None, False
	theo_nhom, theo_chu, theo_ten = ma_chung_tu(t.nhan), nhan_dang.theo_chu(t.chu), nhan_dang.theo_ten(t.ten)
	if theo_nhom:
		return theo_nhom, CC_NHOM, bool(theo_chu and theo_chu != theo_nhom)
	if theo_chu:
		return theo_chu, CC_CHU, False
	return theo_ten, theo_ten and CC_TEN, False


def _nhieu_iso(t: TepDaDoc, loai: str, cac_tep: list[TepDaDoc]) -> bool:
	"""Như `luu_tep`: hai giấy ISO trong một bản thì không rõ giấy nào của hãng."""
	return loai == ISO and sum(k.lan == t.lan and ma_chung_tu(k.nhan) == ISO for k in cac_tep) > 1


def _nhan_theo_nhom(so, ho_so: HoSo, t: TepDaDoc, loai: str, tep: TepTai | None) -> tuple[str, str | None]:
	"""(trạng thái, chứng từ mang đúng tệp này). Bản hiện hành thì `luu_tep` đã tạo chứng từ nếu được."""
	if not tep:
		return CHO_XAC_NHAN, None
	hien_tai = _chung_tu_hien_tai(so, loai)
	if not hien_tai and not t.hien_hanh:
		_luu_chung_tu(so, loai, _ngay(ho_so.chi_tiet.ngay_cap), [tep], set(), [], [])
		hien_tai = _chung_tu_hien_tai(so, loai)
	if not hien_tai:
		return CHO_XAC_NHAN, None
	return DA_NHAN, hien_tai.name if hien_tai.sha256 == tep.sha256 else None


def _doi_tuong(so, loai: str) -> tuple[str | None, str | None]:
	"""(DocType, tên) mà giấy loại này gắn vào khi biết số; loại gắn vào lô, mặt hàng… thì (None, None)."""
	cap = frappe.db.get_value("TBYT Document Type", loai, "scope_level")
	ten = {SCOPE_AUTHORIZATION: so.name, SCOPE_OWNER: so.chu_so_huu}.get(cap)
	return (SCOPE_DOCTYPE[cap], ten) if ten else (None, None)


def _chung_tu_hien_tai(so, loai: str) -> dict | None:
	scope_doctype, ten = _doi_tuong(so, loai)
	return next((d for d in _chung_tu_da_co(loai, scope_doctype, ten) if d.is_active), None) if ten else None


def _noi_luu(so, chung_tu: str | None, tep: TepTai | None) -> str | None:
	if not tep:
		return None
	return (chung_tu and frappe.db.get_value(CHUNG_TU, chung_tu, "file")) or _gan_vao_so(
		so, tep.ten, tep.noi_dung
	)


# --- Form số lưu hành ---


@frappe.whitelist()
def danh_sach(authorization: str) -> list[dict]:
	"""Mọi tệp VIMDA của số. `can_xem`: người dùng còn phải xác nhận loại, hoặc ghi hạn máy đọc được."""
	frappe.has_permission(SO_LUU_HANH, "read", authorization, throw=True)
	cac_dong = frappe.get_all(
		TEP_HO_SO,
		{"so_luu_hanh": authorization},
		[
			"name",
			"trang_thai",
			"loai_doan",
			"can_cu",
			"trai_nhom",
			"ngay_cap_doan",
			"ngay_het_han_doan",
			"nhom",
			"ten_goc",
			"tep",
			"url",
			"lan_cap_nhat",
			"chung_tu",
			"nguoi_xu_ly",
			"da_doc",
		],
		order_by="lan_cap_nhat desc, creation",
	)
	vo_han = set(
		frappe.get_all(
			CHUNG_TU,
			{
				"name": ["in", [d.chung_tu for d in cac_dong if d.chung_tu]],
				"is_active": 1,
				"khong_thoi_han": 1,
			},
			pluck="name",
		)
	)
	ten_loai = dict(frappe.get_all("TBYT Document Type", fields=["name", "document_name"], as_list=True))
	for d in cac_dong:
		d.ten_loai = ten_loai.get(d.loai_doan)
		d.ghi_han = bool(d.ngay_het_han_doan and d.chung_tu in vo_han and not d.nguoi_xu_ly)
		d.can_xem = d.trang_thai == CHO_XAC_NHAN or d.ghi_han
	return cac_dong


def so_tep_cho(ban_ghi_so: str | None) -> int:
	return (
		frappe.db.count(TEP_HO_SO, {"so_luu_hanh": ban_ghi_so, "trang_thai": CHO_XAC_NHAN})
		if ban_ghi_so
		else 0
	)


@frappe.whitelist(methods=["POST"])
def xac_nhan(
	tep: str,
	loai: str,
	ngay_cap: str,
	khong_thoi_han: int = 0,
	ngay_het_han: str | None = None,
	so_hieu: str | None = None,
) -> str:
	"""Người dùng xác nhận tệp là giấy loại `loai`: tạo TBYT Regulatory Document, trả tên của nó.

	Đang có bản hiệu lực cùng loại thì bản mới thay bản đó. Tệp đã thành chứng từ cùng loại thì chỉ ghi
	lại ngày trên chứng từ đó.
	"""
	dong, so = _khoa_de_xu_ly(tep)
	if not dong.tep:
		frappe.throw(_("This file has not been downloaded from VIMDA yet."))
	scope_doctype, doi_tuong = _doi_tuong(so, loai)
	if not doi_tuong:
		frappe.throw(
			_("Document type {0} cannot be recorded from a marketing authorization number.").format(loai)
		)
	hien_tai = _chung_tu_hien_tai(so, loai)
	if hien_tai and hien_tai.name == dong.chung_tu:
		doc = frappe.get_doc(CHUNG_TU, hien_tai.name)
	else:
		doc = frappe.new_doc(CHUNG_TU)
		doc.update({"document_type": loai, "file": dong.tep, "thay_the_cho": hien_tai and hien_tai.name})
		# Bản cũ phủ nhiều số thì bản thay phủ đủ các số đó, không thì chúng mất giấy
		for ten in _pham_vi(hien_tai and hien_tai.name) or [doi_tuong]:
			doc.append("pham_vi", {"scope_doctype": scope_doctype, "scope_name": ten})
		doc.update({"tu_vimda": 1, "url_nguon": dong.url, "sha256": dong.sha256})
		doc.flags.tbyt_tu_vimda = True
	doc.update(
		{
			"ngay_cap": ngay_cap,
			"khong_thoi_han": cint(khong_thoi_han),
			"ngay_het_han": None if cint(khong_thoi_han) else ngay_het_han,
			"so_hieu": cstr(so_hieu).strip() or doc.so_hieu,
		}
	)
	doc.save()
	if dong.chung_tu and dong.chung_tu != doc.name:
		# Cùng tệp này từng được ghi thành giấy loại khác theo nhóm trên cổng: bản đó sai
		sai = frappe.get_doc(CHUNG_TU, dong.chung_tu)
		if cint(sai.is_active):
			sai.is_active = 0
			sai.save(ignore_permissions=True)
	_ghi_xu_ly(dong, trang_thai=DA_NHAN, loai_doan=loai, chung_tu=doc.name)
	return doc.name


@frappe.whitelist(methods=["POST"])
def bo_qua(tep: str) -> None:
	"""Tệp không phải giấy cần lưu. Có tệp cũ hơn từng bị coi là bản cũ của nó thì đưa tệp đó ra xem lại."""
	dong, so = _khoa_de_xu_ly(tep)
	if dong.trang_thai != CHO_XAC_NHAN:
		frappe.throw(_("Only files waiting for confirmation can be skipped."))
	_ghi_xu_ly(dong, trang_thai=BO_QUA)
	if dong.loai_doan and not _chung_tu_hien_tai(so, dong.loai_doan):
		loc = {"so_luu_hanh": so.name, "loai_doan": dong.loai_doan}
		if not frappe.db.exists(TEP_HO_SO, {**loc, "trang_thai": CHO_XAC_NHAN}):
			cu = frappe.db.get_value(
				TEP_HO_SO, {**loc, "trang_thai": BAN_CU}, order_by="lan_cap_nhat desc, creation"
			)
			if cu:
				frappe.db.set_value(TEP_HO_SO, cu, "trang_thai", CHO_XAC_NHAN)


def _khoa_de_xu_ly(tep: str):
	"""(bản ghi tệp, bản ghi số), sau khi xét quyền ghi trên số. Khoá số trước như mọi chỗ khác của module."""
	ten_so = frappe.db.get_value(TEP_HO_SO, tep, "so_luu_hanh")
	if not ten_so:
		frappe.throw(_("Not found"), frappe.DoesNotExistError)
	frappe.has_permission(SO_LUU_HANH, "write", ten_so, throw=True)
	so = frappe.get_doc(SO_LUU_HANH, ten_so, for_update=True)
	return frappe.get_doc(TEP_HO_SO, tep, for_update=True), so


def _pham_vi(chung_tu: str | None) -> list[str]:
	if not chung_tu:
		return []
	loc = {"parent": chung_tu, "parenttype": CHUNG_TU}
	return frappe.get_all("TBYT Document Scope", loc, pluck="scope_name", order_by="idx")


def _ghi_xu_ly(dong, **truong) -> None:
	dong.db_set({**truong, "nguoi_xu_ly": frappe.session.user, "thoi_diem_xu_ly": now()})
