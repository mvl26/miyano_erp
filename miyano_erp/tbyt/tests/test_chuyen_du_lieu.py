# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập các quyết định phân loại đã có từ bảng tính (SRS mục 10, điểm 2 và 3)."""

import hashlib
import unicodedata
from datetime import datetime
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, get_datetime, get_fullname, getdate, today
from openpyxl import Workbook

from miyano_erp.tbyt import chuyen_du_lieu
from miyano_erp.tbyt.chuyen_du_lieu import doc_bang, kiem_thu, nhap
from miyano_erp.tbyt.constants import (
	NHOM_IVD,
	NHOM_NHAP_THIET_BI,
	NHOM_PHU_KIEN,
	NHOM_RUO,
	NHOM_THUONG,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	YC_NHAP,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.duyet import mo_lai_phan_loai, phan_loai
from miyano_erp.tbyt.tests.test_duyet_phan_loai import (
	cac_ket_luan,
	co,
	ma_chuyen,
	tao_mat_hang,
	trang_thai,
)
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
)
from miyano_erp.tbyt.trang_thai import PhienKhacVuaDoi
from miyano_erp.tbyt.xuat_ho_so import _phan_phan_loai

BAN_NHAP = "TBYT Decision Import"
NGUOI_CHAY = "_test_nhap_qd_chay@example.com"
NGUOI_DUYET = "_test_nhap_qd_duyet@example.com"
MA_BAM = "0" * 64
NGOAI_DANH_SACH = "_test_nhap_qd_ngoai@example.com"
TIEU_DE = [
	"Mã hàng",
	"Kết luận",
	"Nhóm",
	"Loại",
	"Máy chủ",
	"Nhóm kiểm tra nhập hàng",
	"Lý do",
	"Người duyệt (email)",
	"Ngày duyệt",
]
COT = (
	"ma_hang",
	"ket_luan",
	"nhom",
	"loai",
	"may_chu",
	"nhom_nhap_hang",
	"ly_do",
	"nguoi_duyet",
	"ngay_duyet",
)
# Mọi bảng mà một lần nhập có thể ghi vào.
BANG_THEO_DOI = (
	"TBYT Classification",
	"TBYT Status Log",
	"TBYT Supplier Request",
	"TBYT Decision Import Item",
	"Comment",
	"Version",
	"Error Log",
)


def tao_xlsx(dong, tieu_de=TIEU_DE) -> bytes:
	wb = Workbook()
	for hang in [tieu_de, *dong]:
		wb.active.append(hang)
	ra = BytesIO()
	wb.save(ra)
	return ra.getvalue()


class TestDocBang(FrappeTestCase):
	def test_gia_tri_excel(self):
		(dong,) = doc_bang(
			tao_xlsx(
				[
					[],
					[
						7001.0,
						f" {unicodedata.normalize('NFD', PL_KHONG_PHAI)} ",
						"ruo",
						"b",
						None,
						"Thiết  bị",
						"\xa0Dung môi ",
						" A@Example.com ",
						datetime(2026, 12, 8, 9, 30),
					],
				]
			)
		)
		self.assertEqual(
			dong,
			{
				"so_dong": 3,
				"ma_hang": "7001",
				"ket_luan": PL_KHONG_PHAI,
				"nhom": NHOM_RUO,
				"loai": "B",
				"may_chu": "",
				"nhom_nhap_hang": NHOM_NHAP_THIET_BI,
				"ly_do": "Dung môi",
				"nguoi_duyet": "a@example.com",
				"ngay_duyet": "2026-12-08",
			},
		)

	def test_cot_xep_khac_thu_tu_va_tieu_de_nfd(self):
		tieu_de = [unicodedata.normalize("NFD", cot).upper() for cot in reversed(TIEU_DE)]
		(dong,) = doc_bang(tao_xlsx([list(reversed(COT))], tieu_de=tieu_de))
		self.assertEqual((dong["nhom"], dong["nhom_nhap_hang"]), ("nhom", "nhom_nhap_hang"))
		self.assertEqual((dong["ma_hang"], dong["loai"]), ("ma_hang", "loai"))

	def test_thieu_cot(self):
		with self.assertRaises(frappe.ValidationError) as loi:
			doc_bang(tao_xlsx([], tieu_de=[cot for cot in TIEU_DE if cot != "Nhóm"]))
		self.assertTrue(str(loi.exception).endswith(": Nhóm"), str(loi.exception))

	def test_hai_trang_tinh_cung_khop(self):
		wb = Workbook()
		wb.active.append(TIEU_DE)
		wb.create_sheet("Ghi chú").append(["Mã hàng"])
		wb.create_sheet("Bản cũ").append(TIEU_DE)
		ra = BytesIO()
		wb.save(ra)
		with self.assertRaises(frappe.ValidationError) as loi:
			doc_bang(ra.getvalue())
		self.assertIn("Bản cũ", str(loi.exception))
		self.assertNotIn("Ghi chú", str(loi.exception))


class TestNhapQuyetDinh(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		for email in (NGUOI_CHAY, NGUOI_DUYET, NGOAI_DANH_SACH):
			tao_nguoi(email, "Item Manager")
		bat_kiem_soat()
		dat_nguoi_duyet(NGUOI_CHAY, NGUOI_DUYET)
		self.item = tao_mat_hang().name

	def _dong(self, ma_hang, ket_luan=PL_KHONG_PHAI, **truong):
		gia_tri = {
			"ma_hang": ma_hang,
			"ket_luan": ket_luan,
			"ly_do": "Đã xét ở bảng tính",
			"nguoi_duyet": NGUOI_DUYET,
			"ngay_duyet": "08/12/2026",
			**truong,
		}
		return [gia_tri.get(cot) for cot in COT]

	def _tep(self, dong):
		tep = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"quyet-dinh-{frappe.generate_hash(length=8)}.xlsx",
				"content": tao_xlsx(dong),
				"is_private": 1,
			}
		).insert()
		self.addCleanup(
			frappe.delete_doc, "File", tep.name, force=True, ignore_missing=True, ignore_permissions=True
		)
		return tep.file_url

	def _ban_nhap(self, *dong):
		"""Bản nhập do người chạy tạo; từ đây test chạy dưới tên người đó."""
		frappe.set_user(NGUOI_CHAY)
		return frappe.get_doc({"doctype": BAN_NHAP, "tep": self._tep(dong)}).insert().name

	def _nhap(self, ten, **kwargs):
		return nhap(ten, kiem_thu(ten)["ma_bam"], **kwargs)

	def _dem(self, ket_qua):
		return tuple(len(ket_qua[khoa]) for khoa in ("xong", "bo_qua", "loi"))

	def _ly_do(self, ket_qua, khoa="loi"):
		return {d["mat_hang"]: d["ly_do"] for d in ket_qua[khoa]}

	# --- Kiểm thử ---

	def test_kiem_thu_khong_ghi(self):
		hong = tao_mat_hang().name
		ten = self._ban_nhap(
			self._dong(self.item, PL_TBYT, nhom=NHOM_THUONG),
			self._dong(hong, ly_do=""),
			self._dong("_KHONG_CO"),
		)
		so_thong_bao = len(frappe.local.message_log)
		truoc = {bang: frappe.db.count(bang) for bang in BANG_THEO_DOI}
		cau_ghi = []
		goc = frappe.db.sql

		def theo_doi(query, *args, **kwargs):
			cau = str(query).strip().lower()
			if not cau.startswith(("select", "show", "desc")) or "for update" in cau or "nextval" in cau:
				cau_ghi.append(cau)
			return goc(query, *args, **kwargs)

		with patch.object(frappe.db, "sql", theo_doi):
			ket_qua = kiem_thu(ten)

		self.assertEqual(cau_ghi, [])
		self.assertEqual({bang: frappe.db.count(bang) for bang in BANG_THEO_DOI}, truoc)
		self.assertEqual(trang_thai(self.item), TT_CHUA_PHAN_LOAI)
		self.assertEqual(len(frappe.local.message_log), so_thong_bao)
		self.assertEqual(ket_qua["xong"], [self.item])
		self.assertEqual([(d["dong"], d["mat_hang"]) for d in ket_qua["loi"]], [(3, hong), (4, "_KHONG_CO")])

	def test_kiem_thu_bao_dung_nhu_khi_nhap(self):
		da_xong = tao_mat_hang().name
		may = tao_mat_hang().name
		cac_ma = [tao_mat_hang().name for _i in range(5)]
		frappe.set_user(NGUOI_CHAY)
		phan_loai(da_xong, PL_KHONG_PHAI, "đã duyệt")
		phu_kien = {"ket_luan": PL_TBYT, "nhom": NHOM_PHU_KIEN}
		ten = self._ban_nhap(
			self._dong(self.item),
			self._dong(da_xong),
			self._dong(cac_ma[0], **phu_kien, may_chu=cac_ma[0]),
			self._dong(cac_ma[1], **phu_kien),
			self._dong(cac_ma[2], **phu_kien, may_chu=may),
			self._dong(may),
			self._dong(cac_ma[3], PL_CAN_THEM),
			self._dong(cac_ma[4]),
			self._dong(cac_ma[4].lower(), PL_TBYT, nhom=NHOM_THUONG),
		)
		thu = kiem_thu(ten)
		self.assertEqual(self._dem(thu), (2, 1, 6))
		that = self._nhap(ten)
		for khoa in ("xong", "bo_qua", "loi"):
			self.assertEqual(that[khoa], thu[khoa])
		for ma in cac_ma:
			self.assertEqual((trang_thai(ma), cac_ket_luan(ma)), (TT_CHUA_PHAN_LOAI, []))

	# --- Nhập ---

	def test_nhap(self):
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-QD-{frappe.generate_hash(length=6)}", phan_loai="B")
		co_so = tao_mat_hang(so_luu_hanh=so.name).name
		chua_so = tao_mat_hang().name
		ten = self._ban_nhap(
			self._dong(self.item, nhom=NHOM_RUO),
			self._dong(co_so, PL_TBYT, nhom=NHOM_THUONG, loai="B", nhom_nhap_hang=NHOM_NHAP_THIET_BI),
			self._dong(chua_so, PL_TBYT, nhom=NHOM_THUONG),
		)

		ket_qua = self._nhap(ten)

		self.assertEqual(ket_qua["xong"], [self.item, co_so, chua_so])
		self.assertEqual((ket_qua["bo_qua"], ket_qua["loi"], ket_qua["con_lai"]), ([], [], 0))
		self.assertEqual((trang_thai(self.item), ma_chuyen(self.item)), (TT_KHONG_PHAI, ["T01", "T02"]))
		self.assertEqual((trang_thai(co_so), ma_chuyen(co_so)), (TT_CHO_TRA, ["T01", "T03"]))
		self.assertEqual((trang_thai(chua_so), ma_chuyen(chua_so)), (TT_CHO_NCC, ["T01", "T04"]))
		self.assertEqual(
			frappe.get_all("TBYT Supplier Request", {"mat_hang": chua_so}, pluck="trang_thai"), [YC_NHAP]
		)
		self.assertEqual(frappe.db.get_value("Item", self.item, "tbyt_ruo"), 1)
		self.assertEqual(frappe.db.get_value("Item", co_so, "tbyt_nhom_nhap_hang"), NHOM_NHAP_THIET_BI)

	def test_ghi_ai_duyet_ai_nhap(self):
		ten = self._ban_nhap(self._dong(self.item, nguoi_duyet=NGUOI_DUYET.upper()))
		self._nhap(ten)
		ban_ghi = frappe.get_last_doc(
			"TBYT Classification", {"mat_hang": self.item, "ket_luan": PL_KHONG_PHAI}
		)
		self.assertEqual(
			(ban_ghi.nguoi, ban_ghi.thoi_diem, ban_ghi.nguoi_nhap, ban_ghi.nguon),
			(NGUOI_DUYET, get_datetime("2026-12-08"), NGUOI_CHAY, ten),
		)
		# Lịch sử trạng thái ghi người và lúc thật sự chuyển.
		lich_su = frappe.get_last_doc("TBYT Status Log", {"mat_hang": self.item, "ma_chuyen": "T02"})
		self.assertEqual((lich_su.nguoi, getdate(lich_su.thoi_diem)), (NGUOI_CHAY, getdate()))

	def test_ngay_duyet(self):
		cac_o = {
			"1/2/2026": "2026-02-01",
			datetime(2026, 2, 1): "2026-02-01",
			today(): today(),
			getdate(add_days(today(), 1)): None,
			"31/02/2026": None,
			"12/25/2026": None,
			"1/2/26": None,
			"31/12/2019": None,
			"01/01/2020": "2020-01-01",
			"": None,
			46000: None,
		}
		ma = {o: tao_mat_hang().name for o in cac_o}
		ket_qua = self._nhap(self._ban_nhap(*[self._dong(ma[o], ngay_duyet=o) for o in cac_o]))
		self.assertEqual(ket_qua["xong"], [ma[o] for o, ngay in cac_o.items() if ngay])
		self.assertEqual(list(self._ly_do(ket_qua)), [ma[o] for o, ngay in cac_o.items() if not ngay])
		for o, ngay in cac_o.items():
			self.assertEqual([str(d.thoi_diem.date()) for d in cac_ket_luan(ma[o])], [ngay] if ngay else [])

	def test_nguoi_duyet_trong_file_khong_hop_le(self):
		mat_vai_tro = tao_nguoi("_test_nhap_qd_mat_vai@example.com", "Stock User")
		dat_nguoi_duyet(NGUOI_CHAY, NGUOI_DUYET, mat_vai_tro)
		sai = {tao_mat_hang().name: nguoi for nguoi in (NGOAI_DANH_SACH, mat_vai_tro, "la@example.com", "")}
		ten = self._ban_nhap(
			*[self._dong(ma, nguoi_duyet=nguoi) for ma, nguoi in sai.items()], self._dong(self.item)
		)

		ket_qua = self._nhap(ten)

		self.assertEqual(ket_qua["xong"], [self.item])
		self.assertEqual(set(self._ly_do(ket_qua)), set(sai))
		for ma in sai:
			self.assertEqual((trang_thai(ma), cac_ket_luan(ma)), (TT_CHUA_PHAN_LOAI, []))

	def test_dong_hong_giua_chung_khong_de_lai_gi(self):
		"""Lỗi sau khi đã ghi bản ghi phân loại: savepoint của dòng đó hoàn lại."""
		hong = tao_mat_hang().name
		goc = chuyen_du_lieu._phan_loai_mot

		def phan_loai_mot(item_code, *args):
			goc(item_code, *args)
			if item_code == hong:
				frappe.throw("hỏng <b>sau</b> khi ghi")

		ten = self._ban_nhap(self._dong(hong), self._dong(self.item))
		so_thong_bao = len(frappe.local.message_log)
		with patch.object(chuyen_du_lieu, "_phan_loai_mot", phan_loai_mot):
			ket_qua = self._nhap(ten)
		self.assertEqual((ket_qua["xong"], self._ly_do(ket_qua)), ([self.item], {hong: "hỏng sau khi ghi"}))
		self.assertEqual((trang_thai(hong), cac_ket_luan(hong)), (TT_CHUA_PHAN_LOAI, []))
		self.assertEqual(len(frappe.local.message_log), so_thong_bao)

	def test_xung_dot_phien_khac_hong_ca_me(self):
		ten = self._ban_nhap(self._dong(self.item))
		with patch.object(chuyen_du_lieu, "_phan_loai_mot", side_effect=frappe.QueryDeadlockError):
			self.assertRaises(PhienKhacVuaDoi, self._nhap, ten)

	# --- Chạy lại ---

	def test_chay_lai(self):
		khac = tao_mat_hang().name
		dong = [self._dong(self.item), self._dong(khac, PL_TBYT, nhom=NHOM_THUONG)]
		ten = self._ban_nhap(*dong)
		self.assertEqual(self._dem(self._nhap(ten)), (2, 0, 0))

		self.assertEqual(self._dem(kiem_thu(ten)), (0, 2, 0))
		self.assertEqual(self._dem(self._nhap(ten)), (0, 2, 0))
		self.assertEqual(self._dem(self._nhap(self._ban_nhap(*dong))), (0, 2, 0))

		self.assertEqual([len(cac_ket_luan(ma)) for ma in (self.item, khac)], [1, 1])
		self.assertEqual(frappe.db.count("TBYT Supplier Request", {"mat_hang": khac}), 1)
		self.assertEqual({d.ket_qua for d in frappe.get_doc(BAN_NHAP, ten).dong}, {"Đã nhập"})

	def test_da_mo_lai_phan_loai_thi_khong_nhap_lai_quyet_dinh_cu(self):
		dong = self._dong(self.item)
		ten = self._ban_nhap(dong)
		self._nhap(ten)
		mo_lai_phan_loai(self.item, "duyệt nhầm")

		for ban in (ten, self._ban_nhap(dong)):
			self.assertEqual(self._dem(self._nhap(ban)), (0, 1, 0))
		self.assertEqual((trang_thai(self.item), len(cac_ket_luan(self.item))), (TT_CHUA_PHAN_LOAI, 1))

	def test_sua_xong_chay_lai_dong_loi(self):
		dat_nguoi_duyet(NGUOI_CHAY)
		ten = self._ban_nhap(self._dong(self.item))
		self.assertEqual(self._dem(self._nhap(ten)), (0, 0, 1))
		dat_nguoi_duyet(NGUOI_CHAY, NGUOI_DUYET)
		self.assertEqual(self._dem(self._nhap(ten)), (1, 0, 0))

	def test_theo_me(self):
		cac_ma = [self.item, *[tao_mat_hang().name for _i in range(2)]]
		ten = self._ban_nhap(*map(self._dong, cac_ma))
		with patch.object(chuyen_du_lieu, "DONG_MOT_ME", 2):
			lan_1 = self._nhap(ten)
			self.assertEqual((lan_1["xong"], lan_1["con_lai"], lan_1["tong"]), (cac_ma[:2], 1, 3))
			lan_2 = self._nhap(ten, tiep_tuc=1)
			self.assertEqual((lan_2["xong"], lan_2["bo_qua"], lan_2["con_lai"]), (cac_ma[2:], [], 0))

	# --- Quyền và toàn vẹn ---

	def test_chi_nguoi_duyet_chay(self):
		ten = self._ban_nhap(self._dong(self.item))
		for nguoi in (NGOAI_DANH_SACH, "Administrator"):
			frappe.set_user(nguoi)
			self.assertRaises(frappe.PermissionError, kiem_thu, ten)
			self.assertRaises(frappe.PermissionError, nhap, ten, MA_BAM)
		self.assertEqual(trang_thai(self.item), TT_CHUA_PHAN_LOAI)

	def test_khong_sua_dong_va_tep_sau_khi_doc(self):
		ten = self._ban_nhap(self._dong(self.item, nguoi_duyet=NGOAI_DANH_SACH))
		self._nhap(ten)

		doc = frappe.get_doc(BAN_NHAP, ten)
		doc.dong[0].nguoi_duyet = NGUOI_DUYET
		self.assertRaises(frappe.ValidationError, doc.save)
		doc = frappe.get_doc(BAN_NHAP, ten)
		doc.set("dong", [])
		self.assertRaises(frappe.ValidationError, doc.save)
		doc = frappe.get_doc(BAN_NHAP, ten)
		doc.tep = self._tep([self._dong(self.item)])
		self.assertRaises(frappe.ValidationError, doc.save)
		moi = frappe.new_doc(BAN_NHAP, tep=self._tep([]))
		moi.append("dong", {"ma_hang": self.item})
		self.assertRaises(frappe.ValidationError, moi.insert)

	def test_khong_dinh_tep_rieng_cua_nguoi_khac(self):
		url = self._tep([self._dong(self.item)])
		frappe.set_user(NGUOI_CHAY)
		self.assertRaises(frappe.PermissionError, frappe.get_doc({"doctype": BAN_NHAP, "tep": url}).insert)

	def test_chi_nguoi_duyet_dat_tep(self):
		frappe.set_user(NGOAI_DANH_SACH)
		doc = frappe.get_doc({"doctype": BAN_NHAP, "tep": self._tep([self._dong(self.item)])})
		self.assertRaises(frappe.PermissionError, doc.insert)
		ten = self._ban_nhap(self._dong(self.item))
		frappe.set_user("Administrator")
		doc = frappe.get_doc(BAN_NHAP, ten)
		# Khác nội dung: Frappe cho hai tệp giống hệt nhau cùng một URL.
		doc.tep = self._tep([self._dong(self.item, ly_do="khác")])
		self.assertRaises(frappe.PermissionError, doc.save)

	def test_form_biet_ai_la_nguoi_duyet(self):
		ten = self._ban_nhap(self._dong(self.item))
		for nguoi, duoc in ((NGUOI_CHAY, True), (NGOAI_DANH_SACH, False)):
			frappe.set_user(nguoi)
			doc = frappe.get_doc(BAN_NHAP, ten)
			doc.run_method("onload")
			self.assertEqual(doc.get_onload("co_the_duyet"), duoc)

	# --- Mã băm: nhập đúng tệp đã kiểm ---

	def _ghi_de_tep(self, ten, *dong):
		"""Đổi nội dung mà URL giữ nguyên."""
		tep = frappe.get_last_doc("File", {"file_url": frappe.db.get_value(BAN_NHAP, ten, "tep")})
		with open(tep.get_full_path(), "wb") as f:
			f.write(tao_xlsx(dong))

	def test_nhap_dung_tep_da_kiem(self):
		ten = self._ban_nhap(self._dong(self.item))
		noi_dung = frappe.get_last_doc(
			"File", {"file_url": frappe.db.get_value(BAN_NHAP, ten, "tep")}
		).get_content()
		ma_bam = kiem_thu(ten)["ma_bam"]
		self.assertEqual(ma_bam, hashlib.sha256(noi_dung).hexdigest())
		self.assertRaises(frappe.ValidationError, nhap, ten)
		self.assertRaises(frappe.ValidationError, nhap, ten, MA_BAM)

		self._ghi_de_tep(ten, self._dong(self.item, PL_TBYT, nhom=NHOM_THUONG))
		self.assertRaises(frappe.ValidationError, nhap, ten, ma_bam)
		self.assertEqual((trang_thai(self.item), cac_ket_luan(self.item)), (TT_CHUA_PHAN_LOAI, []))

	def test_doi_tep_giua_hai_me(self):
		khac = tao_mat_hang().name
		ten = self._ban_nhap(self._dong(self.item), self._dong(khac))
		ma_bam = kiem_thu(ten)["ma_bam"]
		with patch.object(chuyen_du_lieu, "DONG_MOT_ME", 1):
			nhap(ten, ma_bam)
			self._ghi_de_tep(ten, self._dong(khac, PL_TBYT, nhom=NHOM_THUONG))
			self.assertRaises(frappe.ValidationError, nhap, ten, ma_bam, tiep_tuc=1)
		# Các dòng đã đọc là của tệp cũ: không cấp mã băm mới cho chúng.
		self.assertRaises(frappe.ValidationError, kiem_thu, ten)
		self.assertEqual(trang_thai(khac), TT_CHUA_PHAN_LOAI)

	def test_khong_tu_sua_ma_bam(self):
		ten = self._ban_nhap(self._dong(self.item, ly_do=""))
		self._nhap(ten)
		doc = frappe.get_doc(BAN_NHAP, ten)
		doc.ma_bam = MA_BAM
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_liet_ke_dong_hop_le(self):
		ten = self._ban_nhap(
			self._dong(
				self.item.lower(), PL_TBYT, nhom=NHOM_IVD, loai="C", nhom_nhap_hang=NHOM_NHAP_THIET_BI
			),
			self._dong("_KHONG_CO"),
		)
		self.assertEqual(
			kiem_thu(ten)["hop_le"],
			[
				{
					"dong": 2,
					"mat_hang": self.item,
					"ten_hang": "Mặt hàng thử",
					"ket_luan": PL_TBYT,
					"nhom": NHOM_IVD,
					"loai": "C",
					"may_chu": None,
					"nhom_nhap_hang": NHOM_NHAP_THIET_BI,
					"ly_do": "Đã xét ở bảng tính",
					"nguoi_duyet": NGUOI_DUYET,
					"ngay_duyet": "2026-12-08",
					"ghi_chu": None,
				}
			],
		)

	# --- Quyết định đã nhập, mặt hàng đã phân loại ---

	def test_cung_ngay_khac_nhom_thi_nhap_duoc(self):
		may = tao_mat_hang().name
		cac_lan = (
			{"nhom": NHOM_THUONG},
			{"nhom": NHOM_IVD},
			{"nhom": NHOM_IVD, "loai": "B"},
			{"nhom": NHOM_PHU_KIEN, "loai": "B", "may_chu": may},
		)
		for truong in cac_lan:
			ban = self._ban_nhap(self._dong(self.item, PL_TBYT, **truong))
			self.assertEqual(self._dem(self._nhap(ban)), (1, 0, 0), truong)
			mo_lai_phan_loai(self.item, "ghi lại")
		for truong in cac_lan:
			ban = self._ban_nhap(self._dong(self.item, PL_TBYT, **truong))
			self.assertEqual(self._dem(self._nhap(ban)), (0, 1, 0), truong)
		self.assertEqual(len(cac_ket_luan(self.item)), 4)

	def test_cau_bo_qua(self):
		cho_ncc, khong_phai, du = (tao_mat_hang().name for _i in range(3))
		dat_trang_thai(cho_ncc, TT_CHO_NCC)
		dat_trang_thai(khong_phai, TT_KHONG_PHAI)
		dat_trang_thai(du, TT_DU_DIEU_KIEN)
		la_tbyt = {"ket_luan": PL_TBYT, "nhom": NHOM_THUONG, "loai": "B"}
		ly_do = self._ly_do(
			kiem_thu(
				self._ban_nhap(
					self._dong(cho_ncc, **la_tbyt),
					self._dong(khong_phai, **la_tbyt),
					self._dong(du, **la_tbyt),
				)
			),
			"bo_qua",
		)
		self.assertIn("were not recorded", ly_do[cho_ncc])
		self.assertIn("contradicts", ly_do[khong_phai])
		for cau in ("were not recorded", "contradicts"):
			self.assertNotIn(cau, ly_do[du])
		trai = kiem_thu(self._ban_nhap(self._dong(du), self._dong(khong_phai)))
		self.assertIn("contradicts", self._ly_do(trai, "bo_qua")[du])
		self.assertNotIn("contradicts", self._ly_do(trai, "bo_qua")[khong_phai])

	def test_bao_gia_tri_bi_bo(self):
		thua = {"loai": "B", "may_chu": "X", "nhom_nhap_hang": NHOM_NHAP_THIET_BI}
		khac = tao_mat_hang().name
		ten = self._ban_nhap(
			self._dong(self.item, **thua), self._dong(khac, PL_TBYT, nhom=NHOM_THUONG, **thua)
		)
		thu = kiem_thu(ten)
		ket_qua = self._nhap(ten)
		self.assertEqual(ket_qua["xong"], [self.item, khac])
		ly_do = self._ly_do(ket_qua, "canh_bao")
		self.assertTrue(ly_do[self.item].endswith(": Loại; Máy chủ; Nhóm kiểm tra nhập hàng"), ly_do)
		self.assertTrue(ly_do[khac].endswith(": Máy chủ"), ly_do)
		self.assertEqual([d["ghi_chu"] for d in thu["hop_le"]], list(ly_do.values()))
		self.assertEqual([d.ghi_chu for d in frappe.get_doc(BAN_NHAP, ten).dong], list(ly_do.values()))

	def test_may_chu_dang_la_tbyt_ma_tep_ghi_khong_phai(self):
		"""Dòng của máy chủ bị bỏ qua, máy chủ vẫn là TBYT: phụ kiện không bị lỗi theo."""
		may = tao_mat_hang().name
		dat_trang_thai(may, TT_CHO_NCC)
		ten = self._ban_nhap(self._dong(may), self._dong(self.item, PL_TBYT, nhom=NHOM_PHU_KIEN, may_chu=may))
		self.assertEqual(self._dem(self._nhap(ten)), (1, 1, 0))
		self.assertEqual(frappe.db.get_value("Item", self.item, "tbyt_may_chu"), may)

	def test_ly_do_tung_dong_loi(self):
		co_chu = {
			"no item code": {"ma_hang": ""},
			"_KHONG_CO not found": {"ma_hang": "_KHONG_CO"},
			"Invalid Conclusion": {"ket_luan": "Có thể"},
			"Reason is required": {"ly_do": ""},
			"Device Group is required": {"ket_luan": PL_TBYT},
			"Host Device is required": {"ket_luan": PL_TBYT, "nhom": NHOM_PHU_KIEN},
			"Invalid Classification: E": {"ket_luan": PL_TBYT, "nhom": NHOM_THUONG, "loai": "E"},
			"Invalid Receipt Check Group: Máy": {
				"ket_luan": PL_TBYT,
				"nhom": NHOM_THUONG,
				"nhom_nhap_hang": "Máy",
			},
			"listed in TBYT Settings: la@example.com": {"nguoi_duyet": "la@example.com"},
			"in the future": {"ngay_duyet": add_days(getdate(), 1)},
			"before 01/01/2020": {"ngay_duyet": "31/12/2019"},
			"Use dd/mm/yyyy": {"ngay_duyet": "hôm qua"},
		}
		dong = [self._dong(**{"ma_hang": tao_mat_hang().name, **truong}) for truong in co_chu.values()]
		ket_qua = self._nhap(self._ban_nhap(*dong))
		self.assertEqual((ket_qua["xong"], len(ket_qua["loi"])), ([], len(co_chu)))
		for cau, loi in zip(co_chu, ket_qua["loi"], strict=True):
			self.assertIn(cau, loi["ly_do"])

	def test_co_mua_ban_truoc_va_sau_ngay_chay(self):
		tat_kiem_soat()
		truoc = [tao_mat_hang().name for _i in range(2)]
		cu = [co(ma) for ma in truoc]
		self._nhap(self._ban_nhap(self._dong(truoc[0]), self._dong(truoc[1], PL_TBYT, nhom=NHOM_THUONG)))
		self.assertEqual([trang_thai(ma) for ma in truoc], [TT_KHONG_PHAI, TT_CHO_NCC])
		self.assertEqual([co(ma) for ma in truoc], cu)

		frappe.set_user("Administrator")
		bat_kiem_soat()
		sau = [tao_mat_hang().name for _i in range(2)]
		self.assertEqual([co(ma) for ma in sau], [(0, 0), (0, 0)])
		self._nhap(self._ban_nhap(self._dong(sau[0]), self._dong(sau[1], PL_TBYT, nhom=NHOM_THUONG)))
		self.assertEqual([co(ma) for ma in sau], [(1, 1), (0, 0)])

	def test_ho_so_truy_vet_ghi_ban_nhap(self):
		ten = self._ban_nhap(self._dong(self.item))
		self._nhap(ten)
		mo_lai_phan_loai(self.item, "ghi lại")
		phan_loai(self.item, PL_KHONG_PHAI, "duyệt trực tiếp")
		nguoi = [dong[1] for dong in _phan_phan_loai(self.item)["dong"] if dong[3] == PL_KHONG_PHAI]
		self.assertEqual(
			sorted(nguoi),
			sorted(
				[
					f"{get_fullname(NGUOI_DUYET)} (nhập từ bản {ten} bởi {get_fullname(NGUOI_CHAY)})",
					get_fullname(NGUOI_CHAY),
				]
			),
		)
