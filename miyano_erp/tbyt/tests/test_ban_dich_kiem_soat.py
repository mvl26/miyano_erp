# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mọi chữ người dùng đọc trong module TBYT có bản dịch vi, ja và en. Chỉ đọc tệp, không đụng DB."""

import ast
import csv
import json
import re
import unittest
from collections.abc import Iterator
from pathlib import Path

from babel.messages.pofile import read_po

from miyano_erp.tbyt import cau_ly_do, constants
from miyano_erp.tbyt.vimda import doc_trang, phu_luc

APP = Path(__file__).resolve().parents[2]
TBYT = APP / "tbyt"

# Loại A, B, C, D và ký hiệu viết giống nhau ở mọi ngôn ngữ.
KHONG_DICH = {"A", "B", "C", "D", "BB", "BB*", "NC", "TH", "KHONG_AP_DUNG", "IVD", "RUO", "VIMDA"}
# Chuỗi gốc tiếng Việt mà không có dấu.
GOC_VIET_KHONG_DAU = {"mua"}
# Câu gốc đã là tiếng Anh, chỉ trích chữ tiếng Việt: tên cột của tệp mẫu, chữ Đ trong số lưu hành.
GOC_ANH_CO_DAU = ("Excel file (.xlsx)", "Marketing Authorization Number {0}", "The number provided")
# Lỗi tải tệp, lưu tệp mà `luu_ho_so` và trang duyệt ghi.
LOI_TEP = ("Không lưu được", "Không tải được")
CHO_TRONG = re.compile(r"\{\d*\}")
CO_DAU = re.compile(r"[à-ỹđÀ-ỸĐ]")

# `__("chuỗi")`, `__("chuỗi", …, "ngữ cảnh")`; chuỗi có thể xuống dòng ngay sau dấu ngoặc.
CHUOI_JS = r'"(?:[^"\\\n]|\\.)*"'
GOI_JS = re.compile(rf"\b__\(\s*({CHUOI_JS})(?:\s*,\s*null\s*,\s*({CHUOI_JS}))?")
GOI_JS_CO_CHUOI = re.compile(r"\b__\(\s*[\"'`]")

# `_()` nhận biến chỉ khi biến mang giá trị đã được quét ở chỗ khác: giá trị Select, tên DocType, nhãn
# trường, tên vai trò. Câu thông báo phải viết thẳng trong `_()`, không thì không ai biết nó chưa dịch.
BIEN_DUOC_PHEP = {
	"KQ_LECH",
	"PL_KHONG_PHAI",
	"VAI_TRO_DUYET",
	"chi_bao",
	"chu",
	"gia_tri",
	"khop[1]",
	"mau",
	"p",
	"den",
	"doc.meta.get_label(truong)",
	"dong.quyet_dinh",
	"hien_tai",
	"item.get('tbyt_trang_thai') or 'Chưa phân loại'",
	"item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI",
	"nhom",
	"self.doctype",
	"self.loai_co_thoi_han",
	"self.trang_thai",
	"trang_thai",
}

# (chuỗi, ngữ cảnh hoặc "", nơi dùng)
Chuoi = tuple[str, str, str]

CAU_HOI_KHI_SUA = (
	"Changing this field stops buying and selling of the item until it is approved again. Continue?"
)


def _ban_dich(ngon_ngu: str) -> dict[tuple[str, str], str]:
	da_dich = {}
	po = APP / "locale" / f"{ngon_ngu}.po"  # chỉ tiếng Nhật có, giữ các chuỗi từ trước tính năng này
	if po.exists():
		with open(po, "rb") as f:
			da_dich = {(m.id, m.context or ""): m.string for m in read_po(f) if m.id and not m.fuzzy}
	with open(APP / "translations" / f"{ngon_ngu}.csv", encoding="utf-8", newline="") as f:
		da_dich.update({(r[0], r[2] if len(r) > 2 else ""): r[1] for r in csv.reader(f) if len(r) >= 2})
	return da_dich


def _tep_python() -> list[Path]:
	return [p for p in TBYT.rglob("*.py") if "tests" not in p.parts and not p.name.startswith("test_")]


def _loi_goi_python(tep: Path) -> Iterator[ast.Call]:
	for nut in ast.walk(ast.parse(tep.read_text(encoding="utf-8"))):
		if isinstance(nut, ast.Call) and isinstance(nut.func, ast.Name) and nut.func.id == "_" and nut.args:
			yield nut


def _chuoi_python(tep: Path) -> Iterator[Chuoi]:
	for nut in _loi_goi_python(tep):
		if isinstance(nut.args[0], ast.Constant):
			ngu_canh = [k.value.value for k in nut.keywords if k.arg == "context"]
			yield nut.args[0].value, ngu_canh[0] if ngu_canh else "", tep.name


def _chuoi_js(tep: Path) -> Iterator[Chuoi]:
	for goi in GOI_JS.finditer(tep.read_text(encoding="utf-8")):
		yield json.loads(goi[1]), json.loads(goi[2]) if goi[2] else "", tep.name


def _chuoi_truong(truong: dict, doctype: str) -> Iterator[Chuoi]:
	for khoa in ("label", "description"):
		if truong.get(khoa):
			yield truong[khoa], doctype, f"{doctype}.{truong['fieldname']}"
	if truong.get("fieldtype") == "Select" and truong["fieldname"] != "naming_series":
		for gia_tri in (truong.get("options") or "").split("\n"):
			if gia_tri:
				yield gia_tri, doctype, f"{doctype}.{truong['fieldname']}"


def _tep_js() -> list[Path]:
	return [
		*(APP / "public" / "js" / "tbyt").glob("*.js"),
		*TBYT.glob("doctype/*/*.js"),
		*TBYT.glob("page/*/*.js"),
		*TBYT.glob("report/*/*.js"),
	]


def _moi_chuoi() -> Iterator[Chuoi]:
	for chuoi in (*cau_ly_do.MAU_CAU, *cau_ly_do.TU_TRONG_CAU):
		if chuoi not in cau_ly_do.MAU_KHONG_CHU:
			yield chuoi, "", "cau_ly_do.py"
	for chuoi in (
		*LOI_TEP,
		doc_trang.DA_THU_HOI,
		phu_luc.VAN_BAN_DE_NGHI,
		phu_luc.FILE_KET_QUA,
		phu_luc.FILE_RIENG,
		phu_luc.ANH_SCAN,
	):
		yield chuoi, "", "hang_cho_duyet_tbyt.js"
	for chuoi in constants.CAC_QUYET_DINH:
		yield chuoi, "TBYT VIMDA Check", "item.js"
	for tep in _tep_python():
		yield from _chuoi_python(tep)
	for tep in _tep_js():
		yield from _chuoi_js(tep)
	for tep in TBYT.glob("doctype/*/*.json"):
		if tep.stem != tep.parent.name:
			continue
		doctype = json.loads(tep.read_text(encoding="utf-8"))
		yield doctype["name"], "", tep.name
		for truong in doctype["fields"]:
			yield from _chuoi_truong(truong, doctype["name"])
	for tep in TBYT.glob("page/*/*.json"):
		yield json.loads(tep.read_text(encoding="utf-8"))["title"], "", tep.name
	for tep in TBYT.glob("custom/*.json"):
		tuy_bien = json.loads(tep.read_text(encoding="utf-8"))
		for truong in tuy_bien.get("custom_fields") or []:
			yield from _chuoi_truong(truong, tuy_bien["doctype"])


class TestBanDichKiemSoat(unittest.TestCase):
	def _thieu(self, ngon_ngu: str, bo_qua) -> dict[str, str]:
		da_dich = _ban_dich(ngon_ngu)
		return {
			chuoi: noi
			for chuoi, ngu_canh, noi in _moi_chuoi()
			if chuoi not in KHONG_DICH
			and not bo_qua(chuoi)
			# Frappe tra theo ngữ cảnh rồi rơi về bản không ngữ cảnh.
			and not (da_dich.get((chuoi, ngu_canh)) or da_dich.get((chuoi, "")))
		}

	def test_du_tieng_viet(self):
		# Chuỗi gốc đã là tiếng Việt thì hiện nguyên văn.
		self.assertEqual(self._thieu("vi", CO_DAU.search), {})

	def test_du_tieng_nhat(self):
		self.assertEqual(self._thieu("ja", lambda chuoi: False), {})

	def test_du_tieng_anh(self):
		"""Chuỗi gốc tiếng Việt (giá trị Select, tên trang, câu lý do) phải có bản tiếng Anh."""

		def goc_tieng_anh(chuoi):
			if chuoi.startswith(GOC_ANH_CO_DAU):
				return True
			return chuoi not in GOC_VIET_KHONG_DAU and not CO_DAU.search(chuoi)

		self.assertEqual(self._thieu("en", goc_tieng_anh), {})

	def test_giu_du_cho_trong(self):
		"""Bản dịch thiếu `{0}` là mất dữ liệu; `{}` thay cho một `{0}` duy nhất thì được."""
		for ngon_ngu in ("vi", "ja", "en"):
			da_dich = _ban_dich(ngon_ngu)
			for chuoi, ngu_canh, noi in _moi_chuoi():
				ban = da_dich.get((chuoi, ngu_canh)) or da_dich.get((chuoi, "")) or chuoi
				goc = CHO_TRONG.findall(chuoi)
				if goc == ["{0}"]:
					ban = ban.replace("{}", "{0}")
				self.assertEqual(sorted(CHO_TRONG.findall(ban)), sorted(goc), (ngon_ngu, noi, chuoi))

	def test_quet_duoc_moi_loi_goi_js(self):
		"""Chuỗi nháy đơn hay template thì biểu thức quét bỏ sót: phải thấy ngay, không im lặng."""
		for tep in _tep_js():
			ma = tep.read_text(encoding="utf-8")
			self.assertEqual(len(GOI_JS.findall(ma)), len(GOI_JS_CO_CHUOI.findall(ma)), tep.name)

	def test_khong_dua_bien_vao_ham_dich(self):
		la = [
			f"{tep.name}:{nut.lineno}: {ast.unparse(nut.args[0])}"
			for tep in _tep_python()
			for nut in _loi_goi_python(tep)
			if not isinstance(nut.args[0], ast.Constant) and ast.unparse(nut.args[0]) not in BIEN_DUOC_PHEP
		]
		self.assertEqual(la, [])

	def test_cau_hoi_khi_sua_truong_then_chot(self):
		self.assertIn(CAU_HOI_KHI_SUA, {chuoi for chuoi, _nc, _noi in _moi_chuoi()})
		self.assertEqual(
			_ban_dich("vi")[CAU_HOI_KHI_SUA, ""],
			"Sửa trường này sẽ tắt mua bán mặt hàng đến khi duyệt lại. Tiếp tục?",
		)
