"""Bản dịch của miyano_erp phủ đủ ba ngôn ngữ và không làm hỏng biến trong câu. Chỉ đọc tệp, không đụng DB."""

import csv
import json
import re
import unittest
from pathlib import Path

from babel.messages.pofile import read_po

APP = Path(__file__).resolve().parents[2]
BIEN = re.compile(r"\{(\w*)\}")


def _csv(ngon_ngu):
	with open(APP / "translations" / f"{ngon_ngu}.csv", encoding="utf-8", newline="") as f:
		return [r for r in csv.reader(f) if len(r) >= 2]


def _po(ten):
	with open(APP / "locale" / ten, "rb") as f:
		return [m for m in read_po(f) if m.id and isinstance(m.id, str)]


def _bien(chuoi):
	"""Các biến trong câu; `{}` thứ n tương đương `{n}` (cả str.format lẫn format của frappe.js)."""
	dem = iter(range(100))
	return {b or str(next(dem)) for b in BIEN.findall(chuoi.replace("{{", "").replace("}}", ""))}


class TestBanDich(unittest.TestCase):
	def test_tieng_nhat_du_moi_chuoi(self):
		da_dich = {(m.id, m.context) for m in _po("ja.po") if m.string and not m.fuzzy}
		thieu = [m.id for m in _po("main.pot") if (m.id, m.context) not in da_dich]
		self.assertEqual(thieu, [])

	def test_ten_doctype_co_tieng_viet(self):
		da_dich = {r[0] for r in _csv("vi") if r[1]}
		thieu = []
		for tep in APP.glob("*/doctype/*/*.json"):
			if tep.stem != tep.parent.name:
				continue
			ten = json.loads(tep.read_text(encoding="utf-8"))["name"]
			if ten.isascii() and ten not in da_dich:
				thieu.append(ten)
		self.assertEqual(sorted(thieu), [])

	def test_ban_dich_giu_du_bien(self):
		cap = [(n, r[0], r[1]) for n in ("vi", "en", "ja") for r in _csv(n) if r[1]]
		cap += [("ja.po", m.id, m.string) for m in _po("ja.po")]
		lech = [(n, goc, dich) for n, goc, dich in cap if _bien(goc) != _bien(dich)]
		self.assertEqual(lech, [])
