# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# For license information, please see license.txt

from frappe.model.document import Document

from miyano_erp.bep_an import suat_an


class DailyLunchCount(Document):
	# validate: Server Script gốc "Suất ăn trưa - Tính suất & chi phí (Before Save)" đang TẮT trên
	# site gốc nên KHÔNG gọi suat_an.tinh_suat_va_chi_phi ở đây (xem docstring của suat_an.py).

	def on_update(self):
		suat_an.gui_thong_bao_bep(self)
