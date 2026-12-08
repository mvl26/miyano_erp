# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài module Bếp ăn.

Site gốc nhận module theo một trong hai đường:
- `install-app miyano_erp` (miyano_erp chưa cài): hook dưới đây làm việc của hai patch, vì
  install-app đánh dấu mọi patch là đã chạy mà không chạy;
- `migrate` (miyano_erp đã cài từ trước): hai patch trong patches.txt.

Site chưa từng có Bếp ăn: bước đồng bộ tạo đủ DocType, báo cáo, thẻ số, biểu đồ, web form, web
page, workspace từ file của module; không có script cũ để tắt. Không gieo dữ liệu: Lunch Settings
để trống như một DocType Single mới (giá trị mặc định của trường).
"""

from miyano_erp.bep_an.patches.v1_0 import chuyen_sang_app, tat_script_cu


def before_install():
	# Không tạo Module Def ở đây: install-app tạo ngay sau bước này (`add_module_defs`).
	chuyen_sang_app.chuyen()


def after_install():
	chuyen_sang_app.chep_chan_module()
	tat_script_cu.execute()
