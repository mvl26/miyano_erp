# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lead mới: gắn chiến dịch theo UTM, suy ra kênh, chuẩn hoá số điện thoại, đánh dấu khả năng
trùng và chấm điểm — trước đây là Server Script "CRM - Lead: gắn chiến dịch, chống trùng, chấm
điểm" (Lead, Before Insert) của site chính. Logic chép nguyên từ script gốc."""

import frappe

DIEM_VAI_TRO = {
	"Ban Giám đốc": 30,
	"Chủ DN / Giám đốc tổng thầu": 30,
	"Phòng Vật tư - TTB": 25,
	"Phòng TCKT": 15,
	"Trưởng khoa / phòng": 15,
	"Người sử dụng": 5,
}


def truoc_khi_tao(doc, method=None):
	utm_c = (doc.custom_utm_campaign or "").strip().lower()
	if utm_c:
		doc.custom_utm_campaign = utm_c
		c = frappe.db.get_value(
			"Campaign", {"custom_utm_campaign": utm_c}, ["name", "custom_channel"], as_dict=True
		)
		if c:
			doc.campaign_name = c.name
			if not doc.custom_channel and c.custom_channel and c.custom_channel != "Đa kênh":
				doc.custom_channel = c.custom_channel

	if not doc.custom_channel and doc.custom_utm_source:
		s = doc.custom_utm_source.lower()
		if "facebook" in s or s in ("fb", "ig", "instagram", "meta"):
			doc.custom_channel = "Facebook"
		elif "google" in s:
			doc.custom_channel = "Google"
		elif "zalo" in s:
			doc.custom_channel = "Zalo"
		else:
			doc.custom_channel = "Website"

	if doc.campaign_name and not doc.custom_channel:
		camp_ch = frappe.db.get_value("Campaign", doc.campaign_name, "custom_channel")
		if camp_ch and camp_ch != "Đa kênh":
			doc.custom_channel = camp_ch

	if doc.mobile_no:
		p = "".join([x for x in doc.mobile_no if x.isdigit() or x == "+"])
		if p.startswith("+84"):
			p = "0" + p[3:]
		elif p.startswith("84") and len(p) == 11:
			p = "0" + p[2:]
		doc.mobile_no = p
		# ERPNext tự tạo Contact kèm Lead; Contact sẽ ghi ngược SĐT vào Lead nên phải chuẩn hóa cả Contact
		cd = doc.get("contact_doc")
		if cd:
			for row in cd.get("phone_nos") or []:
				row.phone = p
			cd.mobile_no = p
			cd.phone = p

	dup = None
	if doc.mobile_no:
		dup = frappe.db.get_value("Lead", {"mobile_no": doc.mobile_no}, "name")
	if not dup and doc.email_id:
		dup = frappe.db.get_value("Lead", {"email_id": doc.email_id}, "name")
	if dup:
		doc.custom_possible_duplicate = dup

	if not doc.custom_lead_score:
		score = 0
		score += DIEM_VAI_TRO.get(doc.custom_buying_role or "", 0)
		if doc.custom_segment_spd in ("Phòng khám / PKĐK", "Tổng thầu VTYT"):
			score += 20
		elif doc.custom_segment_spd == "Bệnh viện":
			score += 15
		if doc.custom_message:
			score += 10
		if doc.custom_channel in ("Facebook", "Google", "Zalo", "Website"):
			score += 10
		doc.custom_lead_score = score
