# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuỗi địa chỉ hiển thị trên chứng từ bán — dùng bởi bản vá lõi `core_patches.py`.

Lỗi thật (Miyano 24/09/2026 — thủ kho không ghi được lượt lấy nào trên trang Lấy hàng PDA):
`SellingController.set_missing_lead_customer_details` nạp lại thông tin khách ở MỌI lần lưu,
kể cả trên một phiếu giao ĐÃ TỒN TẠI và đã đủ dữ liệu, rồi đưa kết quả qua
`Document.update_if_missing` — hàm này BỎ QUA mọi khoá mà chứng từ đã có giá trị
(`self.get(key) is not None`). Nghĩa là chuỗi địa chỉ vừa dựng bị VỨT ĐI. Nhưng để dựng nó,
`render_address` phải đọc tài liệu `Address` kèm `check_permission()` — mà `Address` chỉ cho
vai trò `All` đọc kèm `if_owner = 1`. Đường đi đầy đủ:

	warehouse_operations/vitri/lay_hang.py  doc.save()
	→ controllers/accounts_controller.py  set_missing_values(for_validate=True)
	→ controllers/selling_controller.py   _get_party_details(...)
	→ accounts/party.py  set_address_details → render_address
	→ frappe/contacts/doctype/address/address.py  address.check_permission()
	→ PermissionError (tiếng Anh, giữa kho)

Thủ kho có `Stock User` + `Stock Manager` không đọc được `Address` của khách (người tạo là
nhân viên bán hàng), nên MỌI hàm ghi của trang Lấy hàng PDA (`ghi_da_lay`, `doi_lo`,
`tach_dong_theo_lo`, `hoan_tat`…) đều chết — vì một chuỗi mà khung sẽ vứt đi ngay sau đó.

Trên bản erpnext đã sửa, hàm này là `erpnext.accounts.party._chuoi_dia_chi` (commit 573a16a).
"""


def chuoi_dia_chi(chuoi_co_san, ten_truong, dia_chi, *, ignore_permissions):
	"""Chuỗi địa chỉ để HIỂN THỊ: dùng lại chuỗi chứng từ ĐANG GIỮ nếu có, chỉ dựng lại khi
	chứng từ chưa có gì.

	VÌ SAO DÙNG "CÓ MẶT KHOÁ" CHỨ KHÔNG PHẢI "CHUỖI KHÁC RỖNG": điều kiện của
	`update_if_missing` là `is not None`, không phải tính đúng/sai. Một phiếu có
	`address_display = ""` vẫn bị bỏ qua khi cập nhật, nên vẫn phải dùng lại — nếu xét theo
	chuỗi khác rỗng thì ca đó lại rơi vào `render_address` và lỗi quyền quay lại nguyên vẹn.
	Bên gọi chỉ đưa vào `chuoi_co_san` những khoá mà chứng từ giữ giá trị `is not None`, nên
	"khoá có mặt" ⇔ "kết quả sẽ bị vứt đi" ⇔ dùng lại là KHÔNG đổi hành vi, chỉ bỏ một lần
	đọc thừa.

	Bên gọi không truyền gì (`None`) thì hàm chạy y như ERPNext gốc.
	"""
	if chuoi_co_san and ten_truong in chuoi_co_san:
		return chuoi_co_san[ten_truong]

	from erpnext.accounts.party import render_address

	return render_address(dia_chi, check_permissions=not ignore_permissions)
