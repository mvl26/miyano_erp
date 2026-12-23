# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuẩn hóa số lưu hành và nhận loại theo hậu tố (SRS FR-04 điểm 4, tài liệu 04 bước 1).

- …/PCBA-[tỉnh]: loại A (tìm theo 9 chữ số đầu).
- …/PCBB-[tỉnh] hoặc /PCBB-BYT: loại B (9 chữ số).
- …ĐKLH/…: loại C hoặc D (7 chữ số); C hay D chỉ biết ở trang chi tiết.
- …/PCBMB-[tỉnh]: số công bố đủ điều kiện mua bán (không phải số lưu hành).
- …GPNK/…: giấy phép nhập khẩu, không phải số lưu hành.
- …NK/BYT-TB-CT: số dạng cũ trước 2022 (vẫn tra để ra "Không tìm thấy", TC-15).

Khớp với dòng VIMDA phải đúng NGUYÊN số sau chuẩn hóa: cùng phần chữ số 260002566 có 4 hồ sơ khác nhau
(/PCBA-HCM, /PCBA-HN, /PCBB-HCM, /PCBB-HN; khảo sát 22/12/2026).
"""

import re
import unicodedata
from dataclasses import dataclass

LOAI_A = "A"
LOAI_B = "B"
LOAI_CD = "CD"
LOAI_CBMB = "CBMB"
LOAI_GPNK = "GPNK"
LOAI_CU = "CU"
LOAI_KHAC = "KHAC"

# Ký tự trông giống Đ nhưng khác mã: Ð (U+00D0, Eth), Ɖ (U+0189).
_GIONG_D = str.maketrans({"\u00d0": "Đ", "\u0189": "Đ", "\u00f0": "đ", "\u0256": "đ"})
_KHOANG_TRANG = re.compile(r"\s+")

_RE_AB = re.compile(r"^(\d{9})/PCB([AB])-([A-ZĐ]+)$")
_RE_CBMB = re.compile(r"^(\d{9})/PCBMB-([A-ZĐ]+)$")
_RE_CD = re.compile(r"^(\d{7})[ĐD]KLH/[A-ZĐ0-9\-]+$")
_RE_CU_NK = re.compile(r"NK/BYT-TB-CT$")
_RE_SO_DAU = re.compile(r"^(\d+)")


@dataclass(frozen=True)
class SoLuuHanh:
	goc: str
	chuan: str
	loai: str
	phan_so: str
	canh_bao: tuple = ()

	@property
	def tra_duoc(self) -> bool:
		"""Có phần chữ số để gõ vào ô keyword hay không."""
		return bool(self.phan_so)


def _don(so: str) -> str:
	so = unicodedata.normalize("NFC", so or "").translate(_GIONG_D)
	so = _KHOANG_TRANG.sub("", so)
	return so.upper()


def phan_tich(so: str, sua_loi_go: bool = False) -> SoLuuHanh:
	"""Chuẩn hóa `so` và nhận loại. `sua_loi_go=True`: sửa "DKLH" không dấu thành "ĐKLH" (lần tra lại, FR-05 điểm 2)."""
	goc = (so or "").strip()
	chuan = _don(goc)
	canh_bao = []
	if goc != chuan and _KHOANG_TRANG.sub("", goc).upper() != chuan:
		canh_bao.append("đã chuẩn hóa ký tự")
	if "DKLH" in chuan and "ĐKLH" not in chuan:
		if sua_loi_go:
			chuan = chuan.replace("DKLH", "ĐKLH")
			canh_bao.append("sửa DKLH không dấu thành ĐKLH")
		else:
			canh_bao.append("DKLH không dấu")
	if m := _RE_AB.match(chuan):
		return SoLuuHanh(goc, chuan, LOAI_A if m.group(2) == "A" else LOAI_B, m.group(1), tuple(canh_bao))
	if m := _RE_CBMB.match(chuan):
		return SoLuuHanh(goc, chuan, LOAI_CBMB, m.group(1), tuple(canh_bao))
	if m := _RE_CD.match(chuan):
		return SoLuuHanh(goc, chuan, LOAI_CD, m.group(1), tuple(canh_bao))
	if "GPNK" in chuan:
		return SoLuuHanh(
			goc, chuan, LOAI_GPNK, "", (*canh_bao, "giấy phép nhập khẩu, không phải số lưu hành")
		)
	m = _RE_SO_DAU.match(chuan)
	if _RE_CU_NK.search(chuan):
		return SoLuuHanh(goc, chuan, LOAI_CU, m.group(1) if m else "", (*canh_bao, "số dạng cũ trước 2022"))
	return SoLuuHanh(goc, chuan, LOAI_KHAC, m.group(1) if m else "", (*canh_bao, "không nhận ra dạng số"))


def cung_so(a: str, b: str) -> bool:
	"""Hai số là MỘT số: giống hệt nhau sau chuẩn hóa (giữ nguyên hậu tố tỉnh, PCBA/PCBB)."""
	return bool(a) and bool(b) and _don(a) == _don(b)
