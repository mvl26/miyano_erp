"""Location Generator: dòng gợi ý "Sample Generated Codes" (ghi_chu_mau) là giá trị mặc định nên được lưu trong từng
bản ghi. Mặc định đổi sang chuỗi gốc tiếng Anh (form hiện qua __(), bản Việt ở translations/vi.csv nên người dùng Việt
thấy y như cũ). Chỉ đổi bản ghi còn đúng chữ Việt cũ."""

import frappe

CU = "[Kho][Khu][Dãy][Khoang][Tầng][Ô] — ví dụ K11B01040302"
MOI = "[Warehouse][Zone][Aisle][Bay][Level][Bin] — e.g. K11B01040302"


def execute():
	if not frappe.db.has_column("Location Generator", "ghi_chu_mau"):
		return
	frappe.db.set_value("Location Generator", {"ghi_chu_mau": CU}, "ghi_chu_mau", MOI, update_modified=False)
