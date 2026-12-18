# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bản dịch của riêng miyano_erp, không gồm khối bản dịch ghi đè lõi.

translations/<lang>.csv gồm hai phần: đầu tệp là khối bản dịch ghi đè frappe/erpnext/hrms/helpdesk
(sinh tự động, kết thúc ở dòng HET_KHOI_LOI), dưới đó là bản dịch riêng của miyano_erp. Frappe nạp
cả hai. Bài test đối chiếu site gốc chỉ cần phần riêng, để chuỗi Frappe/ERPNext vẫn ra tiếng Anh như
lúc ghi kết quả gốc."""

import os

import frappe
from frappe.gettext.translate import get_translations_from_mo
from frappe.translate import read_csv_file
from frappe.utils import strip

HET_KHOI_LOI = "# --- Hết khối bản dịch lõi. Bản dịch riêng của miyano_erp ở dưới dòng này ---"


def ban_dich_rieng(lang: str) -> dict[str, str]:
	"""Như get_translations_from_apps(lang, ["miyano_erp"]) nhưng bỏ khối bản dịch ghi đè lõi."""
	path = os.path.join(frappe.get_app_path("miyano_erp", "translations"), f"{lang}.csv")
	rows = read_csv_file(path) if os.path.exists(path) else []
	het = next((i for i, r in enumerate(rows) if r and r[0] == HET_KHOI_LOI), None)
	if het is not None:
		rows = rows[het + 1 :]

	ket_qua = {}
	for item in rows:
		if len(item) not in (2, 3):
			continue
		nguon, dich = item[0].replace("\\n", "\n"), item[1].replace("\\n", "\n")
		khoa = f"{nguon}:{item[2]}" if len(item) == 3 and item[2] else nguon
		ket_qua[khoa] = strip(dich)
	ket_qua.update(get_translations_from_mo(lang, "miyano_erp") or {})
	return ket_qua
