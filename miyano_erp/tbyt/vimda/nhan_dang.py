# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đoán một tệp trên VIMDA là giấy gì, hạn tới ngày nào. Hàm thuần, chỉ để gợi ý.

Ba dấu hiệu: nhóm giấy tờ trên cổng (`luu_ho_so.ma_chung_tu`, do người nộp chọn), tên tệp, chữ trong tệp.
Nhóm trên cổng có khi là nhóm chung ("Giấy tờ chứng minh sự thay đổi thông tin…") hoặc bị nộp nhầm chỗ,
nên phải xem tên và nội dung. Hai dấu hiệu sau là máy đoán: người dùng xác nhận rồi mới thành chứng từ.
"""

import re
import unicodedata
from datetime import date

CFS, UY_QUYEN, BAO_HANH = "cfs_giay_luu_hanh", "giay_uy_quyen_csh", "giay_xac_nhan_bao_hanh"
ISO, PHAN_LOAI, HDSD = "iso_13485_nha_san_xuat", "ban_ket_qua_phan_loai", "hdsd_tieng_viet"
NHAN, KY_THUAT, HOP_CHUAN = "mau_nhan_hang_hoa", "tai_lieu_ky_thuat_csdt", "hop_chuan_hop_quy"
UY_QUYEN_NHAP = "uy_quyen_nhap_khau"

# Mẫu so với chữ đã bỏ dấu, viết thường, mọi dấu câu thành khoảng trắng. Mẫu đứng trước thắng.
THEO_TEN = (
	(r"\b(cfs|fsc|free sales?|luu hanh tu do|certificate for exportation)\b", CFS),
	(r"\b(uy quyen nhap khau|import authori[sz]ation)\b", UY_QUYEN_NHAP),
	(r"\b(loa|poa|authori[sz]ation|uy quyen|guq)\b", UY_QUYEN),
	(r"\b(bao hanh|warranty)\b", BAO_HANH),
	(r"\b(phan loai|classification)\b", PHAN_LOAI),
	(r"\biso ?13485|\biso\b(?! ?\d)|\bqms\b", ISO),
	(
		r"\b(ifu|hdsd|huong dan su dung|instructions? for use|user manual|operat\w+ manual|package insert)\b",
		HDSD,
	),
	(r"\b(nhan|labels?|labell?ing)\b", NHAN),
	(r"\b(hop quy|hop chuan)\b", HOP_CHUAN),
	(
		r"\b(csdt|tai lieu ky thuat|mo ta tom tat|tom tat ky thuat|technical (file|summary|document\w*))\b",
		KY_THUAT,
	),
)

# Tiêu đề hoặc câu chỉ có ở đúng loại giấy đó, tìm trong phần đầu của tệp.
THEO_CHU = (
	(
		r"certificate for exportation|(certificate|certification) of free ?sales?|free sales? certificate"
		r"|giay chung nhan luu hanh tu do|certificate to foreign government",
		CFS,
	),
	(r"giay uy quyen nhap khau|letter of import authori[sz]ation", UY_QUYEN_NHAP),
	(r"letter of authori[sz]ation|authori[sz]ation letter|power of attorney|(giay|thu) uy quyen", UY_QUYEN),
	(
		r"giay xac nhan du dieu kien bao hanh|(xac nhan|giay) \w* ?\w* ?bao hanh|warranty (letter|certificate)"
		r"|letter of warranty",
		BAO_HANH,
	),
	(r"(ban )?ket qua phan loai|phan loai (trang )?thiet bi y te", PHAN_LOAI),
	(
		r"(certificate|certificat|certify|giay chung nhan|chung nhan)\b.{0,900}\biso ?13485"
		r"|\biso ?13485\b.{0,300}\b(certificate|certificat|certified|chung nhan)\b",
		ISO,
	),
	(r"huong dan su dung|instructions? for use|user( s)? manual|operat\w+ manual|package insert", HDSD),
	(r"mau nhan|nhan phu|noi dung nhan", NHAN),
	(r"giay chung nhan (hop quy|hop chuan)", HOP_CHUAN),
	(r"tai lieu mo ta tom tat ky thuat|tai lieu ky thuat|common submission dossier", KY_THUAT),
)
DAU_TRANG = 1500  # ký tự: tiêu đề nằm ở đầu trang
SO_TRANG_XEM = 10  # giấy nước ngoài có vài trang công chứng, hợp pháp hoá lãnh sự đứng trước

_THANG = {ten: i for i, ten in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_CHU_THANG = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_NGAY = (
	r"\d{4} ?[-/.年] ?\d{1,2} ?[-/.月] ?\d{1,2}|\d{1,2} ?[-/.] ?\d{1,2} ?[-/.] ?\d{4}"
	rf"|\d{{1,2}}(?:st|nd|rd|th)?[ -]*{_CHU_THANG}[ .,-]*\d{{4}}|{_CHU_THANG}[ .]*\d{{1,2}}(?:st|nd|rd|th)?[ .,]*\d{{4}}"
	r"|\d{1,2} thang \d{1,2} nam \d{4}"
)
_HAN = re.compile(
	r"(?:valid (?:until|till|to|through|thru)|valid up to|expir(?:y|ation) date|date of expir(?:y|ation)|(?<!commission )expires?(?: on)?"
	r"|(?:co )?(?:hieu luc|gia tri) (?:den|toi)(?: het)?(?: ngay)?|ngay het han|ngay het hieu luc|有效期至)"
	rf"[^0-9a-z]{{0,12}}(?:the )?({_NGAY})"
)
_CAP = re.compile(
	r"(?:date of issue|issue date|issued? on|issuing date|date issued|date of issuance|ngay cap|cap ngay)"
	rf"[^0-9a-z]{{0,12}}({_NGAY})"
)


def bo_dau(chu: str) -> str:
	tach = unicodedata.normalize("NFKD", (chu or "").casefold())
	return "".join(c for c in tach if not unicodedata.combining(c)).replace("đ", "d")


def _tron(chu: str) -> str:
	return re.sub(r"[\W_]+", " ", bo_dau(chu)).strip()


def theo_ten(ten: str) -> str | None:
	"""Loại chứng từ đoán theo tên tệp, bỏ đuôi."""
	tron = _tron(re.sub(r"\.\w{2,4}$", "", ten or ""))
	return next((ma for mau, ma in THEO_TEN if re.search(mau, tron)), None)


def theo_chu(chu: str) -> str | None:
	"""Loại chứng từ đoán theo chữ trong tệp (các trang cách nhau bằng "\\f"): tiêu đề nào đứng sớm nhất
	thì lấy, ở trang đầu tiên có tiêu đề nhận ra được.

	Giấy tờ hay nhắc tên nhau (giấy uỷ quyền nhắc ISO 13485, CFS nhắc giấy phép), nên không đếm số lần.
	"""
	for trang in (chu or "").split("\f")[:SO_TRANG_XEM]:
		dau = _tron(trang)[:DAU_TRANG]
		thay = [
			(khop.start(), i, ma) for i, (mau, ma) in enumerate(THEO_CHU) if (khop := re.search(mau, dau))
		]
		if thay:
			return min(thay)[2]
	return None


def ngay_het_han(chu: str) -> date | None:
	"""Ngày hết hạn in trên giấy. Đọc ra nhiều ngày khác nhau thì coi như không biết."""
	return _mot_ngay(_HAN, chu)


def ngay_cap(chu: str) -> date | None:
	return _mot_ngay(_CAP, chu)


def _mot_ngay(mau: re.Pattern, chu: str) -> date | None:
	gon = " ".join(bo_dau(chu).split())
	cac_ngay = {_ngay(khop[1]) for khop in mau.finditer(gon)}
	return cac_ngay.pop() if len(cac_ngay) == 1 else None


def _ngay(chu: str) -> date | None:
	so = [int(n) for n in re.findall(r"\d+", chu)]
	thang = re.search(_CHU_THANG, chu)
	try:
		if thang:
			return date(so[1], _THANG[thang[0][:3]], so[0])
		if so[0] > 31:
			return date(*so)
		ngay, thu_hai, nam = so
		if "thang" not in chu and "/" in chu and ngay <= 12 and thu_hai <= 12 and ngay != thu_hai:
			return None  # 03/04/2026: không biết tháng 3 hay tháng 4
		return date(nam, ngay, thu_hai) if thu_hai > 12 else date(nam, thu_hai, ngay)
	except ValueError:
		return None
