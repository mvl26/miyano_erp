# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""`lead.truoc_khi_tao` phải cho kết quả GIỐNG HỆT Server Script gốc của site chính
(`goc/server_scripts.json`): cùng một Lead đưa qua script gốc (chạy trong sandbox của Frappe) và
qua hàm của module, rồi so mọi trường mà script đụng tới.

Script gốc viết cho erpnext v15 (đọc, ghi `Lead.campaign_name`). erpnext v16 bỏ trường đó nên script
gốc không chạy được: trên v16 bài so với script gốc bỏ qua, các bài `test_v16_*` kiểm phần chiến
dịch đi qua UTM Campaign gương."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.safe_exec import safe_exec

from miyano_erp.miyano_crm import lead, setup
from miyano_erp.miyano_crm.patches.v1_0 import tat_script_cu

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")
TRUONG = (
	"campaign_name",
	"custom_channel",
	"custom_utm_campaign",
	"mobile_no",
	"custom_possible_duplicate",
	"custom_lead_score",
)
# Mỗi dòng là một Lead sắp tạo; tên dòng nói tình huống.
TINH_HUONG = {
	"UTM khớp chiến dịch có kênh": {"custom_utm_campaign": "  TET-2027 ", "custom_utm_source": "google"},
	"UTM khớp chiến dịch đa kênh, nguồn fb": {"custom_utm_campaign": "DA-KENH", "custom_utm_source": "fb"},
	"UTM không khớp chiến dịch nào": {"custom_utm_campaign": "khong-co", "custom_utm_source": "Zalo OA"},
	"nguồn lạ thì là Website": {"custom_utm_source": "bao-dien-tu"},
	"nguồn instagram": {"custom_utm_source": "Instagram"},
	"đã chọn kênh thì giữ": {"custom_channel": "Email", "custom_utm_source": "facebook ads"},
	"chọn chiến dịch tay, lấy kênh của chiến dịch": {"campaign_name": "CRM Tết 2027"},
	"chọn chiến dịch đa kênh: không có kênh": {"campaign_name": "CRM Đa kênh"},
	"số +84": {"mobile_no": "+84 912-345.678"},
	"số 84 đủ 11 chữ số": {"mobile_no": "84912345678"},
	"số 84 không đủ 11 chữ số": {"mobile_no": "8491234567"},
	"số có chữ": {"mobile_no": "0912 345 678 (Zalo)"},
	"trùng số điện thoại": {"mobile_no": "+84 988 000 111"},
	"trùng email": {"email_id": "crm.trung@example.com"},
	"trùng cả hai: ưu tiên số điện thoại": {"mobile_no": "0988000111", "email_id": "crm.trung2@example.com"},
	"điểm: giám đốc phòng khám có nhu cầu qua Facebook": {
		"custom_buying_role": "Ban Giám đốc",
		"custom_segment_spd": "Phòng khám / PKĐK",
		"custom_message": "Cần báo giá",
		"custom_utm_source": "facebook",
	},
	"điểm: người sử dụng ở bệnh viện": {
		"custom_buying_role": "Người sử dụng",
		"custom_segment_spd": "Bệnh viện",
	},
	"điểm: phân khúc khác, kênh hội thảo": {
		"custom_buying_role": "Phòng TCKT",
		"custom_segment_spd": "Khác",
		"custom_channel": "Hội nghị - Hội thảo",
	},
	"đã có điểm thì giữ": {"custom_lead_score": 77, "custom_buying_role": "Ban Giám đốc"},
	"không có gì": {},
}


def _co_campaign_name():
	return frappe.get_meta("Lead").has_field("campaign_name")


def _guong(campaign):
	return frappe.db.get_value("UTM Campaign", {"crm_campaign": campaign}, "name")


def _script_goc():
	with open(GOC, encoding="utf-8") as f:
		return json.load(f)[0]


class TestLead(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for ten, utm, kenh in (
			("CRM Tết 2027", "tet-2027", "Zalo"),
			("CRM Đa kênh", "da-kenh", "Đa kênh"),
		):
			if not frappe.db.exists("Campaign", ten):
				frappe.get_doc(
					{
						"doctype": "Campaign",
						"campaign_name": ten,
						"custom_utm_campaign": utm,
						"custom_channel": kenh,
					}
				).insert()
		cls.trung = {}
		for ten, so, email in (
			("CRM Trùng số", "0988000111", None),
			("CRM Trùng email", None, "crm.trung@example.com"),
			("CRM Trùng email 2", None, "crm.trung2@example.com"),
		):
			d = frappe.get_doc({"doctype": "Lead", "first_name": ten, "mobile_no": so, "email_id": email})
			d.insert()
			cls.trung[d.name] = ten

	def _lead(self, gia_tri):
		d = frappe.get_doc({"doctype": "Lead", "first_name": "CRM Lead thử", **gia_tri})
		# ERPNext gắn Contact sắp tạo vào Lead; script chuẩn hoá số điện thoại trên cả Contact.
		d.contact_doc = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "CRM Lead thử",
				"mobile_no": gia_tri.get("mobile_no"),
				"phone": gia_tri.get("mobile_no"),
				"phone_nos": [{"phone": gia_tri.get("mobile_no"), "is_primary_mobile_no": 1}]
				if gia_tri.get("mobile_no")
				else [],
			}
		)
		return d

	def _ket_qua(self, d):
		kq = {k: d.get(k) for k in TRUONG}
		kq["contact"] = [
			d.contact_doc.mobile_no,
			d.contact_doc.phone,
			[r.phone for r in d.contact_doc.phone_nos],
		]
		return kq

	def test_moi_tinh_huong_nhu_script_goc(self):
		if not _co_campaign_name():
			self.skipTest("erpnext v16 bỏ Lead.campaign_name: script gốc không chạy được")
		script = _script_goc()["script"]
		khac_nhau = set()
		for ten, gia_tri in TINH_HUONG.items():
			goc, moi = self._lead(gia_tri), self._lead(gia_tri)
			with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
				safe_exec(script, None, {"doc": goc})
			lead.truoc_khi_tao(moi)
			self.assertEqual(self._ket_qua(goc), self._ket_qua(moi), ten)
			khac_nhau.add(json.dumps(self._ket_qua(moi), ensure_ascii=False, sort_keys=True))
		# Các tình huống phải thật sự cho ra nhiều kết quả khác nhau, không phải một kết quả lặp lại.
		self.assertGreater(len(khac_nhau), 12)

	def test_vai_ket_qua_cu_the(self):
		d = self._lead(TINH_HUONG["UTM khớp chiến dịch có kênh"])
		lead.truoc_khi_tao(d)
		self.assertEqual(
			(d.custom_utm_campaign, lead._chien_dich_cua(d), d.custom_channel),
			("tet-2027", "CRM Tết 2027", "Zalo"),
		)
		d = self._lead(TINH_HUONG["số +84"])
		lead.truoc_khi_tao(d)
		self.assertEqual((d.mobile_no, d.contact_doc.phone_nos[0].phone), ("0912345678", "0912345678"))
		d = self._lead(TINH_HUONG["điểm: giám đốc phòng khám có nhu cầu qua Facebook"])
		lead.truoc_khi_tao(d)
		self.assertEqual(d.custom_lead_score, 70)
		d = self._lead(TINH_HUONG["trùng số điện thoại"])
		lead.truoc_khi_tao(d)
		self.assertEqual(self.trung[d.custom_possible_duplicate], "CRM Trùng số")

	def test_v16_utm_khop_chien_dich_thi_gan_utm_campaign_guong(self):
		if _co_campaign_name():
			self.skipTest("erpnext v15: chiến dịch ghi vào Lead.campaign_name")
		d = self._lead(TINH_HUONG["UTM khớp chiến dịch có kênh"])
		lead.truoc_khi_tao(d)
		self.assertTrue(_guong("CRM Tết 2027"))
		self.assertEqual((d.utm_campaign, d.custom_channel), (_guong("CRM Tết 2027"), "Zalo"))
		d = self._lead(TINH_HUONG["UTM không khớp chiến dịch nào"])
		lead.truoc_khi_tao(d)
		self.assertEqual((d.get("utm_campaign"), d.custom_channel), (None, "Zalo"))

	def test_v16_chon_chien_dich_tay_lay_kenh_cua_chien_dich(self):
		if _co_campaign_name():
			self.skipTest("erpnext v15: có trong test_moi_tinh_huong_nhu_script_goc")
		d = self._lead({"utm_campaign": _guong("CRM Tết 2027")})
		lead.truoc_khi_tao(d)
		self.assertEqual(d.custom_channel, "Zalo")
		d = self._lead({"utm_campaign": _guong("CRM Đa kênh")})
		lead.truoc_khi_tao(d)
		self.assertFalse(d.custom_channel)

	def test_nhom_marketing_dung_sau_o_chien_dich(self):
		neo = frappe.get_meta("Lead").get_field("custom_sec_mkt").insert_after
		self.assertEqual(neo, "campaign_name" if _co_campaign_name() else "utm_content")

	def test_noi_vao_luc_tao_lead(self):
		self.assertEqual(
			frappe.get_hooks("doc_events")["Lead"]["before_insert"],
			["miyano_erp.miyano_crm.lead.truoc_khi_tao"],
		)
		self.assertEqual(_script_goc()["doctype_event"], "Before Insert")
		d = frappe.get_doc(
			{
				"doctype": "Lead",
				"first_name": "CRM Lead qua hook",
				"custom_utm_source": "google",
				"mobile_no": "+84977111222",
			}
		).insert()
		self.assertEqual((d.custom_channel, d.custom_lead_score, d.mobile_no), ("Google", 10, "0977111222"))

	def test_truong_nhu_site_chinh_va_chay_lai_khong_tao_them(self):
		for doctype, fields in setup._du_lieu()["custom_fields"].items():
			meta = frappe.get_meta(doctype)
			for f in fields:
				df = meta.get_field(f["fieldname"])
				self.assertTrue(df, f"{doctype}.{f['fieldname']}")
				for prop, gia_tri in f.items():
					if prop != "insert_after":
						self.assertEqual(
							str(df.get(prop)), str(gia_tri), f"{doctype}.{f['fieldname']}.{prop}"
						)
		truoc = frappe.db.count("Custom Field")
		setup.dam_bao_cau_truc()
		self.assertEqual(frappe.db.count("Custom Field"), truoc)

	def test_patch_tat_script_cu(self):
		ten = _script_goc()["name"]
		self.assertEqual(tat_script_cu.SERVER_SCRIPTS, (ten,))
		if not frappe.db.exists("Server Script", ten):
			frappe.get_doc(
				{
					"doctype": "Server Script",
					"name": ten,
					"script_type": "DocType Event",
					"reference_doctype": "ToDo",
					"doctype_event": "Before Insert",
					"script": "pass",
				}
			).insert()
		frappe.db.set_value("Server Script", ten, "disabled", 0)
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1)
