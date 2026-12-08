# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hợp đồng lao động: ba hàm của module phải làm GIỐNG HỆT ba Server Script gốc của site chính.
Cùng một dữ liệu được đưa qua script gốc (chạy trong sandbox của Frappe) và qua hàm của module."""

import datetime
import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import hop_dong_lao_dong as hdld
from miyano_erp.miyano_hr.tests.chung import chay_goc, nguoi_dung, nhan_vien

KIEM_TRA = "HĐLĐ - Kiểm tra và trạng thái"
CAP_NHAT = "HĐLĐ - Cập nhật hồ sơ nhân viên"
HANG_NGAY = "HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày"
HOM_NAY = datetime.datetime(2026, 12, 7, 7, 5, 0)  # thứ Hai
CO_BAN = {"contract_kind": "Xác định thời hạn", "document_kind": "Hợp đồng", "start_date": "2026-01-01"}
DA_KY = {"is_signed": 1, "legacy_import": 1}
# Tình huống lưu hợp đồng: giá trị nhập → (lỗi hoặc trạng thái) phải như script gốc.
TINH_HUONG = {
	"chưa ký": {},
	"đã ký, còn dài": dict(DA_KY, end_date="2027-12-31"),
	"đã ký, không có ngày kết thúc": DA_KY,
	"còn đúng 30 ngày": dict(DA_KY, end_date="2027-01-06"),
	"còn 31 ngày": dict(DA_KY, end_date="2027-01-07"),
	"nhắc trước 60 ngày, còn 45": dict(DA_KY, end_date="2027-01-21", reminder_days=60),
	"hết hạn hôm qua": dict(DA_KY, end_date="2026-12-06"),
	"hết hạn hôm nay": dict(DA_KY, end_date="2026-12-07"),
	"đã thanh lý hôm nay": dict(DA_KY, end_date="2027-12-31", termination_date="2026-12-07"),
	"thanh lý ngày mai": dict(DA_KY, end_date="2027-12-31", termination_date="2026-12-08"),
	"không xác định thời hạn: bỏ ngày kết thúc": dict(
		DA_KY, contract_kind="Không xác định thời hạn", end_date="2026-06-30"
	),
	"phụ lục thiếu hợp đồng gốc": {"document_kind": "Phụ lục"},
	"biên bản thanh lý có hợp đồng gốc": {"document_kind": "Biên bản thanh lý", "parent_contract": "<GOC>"},
	"hợp đồng gốc là chính nó": {"document_kind": "Phụ lục", "parent_contract": "<CHINH_NO>"},
	"tick đã ký mà chưa có bản scan": {"is_signed": 1},
	"đã ký có bản scan": {"is_signed": 1, "signed_file": "/private/files/hdld.pdf", "end_date": "2027-12-31"},
	"ngày kết thúc trước ngày bắt đầu": {"end_date": "2025-12-31"},
}


def _dong_bang(luc=HOM_NAY):
	return (
		patch("frappe.utils.data.now_datetime", return_value=luc),
		patch("frappe.utils.now_datetime", return_value=luc),
	)


class TestHopDongLaoDong(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.nv = nhan_vien("HDLD Nhân viên A")
		cls.nv_b = nhan_vien("HDLD Nhân viên B")
		with _dong_bang()[0], _dong_bang()[1]:
			cls.goc = cls._hop_dong(cls.nv, **dict(DA_KY, end_date="2027-12-31")).insert().name

	@classmethod
	def _hop_dong(cls, nv, **gia_tri):
		return frappe.get_doc({"doctype": "Employment Contract", "employee": nv, **CO_BAN, **gia_tri})

	def _mot_lan(self, gia_tri, ham):
		gia_tri = {k: (self.goc if v == "<GOC>" else v) for k, v in gia_tri.items()}
		d = self._hop_dong(self.nv, **gia_tri)
		if gia_tri.get("parent_contract") == "<CHINH_NO>":
			d.name = d.parent_contract = "HDLD-TU-THAN"
		try:
			with _dong_bang()[0], _dong_bang()[1]:
				ham(d)
		except frappe.ValidationError as e:
			return {"loi": str(e)}
		return {"status": d.status, "end_date": str(d.end_date)}

	def test_kiem_tra_va_trang_thai_nhu_script_goc(self):
		ket_qua = {}
		for ten, gia_tri in TINH_HUONG.items():
			goc = self._mot_lan(gia_tri, lambda d: chay_goc(KIEM_TRA, {"doc": d}))
			moi = self._mot_lan(gia_tri, hdld.kiem_tra_va_trang_thai)
			self.assertEqual(goc, moi, ten)
			ket_qua[ten] = moi
		self.assertEqual(
			{k: v.get("status") for k, v in ket_qua.items() if "status" in v},
			{
				"chưa ký": "Dự thảo",
				"đã ký, còn dài": "Hiệu lực",
				"đã ký, không có ngày kết thúc": "Hiệu lực",
				"còn đúng 30 ngày": "Sắp hết hạn",
				"còn 31 ngày": "Hiệu lực",
				"nhắc trước 60 ngày, còn 45": "Sắp hết hạn",
				"hết hạn hôm qua": "Hết hạn",
				"hết hạn hôm nay": "Sắp hết hạn",
				"đã thanh lý hôm nay": "Đã thanh lý",
				"thanh lý ngày mai": "Hiệu lực",
				"không xác định thời hạn: bỏ ngày kết thúc": "Hiệu lực",
				"biên bản thanh lý có hợp đồng gốc": "Dự thảo",
				"đã ký có bản scan": "Hiệu lực",
			},
		)
		self.assertEqual(ket_qua["không xác định thời hạn: bỏ ngày kết thúc"]["end_date"], "None")
		self.assertEqual(len([v for v in ket_qua.values() if "loi" in v]), 4)

	def test_cap_nhat_ho_so_nhan_vien_nhu_script_goc(self):
		cho = {
			"hợp đồng hiệu lực": ({"status": "Hiệu lực", "end_date": "2027-06-30"}, True),
			"hợp đồng sắp hết hạn": ({"status": "Sắp hết hạn", "end_date": "2026-12-20"}, True),
			"hợp đồng dự thảo": ({"status": "Dự thảo", "end_date": "2027-06-30"}, False),
			"hợp đồng hết hạn": ({"status": "Hết hạn", "end_date": "2026-01-01"}, False),
			"phụ lục hiệu lực": (
				{"status": "Hiệu lực", "end_date": "2027-06-30", "document_kind": "Phụ lục"},
				False,
			),
			"hiệu lực, không có ngày kết thúc": ({"status": "Hiệu lực", "end_date": None}, True),
		}
		for ten, (gia_tri, co_ghi) in cho.items():
			ket_qua = []
			for ham in (lambda d: chay_goc(CAP_NHAT, {"doc": d}), hdld.cap_nhat_ho_so_nhan_vien):
				frappe.db.set_value("Employee", self.nv_b, "contract_end_date", "2000-01-01")
				ham(self._hop_dong(self.nv_b, **gia_tri))
				ket_qua.append(str(frappe.db.get_value("Employee", self.nv_b, "contract_end_date")))
			self.assertEqual(ket_qua[0], ket_qua[1], ten)
			self.assertEqual(ket_qua[1] != "2000-01-01", co_ghi, ten)

	def test_luu_hop_dong_di_qua_hook(self):
		su_kien = frappe.get_hooks("doc_events")["Employment Contract"]
		self.assertEqual(
			su_kien["validate"], ["miyano_erp.miyano_hr.hop_dong_lao_dong.kiem_tra_va_trang_thai"]
		)
		self.assertEqual(
			su_kien["on_update"], ["miyano_erp.miyano_hr.hop_dong_lao_dong.cap_nhat_ho_so_nhan_vien"]
		)
		with _dong_bang()[0], _dong_bang()[1]:
			d = self._hop_dong(self.nv_b, **dict(DA_KY, end_date="2026-12-31")).insert()
		self.assertEqual(d.status, "Sắp hết hạn")
		self.assertTrue(d.name.startswith("HDLD-2026-"))
		self.assertEqual(str(frappe.db.get_value("Employee", self.nv_b, "contract_end_date")), "2026-12-31")
		self.assertRaises(frappe.ValidationError, self._hop_dong(self.nv_b, document_kind="Phụ lục").insert)

	# ------------------------------------------------------------ job hằng ngày

	def _chay_chuoi(self, chay, ngay_chay) -> list:
		thu, ket_qua = [], []

		def ghi_thu(**kw):
			thu.append(
				{k: kw.get(k) for k in ("subject", "message", "reference_doctype", "reference_name", "now")}
				| {"recipients": sorted(kw.get("recipients") or [])}
			)

		frappe.db.savepoint("hdld_chuoi")
		try:
			for ngay in ngay_chay:
				luc = datetime.datetime.strptime(ngay + " 07:05:00", "%Y-%m-%d %H:%M:%S")
				thu.clear()
				with _dong_bang(luc)[0], _dong_bang(luc)[1], patch("frappe.sendmail", side_effect=ghi_thu):
					chay()
				ket_qua.append(
					json.loads(
						json.dumps(
							{
								"ngay": ngay,
								"thu": sorted(thu, key=lambda t: t["subject"]),
								"trang_thai": frappe.get_all(
									"Employment Contract",
									filters={"contract_title": ["like", "HDLD job%"]},
									fields=["contract_title", "status"],
									order_by="contract_title",
								),
								"nhat_ky": sorted(
									frappe.get_all(
										"Contract Reminder Log",
										filters={"key": ["like", "EC::%"]},
										fields=["key", "reminder_type", "recipient_user", "end_date"],
										order_by="creation",
									),
									key=lambda r: r["key"],
								),
							},
							default=str,
							ensure_ascii=False,
						)
					)
				)
		finally:
			frappe.db.rollback(save_point="hdld_chuoi")
		return ket_qua

	def test_job_hang_ngay_nhu_script_goc(self):
		cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
		if not frappe.db.exists("Holiday List", "HDLD Nghỉ"):
			frappe.get_doc(
				{
					"doctype": "Holiday List",
					"holiday_list_name": "HDLD Nghỉ",
					"from_date": "2026-01-01",
					"to_date": "2027-12-31",
					"holidays": [{"holiday_date": "2026-12-14", "description": "Nghỉ bù"}],
				}
			).insert()
		frappe.db.set_value("Company", cong_ty, "default_holiday_list", "HDLD Nghỉ")
		frappe.db.delete("Has Role", {"role": hdld.VAI_TRO_NHAN_NHAC})
		nguoi_dung("hdld.hr1@example.com", "HR Một", hdld.VAI_TRO_NHAN_NHAC)
		nguoi_dung("hdld.hr2@example.com", "HR Hai", hdld.VAI_TRO_NHAN_NHAC)
		frappe.db.set_value(
			"User", nguoi_dung("hdld.nghi@example.com", "HR Nghỉ", hdld.VAI_TRO_NHAN_NHAC), "enabled", 0
		)
		# Hợp đồng của kịch bản; ngày lấy quanh tuần 07–15/12/2026 (thứ Bảy 12, Chủ nhật 13, nghỉ bù thứ Hai 14).
		for tieu_de, gia_tri in (
			("HDLD job 1 hết hạn 06/01 (nhắc 30 ngày)", dict(DA_KY, end_date="2027-01-06")),
			("HDLD job 2 hết hạn Chủ nhật 13/12", dict(DA_KY, end_date="2026-12-13")),
			("HDLD job 3 hết hạn 18/12 (nhắc 7 ngày)", dict(DA_KY, end_date="2026-12-18", reminder_days=10)),
			("HDLD job 4 chưa ký", {"end_date": "2026-12-08"}),
			("HDLD job 5 đã thanh lý", dict(DA_KY, end_date="2026-12-08", termination_date="2026-12-01")),
			(
				"HDLD job 6 phụ lục",
				dict(DA_KY, end_date="2026-12-08", document_kind="Phụ lục", parent_contract=self.goc),
			),
			("HDLD job 7 hết hạn 15/12", dict(DA_KY, end_date="2026-12-15")),
			# Mốc "còn 7 ngày" rơi đúng ngày nghỉ bù 14/12: phải được gửi dồn từ thứ Sáu 11/12.
			("HDLD job 8 hết hạn 21/12", dict(DA_KY, end_date="2026-12-21", reminder_days=45)),
		):
			with _dong_bang(datetime.datetime(2026, 11, 1))[0], _dong_bang(datetime.datetime(2026, 11, 1))[1]:
				self._hop_dong(self.nv, contract_title=tieu_de, **gia_tri).insert()
		ngay_chay = [
			"2026-12-07",
			"2026-12-08",
			"2026-12-11",
			"2026-12-12",
			"2026-12-14",
			"2026-12-15",
			"2026-12-16",
			"2026-12-18",
		]
		goc = self._chay_chuoi(lambda: chay_goc(HANG_NGAY), ngay_chay)
		moi = self._chay_chuoi(hdld.trang_thai_va_nhac_het_han, ngay_chay)
		for a, b in zip(goc, moi, strict=True):
			self.assertEqual(a, b, a["ngay"])
		# Chạy riêng ngày nghỉ bù khi thứ Sáu trước đó bị lỡ: ngày nghỉ không gửi gì.
		ngay_nghi = ["2026-12-14"]
		goc_nghi = self._chay_chuoi(lambda: chay_goc(HANG_NGAY), ngay_nghi)
		self.assertEqual(goc_nghi, self._chay_chuoi(hdld.trang_thai_va_nhac_het_han, ngay_nghi))
		self.assertEqual(goc_nghi[0]["thu"], [])
		so_thu = {k["ngay"]: len(k["thu"]) for k in moi}
		# Thứ Bảy và ngày nghỉ bù không gửi; thứ Sáu 11/12 gửi dồn cho cả cuối tuần và ngày nghỉ bù.
		self.assertEqual((so_thu["2026-12-12"], so_thu["2026-12-14"]), (0, 0))
		self.assertGreater(so_thu["2026-12-11"], 1)
		self.assertGreater(sum(so_thu.values()), 5)
		self.assertEqual(moi[0]["thu"][0]["recipients"], ["hdld.hr1@example.com", "hdld.hr2@example.com"])
		self.assertEqual(
			frappe.get_hooks("scheduler_events")["cron"]["5 7 * * *"],
			["miyano_erp.miyano_hr.hop_dong_lao_dong.trang_thai_va_nhac_het_han"],
		)
