"""Đọc các trang của cổng VIMDA đã tải về thành dữ liệu."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DongHoSo:
	so: str
	ma_ho_so: str
	ten: str
	doanh_nghiep: str
	trang_thai: str
	lan_cap_nhat: int
	url_chi_tiet: str


@dataclass
class TepVimda:
	nhan: str
	url: str


@dataclass
class ChiTiet:
	ten: str
	chung_loai: list[str]
	ma: list[str]
	quy_cach: str
	co_so_san_xuat: str
	chu_so_huu: str
	chu_so_huu_so: str
	loai: str
	ngay_cap: str
	tep: list[TepVimda] = field(default_factory=list)


@dataclass
class HoSo:
	so: str
	tim_thay: bool
	trang_thai: str = ""
	bi_thu_hoi: bool = False
	ma_ho_so: str = ""
	url: str = ""
	chi_tiet: ChiTiet | None = None
	ban_truoc: list[DongHoSo] = field(default_factory=list)
	goi_y: list[DongHoSo] = field(default_factory=list)
	html_chi_tiet: str = ""
