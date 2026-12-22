"""Phiếu xếp / chuyển vị trí — spec 2026-09-14.

Phiếu KHÔNG sinh Stock Ledger Entry và không gọi bất cứ hàm nào của
`erpnext/stock/`. Chuyển giữa hai ô trong cùng kho không làm đổi
`Bin.actual_qty` (Bin theo KHO, không theo ô), nên sinh SLE sẽ vừa đẻ hai
dòng sổ kho triệt tiêu nhau, vừa KÍCH LẠI hook `Stock Ledger Entry.on_submit`
→ `ghi_so_vi_tri` dồn hàng vào `ZZZ-CHUA-XEP` một lần nữa, đúng thứ phiếu
này vừa gỡ ra. Xem spec §4.

Ràng buộc "cùng kho" (K2) không phải quy tắc nghiệp vụ tuỳ chọn: nó là
ĐIỀU KIỆN để bất biến §3 ("tổng tồn các ô = Bin.actual_qty") tự giữ. Mỗi
dòng ghi -n ở ô nguồn và +n ở ô đích trong cùng một kho nên tổng của kho
không đổi, kể cả khi mọi logic khác ở đây sai. Bỏ ràng buộc đó ra là phải
tự giữ bất biến bằng tay — và loại lệch ấy thì đối soát theo tổng không
bắt được.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now, nowdate

from miyano_erp.warehouse_operations.vitri.cay import nhanh_bi_tat
from miyano_erp.warehouse_operations.vitri.kho import kho_co_quan_ly_vi_tri
from miyano_erp.warehouse_operations.vitri.o_tem import chan_neu_sai_o
from miyano_erp.warehouse_operations.vitri.so import ghi_dong_so, ton_o


class LocationTransfer(Document):
	def validate(self):
		self.kiem_tra_kho()
		self.kiem_tra_cac_dong()

	def on_submit(self):
		self._ghi(dao=False)

	def on_cancel(self):
		"""Ghi bút toán ĐẢO — không sửa, không xoá dòng cũ.

		Sổ vị trí là append-only và `so.dung_lai_ton_vi_tri()` dựng lại bộ đệm
		bằng cách cộng TOÀN BỘ sổ. Nên xoá hai dòng gốc đi vẫn cho ra đúng số,
		nhưng mất sạch dấu vết là phiếu này từng tồn tại và từng chuyển hàng
		đi đâu. Giữ cả hai chiều, phân biệt bằng cờ `da_huy`.

		`_ghi` chạy luôn phép chặn tồn âm, và ở đây ô bị GIẢM là ô ĐÍCH: hàng
		đã xếp vào đó có thể đã bị xuất đi mất, lúc ấy huỷ sẽ đẩy ô đích xuống
		âm. Đó là lý do `_ghi` gom cả hai ô vào `cham` chứ không riêng ô nguồn
		— ở đường duyệt vế đó không bao giờ chịu lực, chỉ ở đây.
		"""
		self._ghi(dao=True)

	def _ghi(self, dao: bool):
		"""Ghi hai bút toán mỗi dòng, rồi CHẶN TỒN ÂM sau khi ghi xong cả phiếu.

		`dao = True` là đường huỷ: đảo dấu và cờ `da_huy = 1`.

		VÌ SAO GHI TRƯỚC RỒI MỚI KIỂM (spec §7.2): kiểm trước rồi ghi không
		chặn được hai thủ kho cùng rút một lô — cả hai cùng đọc thấy "còn 60"
		rồi cùng ghi -40, ra -20. Đúng ngữ nghĩa transaction: mỗi bên chỉ thấy
		dữ liệu đã commit của bên kia.

		`so._cong_don_ton` dùng `INSERT ... ON DUPLICATE KEY UPDATE`, MariaDB
		khoá đúng dòng chỉ mục ở tầng InnoDB cho statement đó, nên người ghi
		SAU phải chờ và đọc được kết quả của người ghi TRƯỚC. Đặt phép kiểm
		trước khi ghi thì không có khoá nào để dựa vào.
		"""
		company = frappe.db.get_value("Warehouse", self.kho, "company")
		luc = now()
		dau = -1 if dao else 1
		cham = set()

		# SAVEPOINT, không dựa vào `frappe.throw` để dọn hộ. `throw` chỉ ném
		# ngoại lệ; thứ rollback giao dịch là BỘ XỬ LÝ REQUEST của Frappe. Gọi
		# từ script, từ API, hay từ một bài test thì không có ai dọn, và các
		# dòng sổ đã ghi vẫn nằm nguyên trong giao dịch — đúng ngược với lời
		# hứa "phiếu bị từ chối thì không dòng sổ nào sống sót". Đo được bằng
		# bài `test_rut_qua_ton_bi_tu_choi_va_khong_ghi_gi` (14/09/2026).
		diem = "vi_tri_kho_xep_vi_tri"
		frappe.db.savepoint(diem)
		try:
			for d in self.items:
				sl = flt(d.so_luong) * dau
				for o, luong in ((d.tu_o, -sl), (d.den_o, sl)):
					ghi_dong_so(
						o=o,
						kho=self.kho,
						vat_tu=d.vat_tu,
						so_lo=d.so_lo,
						so_luong=luong,
						chung_tu_type=self.doctype,
						chung_tu=self.name,
						chung_tu_row=d.name,
						sle=None,
						ngay=self.ngay or nowdate(),
						thoi_diem=luc,
						company=company,
						da_huy=1 if dao else 0,
					)
					# Gom CẢ HAI ô, không riêng ô nguồn: ở đường huỷ (Task 3)
					# ô bị GIẢM là ô ĐÍCH, vì hàng đã xếp vào đó có thể đã bị
					# xuất đi mất.
					cham.add((o, d.vat_tu, d.so_lo or ""))

			self._chan_ton_am(cham)
		except Exception:
			frappe.db.rollback(save_point=diem)
			raise

	def _chan_ton_am(self, cham):
		"""Đọc lại KẾT QUẢ RÒNG của mọi (ô, mặt hàng, lô) mà phiếu chạm tới.

		Đọc sau khi ghi xong TOÀN BỘ phiếu, không sau từng dòng: một phiếu hợp
		lệ có thể lấy 10 khỏi ô A ở dòng 1 rồi trả 10 về ô A ở dòng 2. Chỉ kết
		quả ròng mới có ý nghĩa.

		Ô âm là hỏng nặng, không phải lệch thường: `doi_soat` báo `o_am`, và
		"Đồng bộ lại" CỐ Ý ném lỗi thay vì chữa. Nên chặn ngay ở đây — `throw`
		làm cả phiếu rollback, không dòng sổ nào sống sót.
		"""
		for o, vat_tu, so_lo in sorted(cham):
			con = flt(ton_o(o, vat_tu, so_lo or None))
			if con < 0:
				frappe.throw(
					_(
						"Bin {0} does not have enough stock: item {1}{2} would be left at {3} after this document. Recheck the quantities on the rows that take stock from that bin."
					).format(o, vat_tu, _(", batch {0}").format(so_lo) if so_lo else "", con)
				)

	def kiem_tra_kho(self):
		"""K1 — không bật quản lý vị trí thì không có sổ vị trí để ghi."""
		if not kho_co_quan_ly_vi_tri(self.kho):
			frappe.throw(
				_(
					"Location management is not enabled for warehouse {0}, so there is no location ledger to post to. Enable it in Warehouse Location Setup first."
				).format(self.kho)
			)

	def kiem_tra_cac_dong(self):
		if not self.items:
			frappe.throw(_("The document must have at least one row."))
		for d in self.items:
			self._kiem_mot_dong(d)

	def _kiem_mot_dong(self, d):
		vi_tri = _("Row {0}", context="miyano_erp").format(d.idx)

		# K7. `so_luong` cố ý KHÔNG đặt `reqd = 1` trong JSON: để `reqd` thì
		# Frappe ném MandatoryError cho giá trị 0 TRƯỚC khi tới đây, và phép
		# kiểm này không còn sở hữu ca đó — một đột biến đổi `<= 0` thành
		# `< 0` sẽ lọt mà bài test vẫn xanh.
		if flt(d.so_luong) <= 0:
			frappe.throw(_("{0}: Qty must be greater than 0.").format(vi_tri))

		if d.tu_o == d.den_o:
			frappe.throw(_("{0}: From Bin and To Bin are the same.").format(vi_tri))

		for truong, o in ((_("From Bin"), d.tu_o), (_("To Bin"), d.den_o)):
			thong_tin = frappe.db.get_value("Storage Location", o, ["kho", "is_group"], as_dict=True)
			if not thong_tin:
				frappe.throw(_("{0}: Location {1} does not exist.").format(vi_tri, o))
			# K2 — xem docstring đầu file: đây là điều kiện giữ bất biến §3.
			if thong_tin.kho != self.kho:
				frappe.throw(
					_(
						"{0}: {1} {2} belongs to warehouse {3}, not {4}. This document only moves stock between bins WITHIN one warehouse — moving stock to another warehouse is done with an ERPNext Stock Entry."
					).format(vi_tri, truong, o, thong_tin.kho, self.kho)
				)

		# K3 — nút nhóm không chứa hàng. `ghi_dong_so` cũng chặn, nhưng báo ở
		# đây thì người dùng sửa được lúc phiếu còn là nháp.
		if frappe.db.get_value("Storage Location", d.den_o, "is_group"):
			frappe.throw(
				_("{0}: {1} is a group node (Zone/Aisle/Bay/Level) and cannot hold stock.").format(
					vi_tri, d.den_o
				)
			)

		# K4 — chỉ chặn chiều VÀO. Vá đúng bất đối xứng ghi trong
		# QUYET-DINH-thi-cong-cay-vi-tri.md: `fefo.py` là nơi DUY NHẤT lọc
		# `disabled`, đường nhập không lọc gì, nên hàng vẫn chảy VÀO một dãy đã
		# tắt trong khi không ô nào trong dãy đó xuất RA được — mà đối soát vẫn
		# xanh vì nó chỉ so tổng.
		#
		# K5 — KHÔNG kiểm `d.tu_o`, và đó là CHỦ Ý chứ không phải bỏ sót. Lấy
		# hàng RA khỏi ô đang tắt là đường duy nhất gỡ hàng khỏi một dãy đang
		# tháo kệ; `fefo.py` đã chặn đường xuất rồi, cấm nốt chiều này thì hàng
		# kẹt vĩnh viễn. Có bài đối chứng khoá lại: nếu ai thêm phép kiểm cho
		# `tu_o` thì `test_lay_RA_khoi_o_dang_tat_van_duoc` sẽ đỏ.
		nut_tat = nhanh_bi_tat(d.den_o)
		if nut_tat:
			frappe.throw(
				_(
					"{0}: cannot put stock into {1} because {2} is Disabled. Enable {2} again, or choose another bin. (Taking stock OUT of a Disabled bin is still allowed.)"
				).format(vi_tri, d.den_o, nut_tat)
			)

		self._kiem_lo(d, vi_tri)

		# K11 (19/09/2026) — ô đích phải là ô in trên tem lô, sai là chặn, không
		# ai được vượt. Luật nằm ở `vitri/o_tem.py`, dùng chung với trang PDA
		# và ô quét trên form. Đặt SAU `_kiem_lo`: lô phải khớp mặt hàng trước
		# thì mới nói chuyện tem của lô đó.
		chan_neu_sai_o(d.vat_tu, d.so_lo, self.kho, d.den_o, tien_to=f"{vi_tri}: ")

	def _kiem_lo(self, d, vi_tri):
		"""K9 + K10 — sai CẢ HAI chiều đều làm lệch tồn theo ô mà tổng vẫn
		đúng, nên đối soát không bắt được. Xem spec §6.2."""
		co_lo = frappe.db.get_value("Item", d.vat_tu, "has_batch_no")
		if co_lo and not d.so_lo:
			frappe.throw(
				_(
					"{0}: Item {1} is batch-tracked, so a batch number is required. Leaving it blank would post a ledger row that matches no batch — the source batch would not decrease, and the destination bin would get a phantom stock row."
				).format(vi_tri, d.vat_tu)
			)
		if not co_lo and d.so_lo:
			frappe.throw(
				_("{0}: Item {1} is not batch-tracked, so Batch No must be left blank.").format(
					vi_tri, d.vat_tu
				)
			)
		if d.so_lo:
			chu = frappe.db.get_value("Batch", d.so_lo, "item")
			if chu != d.vat_tu:
				frappe.throw(
					_("{0}: Batch {1} belongs to item {2}, not {3}.").format(vi_tri, d.so_lo, chu, d.vat_tu)
				)
