# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

from miyano_erp.tbyt.chi_them import ChiThem


class TBYTVIMDACheck(ChiThem):
	"""Một lần tra và đối chiếu số lưu hành trên VIMDA cho một mặt hàng."""

	TRUONG_DUYET = ("quyet_dinh", "nguoi_duyet", "thoi_diem_duyet", "ly_do_duyet")
