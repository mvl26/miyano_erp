# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lưu tệp và trang chi tiết tải từ VIMDA làm bằng chứng (FR-07 điểm 1).

Tệp có nhãn nhận ra được thành TBYT Regulatory Document, các tệp khác chỉ gắn vào bản ghi Số lưu hành.
Tệp giữ nguyên bản gốc, kể cả khi trong đó có dữ liệu cá nhân: đó là chứng từ, có mã băm. Mọi tệp đều
riêng tư. Các hàm ở đây không gọi mạng, không commit.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit

import frappe
from frappe.core.doctype.file.utils import get_content_hash
from frappe.utils import cint, getdate
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt.constants import AUTH_DOCUMENT_BY_CLASS, SCOPE_AUTHORIZATION, SCOPE_DOCTYPE, SCOPE_OWNER
from miyano_erp.tbyt.folders import ensure_folder, slugify
from miyano_erp.tbyt.trang_thai import lam_rieng
from miyano_erp.tbyt.vimda.ket_noi import CONG
from miyano_erp.tbyt.vimda.loc_trang import loc_trang

if TYPE_CHECKING:
	from miyano_erp.tbyt.vimda.doc_trang import DongHoSo, HoSo
	from miyano_erp.tbyt.vimda.phu_luc import DongPhuLuc, PhuLuc

SO_LUU_HANH = "TBYT Marketing Authorization"
CHUNG_TU = "TBYT Regulatory Document"
ISO = "iso_13485_nha_san_xuat"

# Văn bản cấp số. Bản "cập nhật" là thông báo thay đổi, không thay được văn bản gốc.
NHAN_KET_QUA = "Thông tin công bố"

# Nhãn nhóm giấy tờ trên cổng, đã đưa về chữ thường và "thiết bị y tế". Nhãn cho nộp một trong hai loại
# giấy ("… hoặc Phiếu tiếp nhận …", "… hoặc bản tiêu chuẩn …") thì không đoán.
NHAN_CHUNG_TU = (
	(r"bản (kết quả )?phân loại\b", "ban_ket_qua_phan_loai"),
	(r"mẫu nhãn\b", "mau_nhan_hang_hoa"),
	(r"tài liệu hướng dẫn sử dụng\b", "hdsd_tieng_viet"),
	(r"tài liệu mô tả tóm tắt kỹ thuật\b", "tai_lieu_ky_thuat_csdt"),
	(r"giấy chứng nhận đạt tiêu chuẩn quản lý chất lượng\b", ISO),
	(r"giấy ủy quyền của chủ sở hữu\b", "giay_uy_quyen_csh"),
	(r"giấy xác nhận đủ điều kiện bảo hành\b", "giay_xac_nhan_bao_hanh"),
	(r"giấy chứng nhận lưu hành tự do\b(?!.*hoặc phiếu tiếp nhận)", "cfs_giay_luu_hanh"),
	(r"giấy lưu hành đối với thiết bị y tế nhập khẩu\.?$", "cfs_giay_luu_hanh"),
	(r"giấy chứng nhận hợp chuẩn\.?$", "hop_chuan_hop_quy"),
)

# Đuôi khác lưu thành .bin, để trình duyệt chỉ tải về chứ không mở (html, svg chạy được mã).
DUOI_TEP = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".jpeg", ".png", ".zip", ".rar")

# Tham số của trang chi tiết chỉ nói đã tìm bằng gì, ở trang mấy; hồ sơ nằm ở hoSoId, vanBanId.
THAM_SO_TIM = re.compile(r"redirect|(^|_)(keyword|tenTTBYT|tenDoanhNghiep|tthcId|delta|cur)$", re.IGNORECASE)


@dataclass
class TepTai:
	nhan: str
	url: str
	noi_dung: bytes

	@property
	def sha256(self) -> str:
		return hashlib.sha256(self.noi_dung).hexdigest()

	@property
	def ten(self) -> str:
		"""Tên tệp trên máy chủ: nhãn và đầu mã băm, đuôi theo địa chỉ trên cổng."""
		duoi = os.path.splitext(unquote(urlsplit(self.url).path))[1].lower()
		duoi = duoi if duoi in DUOI_TEP else ".bin"
		return f"VIMDA__{slugify(self.nhan)[:60]}__{self.sha256[:12]}{duoi}"


def rut_gon_url(url: str) -> str:
	"""URL đầy đủ của một trang trên cổng, bỏ phần đã tìm: cùng hồ sơ thì cùng URL dù tra bằng từ khoá nào.

	Chỉ để lưu và in. Tải trang thì dùng URL gốc.
	"""
	phan = urlsplit(urljoin(CONG, url))
	tham_so = parse_qsl(phan.query, keep_blank_values=True)
	return phan._replace(query=urlencode([(k, v) for k, v in tham_so if not THAM_SO_TIM.search(k)])).geturl()


def ma_chung_tu(nhan: str) -> str | None:
	"""Loại chứng từ (`document_key`) của một nhãn tệp trên cổng, None nếu không nhận ra.

	Nhãn "Thông tin công bố" cũng trả None: loại của nó tuỳ phân loại A/B hay C/D, `luu_tep` tự lo.
	"""
	gon = " ".join(unicodedata.normalize("NFC", nhan).casefold().split()).replace("uỷ quyền", "ủy quyền")
	gon = re.sub(r"\b(trang thiết bị y tế|ttbyt|tbyt)\b", "thiết bị y tế", gon)
	return next((ma for mau, ma in NHAN_CHUNG_TU if re.match(mau, gon)), None)


def luu_tep(so_luu_hanh: str, ho_so: HoSo, tep: dict[str, bytes]) -> list[str]:
	"""Lưu các tệp đã tải (khoá là `TepVimda.url`) của hồ sơ; trả tên các chứng từ VIMDA đang hiệu lực.

	`so_luu_hanh` là tên bản ghi TBYT Marketing Authorization. Chạy lại với cùng nội dung thì không tạo
	thêm gì. Tệp nào không lưu được thì có Error Log, các tệp khác vẫn lưu; `ho_so.tep_da_luu` ghi lại
	các tệp đã lưu cho `truong_ket_qua`.

	Khoá bản ghi số rồi tới Manufacturer, giữ tới hết giao dịch: chứng từ gắn vào một trong hai, nên hai
	phiên không cùng tạo một loại. Thứ tự chung của module: số, Manufacturer, Item. Phải gọi trước khi
	khoá Item, và trong giao dịch mới mở (chưa đọc chứng từ), không thì đọc phải ảnh chụp cũ.
	"""
	ho_so.tep_da_luu = set()
	if not ho_so.chi_tiet:
		return []
	so = frappe.get_doc(SO_LUU_HANH, so_luu_hanh, for_update=True)
	if so.chu_so_huu:
		frappe.db.get_value("Manufacturer", so.chu_so_huu, "name", for_update=True)
	nhieu_iso = sum(ma_chung_tu(t.nhan) == ISO for t in ho_so.chi_tiet.tep) > 1
	theo_loai = {}
	for t in ho_so.chi_tiet.tep:
		if tep.get(t.url):
			loai = AUTH_DOCUMENT_BY_CLASS.get(so.phan_loai) if t.nhan == NHAN_KET_QUA else ma_chung_tu(t.nhan)
			if loai == ISO and nhieu_iso:
				loai = None  # không rõ tệp nào của hãng, tệp nào của nhà nhập khẩu
			theo_loai.setdefault(loai, []).append(TepTai(t.nhan, t.url, tep[t.url]))

	chung_tu = []
	for loai, cac_tep in theo_loai.items():
		da_vao_chung_tu = []
		if loai:
			_luu_rieng(
				f"TBYT: không lưu được chứng từ {loai} của {so.name} từ VIMDA",
				_luu_chung_tu,
				so,
				loai,
				_ngay(ho_so.chi_tiet.ngay_cap),
				cac_tep,
				{urljoin(CONG, t.url) for t in ho_so.chi_tiet.tep if not tep.get(t.url)},
				chung_tu,
				da_vao_chung_tu,
			)
		for t in cac_tep:
			if t.sha256 in da_vao_chung_tu or _luu_rieng(
				f"TBYT: không lưu được tệp VIMDA của {so.name}: {t.url}"[:140],
				_gan_vao_so,
				so,
				t.ten,
				t.noi_dung,
			):
				ho_so.tep_da_luu.add(t.url)
	return chung_tu


def luu_trang(so_luu_hanh: str, ho_so: HoSo) -> str | None:
	"""Lưu bản tải trang chi tiết, đã lọc dữ liệu cá nhân, vào bản ghi số; trả URL của tệp.

	Rỗng khi hồ sơ không có trang chi tiết (không thấy, hoặc chỉ còn ở trang Thu hồi). Đặt URL này vào
	`TBYT VIMDA Check.tep`: Frappe tự tạo thêm File gắn với bản ghi đó. None khi bộ lọc từ chối trang.
	"""
	if not ho_so.html_chi_tiet:
		return ""
	trang = _loc(
		f"TBYT: không lọc được trang VIMDA của {so_luu_hanh}",
		ho_so.html_chi_tiet,
		ho_so.so,
		ho_so.ma_ho_so,
		ho_so.url,
	)
	if trang is None:
		return None
	ten = f"VIMDA__{slugify(ho_so.so)[:60]}__{slugify(ho_so.ma_ho_so)[:60]}.html"
	return _gan_vao_so(frappe.get_doc(SO_LUU_HANH, so_luu_hanh), ten, trang.encode())


def _loc(tieu_de_loi: str, html: str, so: str, ma_ho_so: str, url: str) -> str | None:
	"""`loc_trang`; hỏng thì ghi Error Log, không kèm trang thô còn họ tên, số điện thoại, và trả None."""
	try:
		return loc_trang(html, so, ma_ho_so, rut_gon_url(url))
	except JobTimeoutException:
		raise
	except Exception:
		frappe.log_error(title=tieu_de_loi[:140], message=frappe.get_traceback())
		return None


def luu_ban_truoc(so_luu_hanh: str, ho_so: HoSo) -> None:
	"""Lưu trang của các bản trước vừa tải (`html_ban_truoc`), đã lọc, vào bản ghi số.

	`ho_so.ban_truoc_da_luu` ghi lại bản nào có trên hệ thống, kể cả từ lần tra trước, cho `truong_ket_qua`.
	"""
	so = frappe.get_doc(SO_LUU_HANH, so_luu_hanh)
	ho_so.ban_truoc_da_luu = {}
	for ban in ho_so.ban_truoc:
		if ban.url_chi_tiet in ho_so.html_ban_truoc and not ban_truoc_da_luu(so_luu_hanh, ban):
			tieu_de_loi = f"TBYT: không lưu được bản trước {ban.lan_cap_nhat} của {so_luu_hanh}"
			# Ghi cả lần cập nhật vào trang: nội dung không trùng với tệp nào khác, nên luôn có tệp mang tên này
			ma = f"{ban.ma_ho_so} (bản {ban.lan_cap_nhat})"
			trang = _loc(tieu_de_loi, ho_so.html_ban_truoc[ban.url_chi_tiet], ban.so, ma, ban.url_chi_tiet)
			if trang is not None:
				_luu_rieng(tieu_de_loi, _gan_vao_so, so, f"{_ten_ban_truoc(ban)}.html", trang.encode())
		if da_luu := ban_truoc_da_luu(so_luu_hanh, ban):
			ho_so.ban_truoc_da_luu[ban.url_chi_tiet] = da_luu


def ban_truoc_da_luu(so_luu_hanh: str, ban: DongHoSo) -> dict | None:
	"""{"tep": URL, "sha256"} của trang bản trước đã lưu cho số này, None nếu chưa có, mất tệp hoặc không đọc được."""
	da_luu = []

	def doc(ten: str) -> None:
		tep = frappe.get_doc("File", ten)
		duong_dan = Path(tep.get_full_path())
		if duong_dan.is_file():
			sha256 = hashlib.sha256(duong_dan.read_bytes()).hexdigest()
			da_luu.append({"tep": tep.file_url, "sha256": sha256})

	# So tên ở đây, không dùng `like`: "_" là ký tự đại diện, mà Frappe v15 không cho thoát nó.
	for tep in frappe.get_all(
		"File",
		{"attached_to_doctype": SO_LUU_HANH, "attached_to_name": so_luu_hanh},
		["name", "file_name"],
		order_by="creation",
	):
		# Frappe thêm đuôi vào tên khi trùng tên tệp trên đĩa
		if (tep.file_name or "").startswith(_ten_ban_truoc(ban)):
			lam_rieng(f"TBYT: không đọc được tệp {tep.name} của {so_luu_hanh}", doc, tep.name)
			if da_luu:
				return da_luu[0]
	return None


def _ten_ban_truoc(ban: DongHoSo) -> str:
	return f"VIMDA__{slugify(ban.so)[:50]}__{slugify(ban.ma_ho_so)[:50]}__ban_{ban.lan_cap_nhat:03d}"


def _mot_ban_truoc(ho_so: HoSo, ban: DongHoSo) -> dict:
	da_luu = ho_so.ban_truoc_da_luu.get(ban.url_chi_tiet)
	da_tai = ban.url_chi_tiet in ho_so.html_ban_truoc
	return {
		"lan": ban.lan_cap_nhat,
		"ma_ho_so": ban.ma_ho_so,
		"trang_thai": ban.trang_thai,
		"url": rut_gon_url(ban.url_chi_tiet),
		**(da_luu or {"tep": None, "sha256": None}),
		"loi": None if da_luu else ("Không lưu được" if da_tai else "Không tải được"),
	}


def truong_ket_qua(
	ho_so: HoSo,
	phu_luc: PhuLuc | None = None,
	dong: DongPhuLuc | None = None,
	tep: dict[str, bytes] | None = None,
) -> dict:
	"""Các trường của TBYT VIMDA Check đọc từ hồ sơ, để truyền vào `doi_chieu.ghi_ket_qua_tra`.

	`dong` là dòng phụ lục khớp với mặt hàng. `du_lieu` giữ cả phụ lục cho lần tra sau so lại, và mã băm
	mọi tệp đã tải, kể cả tệp không thành chứng từ; `da_luu` là tệp đã lưu ở lần `luu_tep` gần nhất của
	hồ sơ này, `ban_truoc` theo `luu_ban_truoc`, nên gọi hai hàm đó trước. Kết luận, trường lệch và `tep` do người gọi thêm.
	"""
	ct = ho_so.chi_tiet
	du_lieu = {"so": ho_so.so, "nghi_thu_hoi": ho_so.nghi_thu_hoi}
	if ct:
		du_lieu["khong_luu_duoc_trang"] = ho_so.khong_luu_duoc_trang
		du_lieu["ban_truoc"] = [_mot_ban_truoc(ho_so, ban) for ban in ho_so.ban_truoc]
		du_lieu |= asdict(ct)
		du_lieu["tep"] = [
			{
				"nhan": t.nhan,
				"url": urljoin(CONG, t.url),
				"sha256": hashlib.sha256(tep[t.url]).hexdigest() if tep and tep.get(t.url) else None,
				"da_luu": t.url in ho_so.tep_da_luu,
			}
			for t in ct.tep
		]
	if phu_luc:
		du_lieu["phu_luc"] = [asdict(d) for d in phu_luc.dong]
		du_lieu["han_tren_giay"] = phu_luc.han_tren_giay and phu_luc.han_tren_giay.isoformat()
	dong_luu = (asdict(dong) if dong else {}) | ({"chu_so_huu": ct.chu_so_huu} if ct else {})
	return {
		"url": rut_gon_url(ho_so.url) if ho_so.url else None,
		"trang_thai_vimda": ho_so.trang_thai,
		"bi_thu_hoi": cint(ho_so.bi_thu_hoi),
		"ma_ho_so": ho_so.ma_ho_so,
		"ngay_cap": _ngay(ct.ngay_cap) if ct else None,
		"phan_loai_vimda": ct.loai if ct else None,
		"can_doc_file_goc": cint(phu_luc.can_doc_file_goc) if phu_luc else 0,
		"vi_tri_phu_luc": phu_luc.vi_tri if phu_luc else None,
		"dong_phu_luc": _json(dong_luu),
		"goi_y": _json(
			[
				asdict(d)
				| {k: getattr(d, k) and rut_gon_url(getattr(d, k)) for k in ("url_chi_tiet", "url_lich_su")}
				for d in ho_so.goi_y
			]
		),
		"du_lieu": _json(du_lieu),
	}


def _luu_chung_tu(
	so,
	loai: str,
	ngay_cap: date | None,
	cac_tep: list[TepTai],
	chua_tai: set[str],
	chung_tu: list[str],
	da_vao: list[str],
) -> None:
	"""Một loại chứng từ có nhiều nhất một bản hiệu lực: lấy tệp đầu trong nhóm, tệp sau chỉ gắn vào số.

	Tệp của bản hiệu lực còn trên hồ sơ mà lần này chưa tải được (`chua_tai`) thì giữ bản đó.
	Không đụng bản người dùng nhập, và bản VIMDA mà người dùng đã mở rộng cho số khác hoặc đã ngừng dùng.
	"""
	cap = frappe.db.get_value("TBYT Document Type", loai, "scope_level")
	doi_tuong = {SCOPE_AUTHORIZATION: so.name, SCOPE_OWNER: so.chu_so_huu}.get(cap)
	if not doi_tuong or not ngay_cap:
		return
	da_co = _chung_tu_da_co(loai, SCOPE_DOCTYPE[cap], doi_tuong)
	hien_tai = next((d for d in da_co if d.is_active), None)
	if hien_tai and (not hien_tai.tu_vimda or hien_tai.so_pham_vi > 1):
		return
	trung = next((t.sha256 for t in cac_tep if hien_tai and t.sha256 == hien_tai.sha256), None)
	if trung:
		chung_tu.append(hien_tai.name)
		da_vao.append(trung)
		return

	if hien_tai and hien_tai.url_nguon in chua_tai:
		chung_tu.append(hien_tai.name)
		return

	cung_cho = (t for t in cac_tep if hien_tai and urljoin(CONG, t.url) == hien_tai.url_nguon)
	moi = next(cung_cho, cac_tep[0])
	tung_co = any(d.sha256 == moi.sha256 for d in da_co)
	if tung_co and not hien_tai:
		return
	# Giấy của chủ sở hữu dùng chung cho nhiều số: hồ sơ cũ hơn không đè, và hai hồ sơ không thay nhau mãi.
	if cap == SCOPE_OWNER and hien_tai and (tung_co or ngay_cap < getdate(hien_tai.ngay_cap)):
		return

	han = None
	# Số thuộc loại có thời hạn thì không bao giờ ghi giấy là vô thời hạn, kể cả khi bản ghi số khai trái nhau.
	if moi.nhan == NHAN_KET_QUA and (so.loai_co_thoi_han or not cint(so.khong_thoi_han)):
		han = so.ngay_het_han and getdate(so.ngay_het_han)
		if not han or han < ngay_cap:
			frappe.log_error(
				title=f"TBYT: hạn của {so.name} không hợp với hồ sơ VIMDA",
				message=f"Hạn đã khai: {han}. Ngày cấp trên VIMDA: {ngay_cap}. Tệp chỉ gắn vào bản ghi số.",
			)
			return
	doc = frappe.new_doc(CHUNG_TU)
	doc.update(
		{
			"document_type": loai,
			# Cổng không ghi số hiệu của từng giấy; văn bản cấp số thì số hiệu là chính số lưu hành.
			"so_hieu": so.so_luu_hanh if moi.nhan == NHAN_KET_QUA else None,
			"ngay_cap": ngay_cap,
			"khong_thoi_han": cint(not han),
			"ngay_het_han": han,
			"file": _tao_file(so, moi.ten, moi.noi_dung).file_url,
			"thay_the_cho": hien_tai and hien_tai.name,
			"tu_vimda": 1,
			"url_nguon": urljoin(CONG, moi.url),
			"sha256": moi.sha256,
		}
	)
	doc.append("pham_vi", {"scope_name": doi_tuong})
	doc.flags.tbyt_tu_vimda = True
	doc.insert(ignore_permissions=True)
	chung_tu.append(doc.name)
	da_vao.append(moi.sha256)


def _chung_tu_da_co(loai: str, scope_doctype: str, scope_name: str) -> list[dict]:
	return frappe.db.sql(
		"""
		select rd.name, rd.is_active, rd.tu_vimda, rd.sha256, rd.url_nguon, rd.ngay_cap,
			(select count(*) from `tabTBYT Document Scope` tat_ca
				where tat_ca.parent = rd.name and tat_ca.parenttype = %(chung_tu)s) as so_pham_vi
		from `tabTBYT Regulatory Document` rd
		inner join `tabTBYT Document Scope` sc on sc.parent = rd.name and sc.parenttype = %(chung_tu)s
		where rd.document_type = %(loai)s
			and sc.scope_doctype = %(scope_doctype)s
			and sc.scope_name = %(scope_name)s
		order by rd.creation desc
		""",
		{
			"chung_tu": CHUNG_TU,
			"loai": loai,
			"scope_doctype": scope_doctype,
			"scope_name": scope_name,
		},
		as_dict=True,
	)


def _luu_rieng(tieu_de_loi: str, ham, so, *args) -> bool:
	"""`lam_rieng`, thêm việc xoá tệp trên đĩa: Frappe chỉ xoá khi rollback cả giao dịch."""
	so.flags.tep_moi = []
	if lam_rieng(tieu_de_loi, ham, so, *args):
		return True
	for tep in so.flags.tep_moi:
		if tep.file_url and not frappe.db.exists("File", {"file_url": tep.file_url}):
			Path(tep.get_full_path()).unlink(missing_ok=True)
	return False


def _gan_vao_so(so, ten: str, noi_dung: bytes) -> str:
	"""Gắn tệp vào bản ghi số, trả URL. Đã có tệp cùng nội dung, còn trên đĩa thì dùng lại."""
	gan = {"attached_to_doctype": SO_LUU_HANH, "attached_to_name": so.name, "is_private": 1}
	for cu in frappe.get_all(
		"File", {**gan, "content_hash": get_content_hash(noi_dung)}, pluck="name", order_by="creation"
	):
		tep = frappe.get_doc("File", cu)
		if tep.exists_on_disk():
			return tep.file_url
	thu_muc = ensure_folder(SCOPE_AUTHORIZATION, so.so_luu_hanh or so.name)
	return _tao_file(so, ten, noi_dung, folder=thu_muc, **gan).file_url


def _tao_file(so, ten: str, noi_dung: bytes, **truong):
	tep = frappe.get_doc(
		{"doctype": "File", "file_name": ten, "is_private": 1, "content": noi_dung, **truong}
	)

	def giu_nguyen() -> int:
		# Giới hạn dung lượng của site là cho tệp người dùng tải lên; tệp của cổng đã có `TOI_DA_TEP`.
		# Frappe v15 không có cờ bỏ qua giới hạn đó. Hàm này chạy ngay sau bước xoá EXIF của ảnh và
		# trước khi tính mã băm: trả lại đúng byte của cổng.
		tep._content = noi_dung
		return len(noi_dung)

	tep.check_max_file_size = giu_nguyen
	so.flags.setdefault("tep_moi", []).append(tep)
	return tep.insert(ignore_permissions=True)


def _ngay(chu: str) -> date | None:
	"""Ngày trên cổng viết dd/mm/yyyy."""
	try:
		return datetime.strptime(chu, "%d/%m/%Y").date()
	except ValueError:
		return None


def _json(gia_tri) -> str:
	return json.dumps(gia_tri, ensure_ascii=False, indent=1)
