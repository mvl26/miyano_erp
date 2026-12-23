# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mã chứng từ cho tệp tải từ VIMDA, tên tệp, và lưu tệp làm bằng chứng (File riêng tư gắn vào Kết quả tra).

Mã theo BR-18 / YC-06 (tài liệu 01): PL là BẢN PHÂN LOẠI; phụ lục chủng loại/mã sản phẩm dùng mã PHULUC.
Mỗi mã kèm `document_key` của bảng TBYT Document Type sẵn có (nếu có) để phần việc khác dùng; công cụ không tạo
bản ghi TBYT Regulatory Document nào.
"""

import hashlib
import re
import unicodedata

# (mã, document_key, các cụm nhận diện trong nhãn VIMDA, viết thường)
MA_THEO_NHAN = [
	("PL", "ban_ket_qua_phan_loai", ("kết quả phân loại", "bản phân loại")),
	("UQCSH", "giay_uy_quyen_csh", ("ủy quyền", "uỷ quyền")),
	("ISO13485", "iso_13485_nha_san_xuat", ("iso 13485", "iso13485", "quản lý chất lượng")),
	("CFS", "cfs_giay_luu_hanh", ("lưu hành tự do", "cfs")),
	("NHAN", "mau_nhan_hang_hoa", ("mẫu nhãn", "nhãn")),
	("HDSD", "hdsd_tieng_viet", ("hướng dẫn sử dụng",)),
	("BH", "giay_xac_nhan_bao_hanh", ("bảo hành",)),
	("CSDT", "tai_lieu_ky_thuat_csdt", ("mô tả tóm tắt kỹ thuật", "csdt")),
	("KD", "ket_qua_kiem_dinh", ("kiểm định",)),
	("HCHQ", "hop_chuan_hop_quy", ("hợp chuẩn", "hợp quy")),
	("DGCL", "danh_gia_chat_luong_ivd", ("đánh giá chất lượng",)),
	("BDSC", "tai_lieu_ky_thuat_bao_duong", ("sửa chữa", "bảo dưỡng")),
	("VBCB", "", ("văn bản công bố", "văn bản đề nghị", "đơn đề nghị")),
]
MA_KHAC = "KHAC"
MA_PHU_LUC = "PHULUC"
KEY_PHU_LUC = ""
MA_KET_QUA = {
	"A": ("CBTC", "so_cong_bo_tieu_chuan"),
	"B": ("CBTC", "so_cong_bo_tieu_chuan"),
	"C": ("SLH", "gcn_dang_ky_luu_hanh"),
	"D": ("SLH", "gcn_dang_ky_luu_hanh"),
}


def ma_theo_nhan(nhan: str) -> tuple:
	"""(mã, document_key) theo nhãn mục "Hồ sơ kèm theo gồm". Nhãn lạ: KHAC."""
	n = unicodedata.normalize("NFC", nhan or "").lower()
	for ma, key, cum in MA_THEO_NHAN:
		if any(c in n for c in cum):
			return ma, key
	return MA_KHAC, ""


def ma_ket_qua(loai_tbyt: str, loai_so: str = "") -> tuple:
	"""Tệp kết quả: CBTC cho A/B, SLH cho C/D. Chưa biết loại thì đoán theo dạng số."""
	if loai_tbyt in MA_KET_QUA:
		return MA_KET_QUA[loai_tbyt]
	return MA_KET_QUA["C"] if loai_so == "CD" else MA_KET_QUA["A"]


def _ascii(s: str) -> str:
	s = unicodedata.normalize("NFD", (s or "").replace("Đ", "D").replace("đ", "d"))
	s = "".join(c for c in s if unicodedata.category(c) != "Mn")
	return re.sub(r"[^A-Za-z0-9.]+", "-", s).strip("-")


def ten_tep(so_chuan: str, ma: str, lan: str, stt: int, ten_goc: str) -> str:
	"""<số>_<mã>_<lần>[_<stt>].<đuôi>, chỉ ký tự ASCII. Ví dụ 2402699DKLH-BYT-HTTB_SLH_lan2.pdf."""
	duoi = (ten_goc.rsplit(".", 1)[-1] if "." in (ten_goc or "") else "pdf").lower()
	duoi = re.sub(r"[^a-z0-9]", "", duoi)[:6] or "pdf"
	lan_txt = "lan0" if (lan or "").lower().startswith("cấp mới") or not lan else f"lan{_ascii(lan)}"
	phan = [_ascii(so_chuan) or "khong-so", ma, lan_txt]
	if stt > 1:
		phan.append(str(stt))
	return "_".join(phan) + "." + duoi


def sha256(noi_dung: bytes) -> str:
	return hashlib.sha256(noi_dung).hexdigest()


def luu_tep(ten: str, noi_dung: bytes, ten_check: str) -> str:
	"""Lưu File riêng tư gắn vào Kết quả tra `ten_check`. Trả file_url."""
	import frappe

	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": ten,
			"content": noi_dung,
			"is_private": 1,
			"attached_to_doctype": "TBYT VIMDA Check",
			"attached_to_name": ten_check,
		}
	)
	f.flags.ignore_permissions = True
	f.insert(ignore_permissions=True)
	return f.file_url


def gan_lai_tep(file_url: str, ten: str, ten_check: str) -> str:
	"""Tệp đã tải ở lần tra trước (cùng fileId, cùng SHA-256): tạo bản ghi File mới trỏ cùng nội dung, không tải lại."""
	import frappe

	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": ten,
			"file_url": file_url,
			"is_private": 1,
			"attached_to_doctype": "TBYT VIMDA Check",
			"attached_to_name": ten_check,
		}
	)
	f.insert(ignore_permissions=True)
	return f.file_url
