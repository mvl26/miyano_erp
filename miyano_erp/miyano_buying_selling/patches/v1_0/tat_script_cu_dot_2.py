# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đợt 2: tắt (không xoá) các Server Script / Client Script mua-bán của site chính mà module đã
thay bằng code — để cùng chạy thì đơn mua bị tính, chặn và nhắc hai lần, script form chạy đôi.

Danh sách lấy từ bản xuất site chính ngày 04/12/2026. Script sửa trên site chính sau ngày đó
phải được chuyển vào code trước khi chạy patch này."""

from miyano_erp.miyano_buying_selling.patches.v1_0.tat_script_cu import tat

SERVER_SCRIPTS = (
	"Giá mua - MR bỏ giá bán từ đơn bán",
	"Giá mua - PO tra giá theo bảng giá mua",
	"Giá mua - API tra giá theo price list",
	"PO - Tính giá gồm VAT dòng hàng (lưu)",
	"PO - Tính giá gồm VAT dòng hàng (ghi sổ)",
	"PO - Tính giá gồm VAT dòng hàng (cập nhật sau ghi sổ)",
	"Mua hàng - PO chặn trùng từ Yêu cầu vật tư",
	"Mua hàng - API trạng thái PO theo NCC của MR",
	"Mua hàng - Nhắc NCC chưa phản hồi PO sau 2 giờ",
	"Mua hàng - Ghi nhận NCC phản hồi PO",
	"Kế toán - Chặn Submit PI thiếu chứng từ",
	"Sales Order - Dong bo workflow khi Huy",
)

CLIENT_SCRIPTS = (
	"Blanket Order List - Hien thi day du ten",
	"Blanket Order List - To mau theo trang thai",
	"Delivery Note List - Hien thi day du ten",
	"Delivery Note List - Cot gon va % giao SO",
	"Delivery Note List - To mau theo trang thai",
	"Journal Entry List - To mau theo trang thai",
	"Landed Cost Voucher List - Hien thi day du ten",
	"Material Request - Trạng thái PO theo NCC",
	"Material Request List - Hien thi day du ten",
	"Material Request List - To mau theo trang thai",
	"Payment Entry List - Tong gia tri",
	"Payment Entry List - Hien thi day du ten",
	"Payment Entry List - To mau theo trang thai",
	"Payment Request List - Do rong cot",
	"Payment Request List - Hien thi day du ten",
	"Payment Request List - Loc chua thanh toan",
	"Payment Request List - To mau theo trang thai",
	"Pick List List - Hien thi day du ten",
	"Pick List List - To mau theo trang thai",
	"PI List - Hien thi day du ten NCC",
	"Purchase Invoice List - To mau theo trang thai",
	"Giá mua - PO điền rate theo price list",
	"Purchase Order - Auto Shipping Address for Kho Long Bien",
	"Purchase Order - Tinh trang nhan hang",
	"PO List - Rut gon ma so",
	"PO List - Ten nha cung cap",
	"Purchase Order List - To mau theo trang thai",
	"Purchase Receipt List - To mau theo trang thai",
	"PR List - Hien thi day du ten NCC",
	"Quotation List - Hien thi day du ten",
	"Quotation List - To mau theo trang thai",
	"Request for Quotation List - Hien thi day du ten",
	"Request for Quotation List - To mau theo trang thai",
	"Sales Invoice List - Hien thi day du ten",
	"Sales Invoice List - To mau theo trang thai",
	"Sales Order - Thue suat trong Items",
	"Sales Order List - Hien thi day du ten",
	"Sales Order List - Ten viet tat KH",
	"Sales Order List - To mau theo trang thai",
	"Sales Order List - Cot hien thi",
	"Stock Entry List - Hien thi day du ten",
	"Stock Entry List - To mau theo trang thai",
	"Stock Reconciliation List - Hien thi day du ten",
	"Supplier Quotation List - Hien thi day du ten",
	"Supplier Quotation List - To mau theo trang thai",
)


def execute():
	tat(SERVER_SCRIPTS, CLIENT_SCRIPTS)
