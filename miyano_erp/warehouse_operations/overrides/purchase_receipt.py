"""Cho phép huỷ phiếu nhập khi còn `Batch Entry` đã duyệt trỏ tới nó.

`Batch Entry` là chứng từ khai lô — nó TRỎ TỚI phiếu nhập qua Link
`phieu_nhap`, nên không được phép khoá việc huỷ phiếu nhập. Thiếu điều này thì
`check_no_back_links_exist` ném `LinkExistsError` và NCC giao sai không huỷ nổi
cả hai chứng từ (spec khối C, vòng sửa 1).

Thứ tự trong frappe `Document.run_post_save_methods` khi huỷ:
`run_method("on_cancel")` (controller → rồi tới hook này) → `check_no_back_links_exist()`.
Controller `PurchaseReceipt.on_cancel` GÁN LẠI `ignore_linked_doctypes`, nên phải
cộng thêm ở hook (chạy sau), không đặt ở before_cancel.
"""


def bo_qua_batch_entry_khi_huy(doc, method=None):
	hien_co = tuple(getattr(doc, "ignore_linked_doctypes", None) or ())
	if "Batch Entry" not in hien_co:
		doc.ignore_linked_doctypes = (*hien_co, "Batch Entry")
