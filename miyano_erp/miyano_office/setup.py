# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Module hành chính văn phòng: nhắc báo cáo định kỳ về lao động, phiếu kiểm tra đồng phục & 5S,
nút xác nhận hoàn thành trên Event. Không có trường tuỳ biến hay dữ liệu gieo."""


def before_install():
	"""`install-app` không chạy patch: làm ngay ở đây việc mà patch làm lúc migrate."""
	from miyano_erp.miyano_office.patches.v1_0 import chuyen_doctype_tuy_bien

	chuyen_doctype_tuy_bien.execute()


def after_install():
	from miyano_erp.miyano_office.patches.v1_0 import tat_script_cu

	tat_script_cu.execute()
