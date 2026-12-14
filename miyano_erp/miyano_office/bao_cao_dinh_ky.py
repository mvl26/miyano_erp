# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# ruff: noqa: UP031 — giữ toán tử % như script gốc

"""Nhắc nộp báo cáo định kỳ về lao động và an toàn vệ sinh lao động — trước đây là Server Script
lịch "Nhắc báo cáo định kỳ - Lao động & ATVSLĐ" của site chính (08:00 thứ Hai – thứ Sáu).

Mỗi ngày làm việc, với từng báo cáo trong `DANH_MUC`:

- Lần 1: vào Ngày nhắc (= Hạn − số ngày nhắc trước, lùi về ngày làm việc) → tạo ToDo giao cho
  người phụ trách + email + thông báo trên ERP.
- Lần 2: khi còn 7 ngày tới Ngày nộp chậm nhất, nếu ToDo vẫn Open.
- Lần 3: khi còn 1 ngày tới Ngày nộp chậm nhất, nếu ToDo vẫn Open.

Trạng thái: ToDo Open = "Chưa làm"; đóng ToDo (Closed) = đã nộp → dừng nhắc. Ngày nghỉ: thứ Bảy,
Chủ nhật + Holiday List "VN Miyano <năm>". Lỡ một ngày chạy thì lần chạy sau gửi bù lần nhắc gần
nhất. Danh mục, người phụ trách và nội dung chép nguyên từ script gốc.
"""

import frappe

CC = []  # thêm email nếu muốn đồng gửi, vd ["yen.pt@miyano.com.vn"]
LAN = "lan.ptt@miyano.com.vn"
YEN = "yen.pt@miyano.com.vn"

# han: (ngày, tháng, cộng năm) — cộng năm = 1 khi nộp vào năm sau kỳ số liệu
# truoc_ngay: True = luật ghi "trước ngày X" -> ngày nộp chậm nhất = X − 1
DANH_MUC = [
	{
		"ma": "BC-LD-01",
		"ten": "Báo cáo tình hình thay đổi lao động – 6 tháng đầu năm",
		"han": (5, 6, 0),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Sở Nội vụ TP Hà Nội; thông báo cơ quan BHXH",
		"mau": "Mẫu số 01/PLI, Phụ lục I NĐ 145/2020",
		"cach_nop": "Cổng Dịch vụ công quốc gia (dichvucong.gov.vn)",
		"che_tai": "10–20 triệu đồng (tổ chức) – điểm c khoản 2 Điều 8 NĐ 12/2022",
		"can_cu": "Điều 12 BLLĐ 2019; Điều 4 NĐ 145/2020/NĐ-CP (sửa đổi bởi NĐ 35/2022/NĐ-CP)",
	},
	{
		"ma": "BC-LD-02",
		"ten": "Báo cáo tình hình thay đổi lao động – cả năm",
		"han": (5, 12, 0),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Sở Nội vụ TP Hà Nội; thông báo cơ quan BHXH",
		"mau": "Mẫu số 01/PLI, Phụ lục I NĐ 145/2020",
		"cach_nop": "Cổng Dịch vụ công quốc gia (dichvucong.gov.vn)",
		"che_tai": "10–20 triệu đồng (tổ chức) – điểm c khoản 2 Điều 8 NĐ 12/2022",
		"can_cu": "Điều 12 BLLĐ 2019; Điều 4 NĐ 145/2020/NĐ-CP (sửa đổi bởi NĐ 35/2022/NĐ-CP)",
	},
	{
		"ma": "BC-YT-01",
		"ten": "Báo cáo y tế lao động – 6 tháng đầu năm",
		"han": (5, 7, 0),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Trạm Y tế phường Bồ Đề",
		"mau": "Mẫu Phụ lục 8 TT 19/2016/TT-BYT",
		"cach_nop": "Nộp bản giấy / theo hướng dẫn của trạm y tế",
		"che_tai": "2–6 triệu đồng (tổ chức) – Điều 20 NĐ 12/2022",
		"can_cu": "Điều 10 Thông tư 19/2016/TT-BYT",
	},
	{
		"ma": "BC-YT-02",
		"ten": "Báo cáo y tế lao động – cả năm",
		"han": (10, 1, 1),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Trạm Y tế phường Bồ Đề (xác nhận lại đầu mối trước kỳ nộp)",
		"mau": "Mẫu Phụ lục 8 TT 19/2016/TT-BYT",
		"cach_nop": "Nộp bản giấy / theo hướng dẫn của trạm y tế",
		"che_tai": "2–6 triệu đồng (tổ chức) – Điều 20 NĐ 12/2022",
		"can_cu": "Điều 10 Thông tư 19/2016/TT-BYT",
	},
	{
		"ma": "BC-TN-01",
		"ten": "Báo cáo tổng hợp tình hình tai nạn lao động – 6 tháng đầu năm",
		"han": (5, 7, 0),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Sở Nội vụ TP Hà Nội",
		"mau": "Phụ lục XII NĐ 39/2016",
		"cach_nop": "Trực tiếp / bưu điện / fax / thư điện tử",
		"che_tai": "10–20 triệu đồng (tổ chức) – khoản 3 Điều 20 NĐ 12/2022",
		"can_cu": "Khoản 1 Điều 24 NĐ 39/2016/NĐ-CP",
	},
	{
		"ma": "BC-TN-02",
		"ten": "Báo cáo tổng hợp tình hình tai nạn lao động – cả năm",
		"han": (10, 1, 1),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Sở Nội vụ TP Hà Nội",
		"mau": "Phụ lục XII NĐ 39/2016",
		"cach_nop": "Trực tiếp / bưu điện / fax / thư điện tử",
		"che_tai": "10–20 triệu đồng (tổ chức) – khoản 3 Điều 20 NĐ 12/2022",
		"can_cu": "Khoản 1 Điều 24 NĐ 39/2016/NĐ-CP",
	},
	{
		"ma": "BC-AT-01",
		"ten": "Báo cáo công tác an toàn, vệ sinh lao động – cả năm",
		"han": (10, 1, 1),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Sở Nội vụ TP Hà Nội và Sở Y tế TP Hà Nội",
		"mau": "Phụ lục II TT 07/2016",
		"cach_nop": "Trực tiếp / bưu điện / thư điện tử",
		"che_tai": "2–6 triệu đồng (tổ chức) – khoản 2 Điều 20 NĐ 12/2022",
		"can_cu": "Khoản 2 Điều 10 Thông tư 07/2016/TT-BLĐTBXH",
	},
	{
		"ma": "BC-CB-01",
		"ten": "Công bố tình hình tai nạn lao động tại cơ sở – cả năm",
		"han": (15, 1, 1),
		"nhac_truoc": 15,
		"truoc_ngay": True,
		"nguoi": LAN,
		"co_quan": "Nội bộ: niêm yết tại trụ sở, công bố tại hội nghị NLĐ, đăng website (nếu có)",
		"mau": "Không có mẫu; nội dung theo khoản 6 Điều 4 TT 13/2020",
		"cach_nop": "Niêm yết nội bộ, không nộp cơ quan",
		"che_tai": "Không quy định mức phạt riêng",
		"can_cu": "Điểm a khoản 1 Điều 4 Thông tư 13/2020/TT-BLĐTBXH",
	},
	# Việc một lần (không lặp): chỉ chạy cho đúng năm "nam"
	{
		"ma": "VL-GPLĐ-HIROSHI",
		"ten": "Review vị trí việc làm và thủ tục xin giấy phép lao động cho Hiroshi",
		"han": (31, 1, 0),
		"nam": 2027,
		"nhac_truoc": 30,
		"truoc_ngay": False,
		"nguoi": YEN,
		"co_quan": "—",
		"mau": "—",
		"cach_nop": "—",
		"che_tai": "—",
		"can_cu": "—",
	},
]


def nhac_bao_cao_dinh_ky():
	URL = frappe.utils.get_url()
	today = frappe.utils.getdate()
	add_days = frappe.utils.add_days
	getdate = frappe.utils.getdate

	def dmy(d):
		return frappe.utils.formatdate(d, "dd/MM/yyyy")

	# ---- Ngày nghỉ lễ từ Holiday List "VN Miyano <năm>" -------------------------
	holidays = {}
	for h in frappe.get_all(
		"Holiday",
		filters={"parent": ["like", "VN Miyano%"]},
		fields=["holiday_date"],
		parent_doctype="Holiday List",
		limit_page_length=0,
	):
		holidays[str(h.holiday_date)] = 1

	def is_off(d):
		return d.weekday() >= 5 or str(d) in holidays

	def lui_ngay_lam_viec(d):
		d = getdate(d)
		while is_off(d):
			d = add_days(d, -1)
		return getdate(d)

	def esc(s):
		return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

	# ---- Tính các kỳ đang trong cửa sổ nhắc -----------------------------------
	for bc in DANH_MUC:
		ngay, thang, cong_nam = bc["han"]
		if bc.get("nam"):
			ky_list = [bc["nam"] - cong_nam]
		else:
			ky_list = [today.year - 1, today.year]

		for ky in ky_list:
			han = getdate("%d-%02d-%02d" % (ky + cong_nam, thang, ngay))
			cham_nhat = lui_ngay_lam_viec(add_days(han, -1) if bc["truoc_ngay"] else han)
			ngay_nhac = lui_ngay_lam_viec(add_days(han, -bc["nhac_truoc"]))
			if today < ngay_nhac or today > cham_nhat:
				continue

			moc = [
				("lan1", ngay_nhac),
				("lan2", lui_ngay_lam_viec(add_days(cham_nhat, -7))),
				("lan3", lui_ngay_lam_viec(add_days(cham_nhat, -1))),
			]
			# lần nhắc gần nhất đã tới hạn (để gửi bù nếu bỏ lỡ ngày chạy)
			lan = None
			for m in moc:
				if m[1] <= today and m[1] >= ngay_nhac:
					lan = m[0]

			key = "[" + bc["ma"] + "/" + str(ky) + "]"
			tieu_de = bc["ten"] + " – kỳ " + str(ky)

			todo_name = frappe.db.get_value(
				"ToDo", {"description": ["like", "%" + key + "%"], "allocated_to": bc["nguoi"]}, "name"
			)
			if todo_name:
				if frappe.db.get_value("ToDo", todo_name, "status") != "Open":
					continue  # đã đóng/huỷ -> đã làm, không nhắc nữa
			else:
				todo = frappe.get_doc(
					{
						"doctype": "ToDo",
						"allocated_to": bc["nguoi"],
						"assigned_by": "Administrator",
						"priority": "High",
						"date": cham_nhat,
						"description": "<p><b>"
						+ esc(tieu_de)
						+ "</b> "
						+ key
						+ "</p>"
						+ "<p>Hạn theo quy định: "
						+ dmy(han)
						+ " | Nộp chậm nhất: "
						+ dmy(cham_nhat)
						+ "</p>"
						+ "<p>Nơi nhận: "
						+ esc(bc["co_quan"])
						+ "<br>Mẫu biểu: "
						+ esc(bc["mau"])
						+ "<br>Cách nộp: "
						+ esc(bc["cach_nop"])
						+ "</p>"
						+ "<p>Nộp xong: bấm <b>Close</b> ToDo này để dừng nhắc.</p>",
					}
				).insert(ignore_permissions=True)
				todo_name = todo.name

			if frappe.db.exists(
				"Comment",
				{
					"reference_doctype": "ToDo",
					"reference_name": todo_name,
					"content": ["like", "%[nhac:" + lan + "]%"],
				},
			):
				continue  # lần nhắc này đã gửi rồi

			con_lai = frappe.utils.date_diff(cham_nhat, today)
			link = URL + "/app/todo/" + todo_name
			nhan = {"lan1": "Nhắc việc", "lan2": "Nhắc lại lần 2", "lan3": "KHẨN – nhắc lần cuối"}[lan]
			subject = (
				"["
				+ nhan
				+ "] "
				+ tieu_de
				+ " – nộp chậm nhất "
				+ dmy(cham_nhat)
				+ " (còn "
				+ str(con_lai)
				+ " ngày)"
			)

			td = "<td style='border:1px solid #ccc;padding:4px 8px'>"

			def row(k, v):
				return "<tr>" + td + "<b>" + k + "</b></td>" + td + esc(v) + "</td></tr>"

			html = "<p>Kính gửi anh/chị,</p><p>Hệ thống ERP nhắc việc nộp báo cáo định kỳ sau:</p>"
			html += "<table style='border-collapse:collapse;font-size:13px'>"
			html += row("Báo cáo", tieu_de) + row("Mã", bc["ma"])
			html += row("Hạn theo quy định", dmy(han) + (" (nộp trước ngày này)" if bc["truoc_ngay"] else ""))
			html += row("Ngày nộp chậm nhất", dmy(cham_nhat) + " – còn " + str(con_lai) + " ngày")
			html += (
				row("Nơi nhận", bc["co_quan"]) + row("Mẫu biểu", bc["mau"]) + row("Cách nộp", bc["cach_nop"])
			)
			html += row("Chế tài nếu vi phạm", bc["che_tai"]) + row("Căn cứ", bc["can_cu"])
			html += "</table>"
			html += (
				"<p>Việc trên ERP: <a href='"
				+ link
				+ "'>"
				+ todo_name
				+ "</a>. Nộp xong vui lòng bấm <b>Close</b> để hệ thống dừng nhắc.</p>"
			)
			html += "<p style='color:#888'>Email tự động từ ERP Miyano. Nhắc lần 1 trước hạn, nhắc lại khi còn 7 ngày và 1 ngày nếu việc chưa đóng. Thông tin tham khảo, đối chiếu văn bản gốc trước khi nộp.</p>"

			frappe.sendmail(
				recipients=[bc["nguoi"]],
				cc=CC,
				subject=subject,
				message=html,
				reference_doctype="ToDo",
				reference_name=todo_name,
			)
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": bc["nguoi"],
					"from_user": "Administrator",
					"type": "Alert",
					"subject": subject,
					"email_content": html,
					"document_type": "ToDo",
					"document_name": todo_name,
				}
			).insert(ignore_permissions=True)
			frappe.get_doc("ToDo", todo_name).add_comment(
				"Info", "Đã gửi " + nhan + " ngày " + dmy(today) + " [nhac:" + lan + "]"
			)
