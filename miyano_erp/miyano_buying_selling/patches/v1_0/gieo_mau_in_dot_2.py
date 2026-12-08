# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bốn mẫu in mua hàng / kho còn thiếu ("Phiếu mua hàng Miyano", "PHIẾU NHẬP KHO", "Biên bản
kiểm kê MVL", "Print barcode") và mẫu in mặc định của Đơn mua hàng, Kiểm kê kho — cho site đã
cài module trước khi có các mẫu này. Chỉ tạo cái còn thiếu: trên site chính các mẫu và mẫu in
mặc định đó đã có sẵn nên không bị đổi; thứ duy nhất được tạo thêm ở đó là "Miyano - Phiếu xuất
kho kiêm BBBG (02-VT)" — bản thứ hai của phiếu xuất kho kiêm BBBG, giữ song song với bản đang dùng.

Site nào vừa được tạo "Phiếu mua hàng Miyano" ở đây tức là mẫu in của nó do module gieo từ đợt đầu,
khi "Phiếu mua hàng MVL" còn được gieo ở trạng thái bật. Trên site chính mẫu cũ đó đã tắt (đã thay
bằng mẫu mới), nên tắt luôn cho giống."""

import frappe

from miyano_erp.miyano_buying_selling import setup

MAU_MOI, MAU_CU = "Phiếu mua hàng Miyano", "Phiếu mua hàng MVL"


def execute():
	da_tao = setup.gieo_mau_in()
	if MAU_MOI in da_tao and frappe.db.exists("Print Format", MAU_CU):
		frappe.db.set_value("Print Format", MAU_CU, "disabled", 1)
	setup._dam_bao_property_setter(setup._form()["property_setters"], mot_lan=True)
