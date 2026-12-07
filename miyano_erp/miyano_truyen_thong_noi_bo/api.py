# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""API của trang Mạng nội bộ (/mang-noi-bo).

Trên site gốc đây là Server Script kiểu API "Mạng nội bộ - API", gọi ở `/api/method/mnb_api`
(trang web POST `action` cùng tham số). Trang vẫn gọi đúng đường dẫn đó: hooks.py ánh xạ tên
`mnb_api` sang hàm dưới đây (`override_whitelisted_methods`).

Thân hàm là thân script gốc, NGUYÊN VĂN (không cải tiến, không sửa lỗi; cả chú thích "không dùng def
do giới hạn Server Script"). Chỉ thêm hai chỗ để chạy ngoài sandbox mà vẫn y như script:

- `import json` (sandbox có sẵn `json.loads` / `json.dumps`);
- chặn khách như Frappe chặn Server Script API có `allow_guest = 0`: ném `PermissionError` trơn
  TRƯỚC khi chạy thân script (`execute_api_server_script`). Hàm khai `allow_guest=True` chỉ để
  Frappe không chặn trước bằng một thông báo khác: trang web đọc thông báo lỗi 403 để quyết định
  có chuyển sang trang đăng nhập hay không.
"""

import json

import frappe
import frappe.utils


@frappe.whitelist(allow_guest=True)
def mnb_api(**kwargs):
	if frappe.session.user == "Guest":
		raise frappe.PermissionError

	# Mạng nội bộ Miyano - API (Server Script, API method: mnb_api)
	# Gọi: frappe.call('mnb_api', {action: '...', ...})
	fd = frappe.form_dict
	action = fd.get("action") or ""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw("Vui lòng đăng nhập để dùng Mạng nội bộ.")

	roles = frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role")
	if user == "Administrator":
		roles.append("System Manager")
	is_admin = ("System Manager" in roles) or ("HR Manager" in roles)
	today = frappe.utils.nowdate()
	now = frappe.utils.now_datetime()
	PAGE = "/mang-noi-bo"
	CATS = [
		"Thảo luận",
		"Tin công ty",
		"Khen ngợi",
		"Hỏi đáp",
		"Sự kiện",
		"Chia sẻ kiến thức",
		"Thăm dò ý kiến",
	]
	REACTS = ["like", "love", "haha", "wow", "sad", "clap"]

	me_emp = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if not me_emp and not is_admin:
		frappe.throw(
			"Tài khoản của bạn chưa gắn với hồ sơ nhân viên đang làm việc nên chưa dùng được Mạng nội bộ. Vui lòng liên hệ phòng HCNS."
		)

	# ---------- danh bạ người dùng ----------
	people_all = {}
	for u in frappe.get_all("User", fields=["name", "full_name", "user_image", "enabled"]):
		people_all[u.name] = {
			"user": u.name,
			"name": u.full_name or u.name,
			"image": u.user_image or "",
			"department": "",
			"designation": "",
			"employee": "",
		}

	directory = []
	emps = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=[
			"name",
			"employee_name",
			"user_id",
			"department",
			"designation",
			"branch",
			"image",
			"cell_number",
			"company_email",
			"date_of_birth",
			"date_of_joining",
			"gender",
		],
		order_by="employee_name asc",
	)
	for e in emps:
		nm = " ".join((e.employee_name or "").split())
		if nm.isupper():
			nm = nm.title()
		dept = e.department or ""
		if dept.endswith(" - M"):
			dept = dept[:-4]
		img = e.image or ""
		if not img and e.user_id and people_all.get(e.user_id):
			img = people_all[e.user_id]["image"]
		p = {
			"user": e.user_id or "",
			"employee": e.name,
			"name": nm,
			"image": img,
			"department": dept,
			"designation": e.designation or "",
			"branch": e.branch or "",
			"phone": e.cell_number or "",
			"email": e.company_email or e.user_id or "",
			"dob_md": (str(e.date_of_birth)[5:10] if e.date_of_birth else ""),
			"joined": (str(e.date_of_joining) if e.date_of_joining else ""),
		}
		directory.append(p)
		if e.user_id:
			people_all[e.user_id] = p

	res = None

	# ---------- helpers dùng lại (không dùng def do giới hạn Server Script) ----------
	if action in ("feed", "post"):
		start = frappe.utils.cint(fd.get("start"))
		limit = frappe.utils.cint(fd.get("limit")) or 15
		filters = {}
		or_filters = None
		order_by = "pinned desc, creation desc"
		if action == "post":
			filters["name"] = fd.get("name")
			start = 0
			limit = 1
		cat = fd.get("category")
		if cat:
			filters["category"] = cat
		if fd.get("author"):
			filters["owner"] = fd.get("author")
			order_by = "creation desc"
		q = (fd.get("q") or "").strip()
		if q:
			or_filters = [
				["content", "like", "%" + q + "%"],
				["tom_tat", "like", "%" + q + "%"],
				["category", "like", "%" + q + "%"],
			]
			order_by = "creation desc"
		if frappe.utils.cint(fd.get("saved")):
			bm = frappe.get_all("Intranet Bookmark", filters={"owner": user}, pluck="post")
			filters["name"] = ["in", bm or ["__none__"]]
			order_by = "creation desc"
		if frappe.utils.cint(fd.get("events")):
			filters["category"] = "Sự kiện"
			order_by = "event_start desc"
		rows = frappe.get_all(
			"Intranet Post",
			filters=filters,
			or_filters=or_filters,
			fields=[
				"name",
				"owner",
				"creation",
				"category",
				"pinned",
				"content",
				"kudos_to",
				"kudos_badge",
				"event_start",
				"event_location",
				"poll_options",
				"poll_multi",
				"edited_on",
			],
			order_by=order_by,
			start=start,
			page_length=limit + 1,
		)
		has_more = len(rows) > limit
		rows = rows[:limit]
		names = []
		for r in rows:
			names.append(r.name)
		reacts = []
		comments = []
		votes = []
		files = []
		mybm = []
		if names:
			reacts = frappe.get_all(
				"Intranet Reaction",
				filters={"post": ["in", names]},
				fields=["post", "reaction", "owner"],
				order_by="creation asc",
			)
			comments = frappe.get_all(
				"Comment",
				filters={
					"reference_doctype": "Intranet Post",
					"reference_name": ["in", names],
					"comment_type": "Comment",
				},
				fields=["name", "reference_name", "owner", "content", "creation"],
				order_by="creation asc",
			)
			votes = frappe.get_all(
				"Intranet Poll Vote",
				filters={"post": ["in", names]},
				fields=["post", "option_index", "owner"],
			)
			files = frappe.get_all(
				"File",
				filters={"attached_to_doctype": "Intranet Post", "attached_to_name": ["in", names]},
				fields=["name", "file_url", "file_name", "file_size", "attached_to_name"],
				order_by="creation asc",
			)
			mybm = frappe.get_all(
				"Intranet Bookmark", filters={"owner": user, "post": ["in", names]}, pluck="post"
			)
		out = []
		for r in rows:
			a = people_all.get(r.owner) or {"user": r.owner, "name": r.owner, "image": ""}
			rs = {}
			mine = ""
			who = []
			for x in reacts:
				if x.post == r.name:
					rs[x.reaction] = (rs.get(x.reaction) or 0) + 1
					if x.owner == user:
						mine = x.reaction
					who.append((people_all.get(x.owner) or {"name": x.owner})["name"])
			cs = []
			for c in comments:
				if c.reference_name == r.name:
					ca = people_all.get(c.owner) or {"user": c.owner, "name": c.owner, "image": ""}
					cs.append(
						{
							"name": c.name,
							"owner": c.owner,
							"author": ca["name"],
							"image": ca.get("image") or "",
							"content": c.content,
							"creation": c.creation,
							"can_delete": (c.owner == user or is_admin),
						}
					)
			fl = []
			for f in files:
				if f.attached_to_name == r.name:
					fl.append(
						{"name": f.name, "url": f.file_url, "file_name": f.file_name, "size": f.file_size}
					)
			poll = None
			if r.poll_options:
				opts = []
				for line in (r.poll_options or "").split("\n"):
					if line.strip():
						opts.append(line.strip())
				counts = []
				for i in range(len(opts)):  # noqa: B007 (nguyên văn script gốc)
					counts.append(0)
				myv = []
				voters = {}
				for v in votes:
					if v.post == r.name and v.option_index is not None and v.option_index < len(opts):
						counts[v.option_index] = counts[v.option_index] + 1
						voters[v.owner] = 1
						if v.owner == user:
							myv.append(v.option_index)
				poll = {
					"options": opts,
					"counts": counts,
					"mine": myv,
					"voters": len(voters),
					"multi": r.poll_multi,
				}
			kud = []
			if r.kudos_to:
				for ku in json.loads(r.kudos_to) or []:
					kp = people_all.get(ku) or {"user": ku, "name": ku, "image": ""}
					kud.append({"user": ku, "name": kp["name"], "image": kp.get("image") or ""})
			out.append(
				{
					"name": r.name,
					"owner": r.owner,
					"author": a["name"],
					"author_image": a.get("image") or "",
					"author_title": " · ".join(
						[s for s in [a.get("designation") or "", a.get("department") or ""] if s]
					),
					"creation": r.creation,
					"edited_on": r.edited_on,
					"category": r.category,
					"pinned": r.pinned,
					"content": r.content,
					"kudos": kud,
					"kudos_badge": r.kudos_badge or "",
					"event_start": r.event_start,
					"event_location": r.event_location or "",
					"poll": poll,
					"reactions": rs,
					"my_reaction": mine,
					"reactors": who[:12],
					"comments": cs,
					"files": fl,
					"saved": (r.name in mybm),
					"can_edit": (r.owner == user or is_admin),
					"can_pin": is_admin,
				}
			)
		res = {"posts": out, "has_more": has_more}

	elif action == "boot":
		# sinh nhật 30 ngày tới
		yr = frappe.utils.getdate(today).year
		bdays = []
		joiners = []
		for p in directory:
			if p["dob_md"]:
				d = None
				try:
					d = frappe.utils.getdate(str(yr) + "-" + p["dob_md"])
				except Exception:
					d = None
				if d:
					diff = frappe.utils.date_diff(d, today)
					if diff < 0:
						try:
							d = frappe.utils.getdate(str(yr + 1) + "-" + p["dob_md"])
							diff = frappe.utils.date_diff(d, today)
						except Exception:
							diff = 999
					if diff <= 30:
						bdays.append(
							{
								"user": p["user"],
								"name": p["name"],
								"image": p["image"],
								"department": p["department"],
								"date": str(d),
								"days": diff,
							}
						)
			if p["joined"]:
				jd = frappe.utils.date_diff(today, p["joined"])
				if jd >= 0 and jd <= 60:
					joiners.append(
						{
							"user": p["user"],
							"name": p["name"],
							"image": p["image"],
							"department": p["department"],
							"designation": p["designation"],
							"joined": p["joined"],
							"days": jd,
						}
					)
		bdays = sorted(bdays, key=lambda x: x["days"])
		joiners = sorted(joiners, key=lambda x: x["days"])
		leaves = []
		for la in frappe.get_all(
			"Leave Application",
			filters={
				"docstatus": 1,
				"status": "Approved",
				"from_date": ["<=", today],
				"to_date": [">=", today],
			},
			fields=["employee", "employee_name", "from_date", "to_date", "half_day"],
		):
			leaves.append(
				{
					"name": " ".join((la.employee_name or "").split()),
					"to_date": la.to_date,
					"half_day": la.half_day,
				}
			)
		hl = frappe.db.get_value(
			"Company",
			frappe.db.get_single_value("Global Defaults", "default_company") or "Miyano",
			"default_holiday_list",
		)
		holidays = []
		if hl:
			for h in frappe.get_all(
				"Holiday",
				filters={"parent": hl, "holiday_date": [">=", today], "weekly_off": 0},
				fields=["holiday_date", "description"],
				order_by="holiday_date asc",
				page_length=6,
			):
				holidays.append(
					{"date": h.holiday_date, "description": frappe.utils.strip_html(h.description or "")}
				)
		events = frappe.get_all(
			"Intranet Post",
			filters={"category": "Sự kiện", "event_start": [">=", frappe.utils.add_days(now, -1)]},
			fields=["name", "tom_tat", "event_start", "event_location"],
			order_by="event_start asc",
			page_length=5,
		)
		# thông báo chính thức
		anns = []
		mine_ann = frappe.get_all(
			"Internal Announcement Recipient",
			filters={"parenttype": "Internal Announcement", "user": user},
			pluck="parent",
		)
		for an in frappe.get_all(
			"Internal Announcement",
			filters={"docstatus": 1},
			fields=["name", "tieu_de", "loai_thong_bao", "ngay_ban_hanh", "pham_vi"],
			order_by="ngay_ban_hanh desc, creation desc",
			page_length=30,
		):
			if an.pham_vi == "Toàn công ty" or an.name in mine_ann or is_admin:
				anns.append(
					{
						"name": an.name,
						"title": an.tieu_de,
						"type": an.loai_thong_bao,
						"date": an.ngay_ban_hanh,
					}
				)
		unread = frappe.db.count(
			"Notification Log", {"for_user": user, "read": 0, "document_type": "Intranet Post"}
		)
		month_start = frappe.utils.get_first_day(today)
		stats = {
			"posts_month": frappe.db.count("Intranet Post", {"creation": [">=", month_start]}),
			"people": len(directory),
		}
		me = people_all.get(user) or {"user": user, "name": user, "image": ""}
		res = {
			"me": me,
			"is_admin": is_admin,
			"people": directory,
			"categories": CATS,
			"birthdays": bdays,
			"joiners": joiners,
			"on_leave": leaves,
			"holidays": holidays,
			"events": events,
			"announcements": anns[:20],
			"unread": unread,
			"stats": stats,
			"server_time": now,
		}

	elif action in ("post_create", "post_update"):
		content = fd.get("content") or ""
		plain = frappe.utils.strip_html(content).strip()
		cat = fd.get("category") or "Thảo luận"
		if cat not in CATS:
			cat = "Thảo luận"
		if cat == "Tin công ty" and not is_admin:
			frappe.throw("Chỉ quản trị viên (Ban lãnh đạo/HCNS) mới đăng được mục Tin công ty.")
		files_new = json.loads(fd.get("files") or "[]") or []
		poll_options = (fd.get("poll_options") or "").strip()
		if cat == "Thăm dò ý kiến":
			cnt = 0
			for line in poll_options.split("\n"):
				if line.strip():
					cnt = cnt + 1
			if cnt < 2:
				frappe.throw("Thăm dò ý kiến cần ít nhất 2 lựa chọn.")
		else:
			poll_options = ""
		if not plain and not files_new and not poll_options and action == "post_create":
			frappe.throw("Bài đăng chưa có nội dung.")
		kudos = json.loads(fd.get("kudos_to") or "[]") or []
		mentions = json.loads(fd.get("mentions") or "[]") or []
		if cat == "Khen ngợi" and not kudos:
			frappe.throw("Hãy chọn ít nhất một đồng nghiệp để khen ngợi.")
		if cat != "Khen ngợi":
			kudos = []
		vals = {
			"category": cat,
			"content": content,
			"tom_tat": (plain[:170] or ("[Ảnh/Tệp]" if files_new else cat)),
			"kudos_to": json.dumps(kudos) if kudos else "",
			"kudos_badge": (fd.get("kudos_badge") or "") if kudos else "",
			"event_start": (fd.get("event_start") or None) if cat == "Sự kiện" else None,
			"event_location": (fd.get("event_location") or "") if cat == "Sự kiện" else "",
			"poll_options": poll_options,
			"poll_multi": frappe.utils.cint(fd.get("poll_multi")) if poll_options else 0,
			"mentions": json.dumps(mentions) if mentions else "",
		}
		if cat == "Sự kiện" and not vals["event_start"]:
			frappe.throw("Sự kiện cần có thời gian.")
		is_new = action == "post_create"
		if is_new:
			vals["doctype"] = "Intranet Post"
			if is_admin and frappe.utils.cint(fd.get("pinned")):
				vals["pinned"] = 1
			doc = frappe.get_doc(vals)
			doc.insert(ignore_permissions=True)
			old_mentions = []
			old_kudos = []
		else:
			doc = frappe.get_doc("Intranet Post", fd.get("name"))
			if doc.owner != user and not is_admin:
				frappe.throw("Bạn chỉ sửa được bài của mình.")
			old_mentions = json.loads(doc.mentions or "[]") or []
			old_kudos = json.loads(doc.kudos_to or "[]") or []
			vals["edited_on"] = now
			doc.update(vals)
			doc.save(ignore_permissions=True)
			for fr in json.loads(fd.get("remove_files") or "[]") or []:
				fdoc = frappe.db.get_value(
					"File", fr, ["attached_to_name", "attached_to_doctype"], as_dict=True
				)
				if fdoc and fdoc.attached_to_doctype == "Intranet Post" and fdoc.attached_to_name == doc.name:
					frappe.delete_doc("File", fr, ignore_permissions=True)
		for fn in files_new:
			fo = frappe.db.get_value("File", fn, ["owner", "attached_to_name"], as_dict=True)
			if fo and fo.owner == user and not fo.attached_to_name:
				frappe.db.set_value(
					"File",
					fn,
					{
						"attached_to_doctype": "Intranet Post",
						"attached_to_name": doc.name,
						"attached_to_field": None,
					},
				)
		myname = (people_all.get(user) or {"name": user})["name"]
		snippet = plain[:120] + ("…" if len(plain) > 120 else "")
		notified = {}
		notified[user] = 1
		for u in kudos:
			if not notified.get(u) and u not in old_kudos and people_all.get(u):
				notified[u] = 1
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"for_user": u,
						"from_user": user,
						"type": "Alert",
						"document_type": "Intranet Post",
						"document_name": doc.name,
						"link": PAGE + "?p=" + doc.name,
						"subject": "🏆 <b>" + myname + "</b> đã khen ngợi bạn trên Mạng nội bộ",
						"email_content": snippet,
					}
				).insert(ignore_permissions=True)
		for u in mentions:
			if not notified.get(u) and u not in old_mentions and people_all.get(u):
				notified[u] = 1
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"for_user": u,
						"from_user": user,
						"type": "Mention",
						"document_type": "Intranet Post",
						"document_name": doc.name,
						"link": PAGE + "?p=" + doc.name,
						"subject": "<b>" + myname + "</b> đã nhắc đến bạn trong một bài đăng",
						"email_content": snippet,
					}
				).insert(ignore_permissions=True)
		if is_new and cat == "Tin công ty":
			for p in directory:
				if p["user"] and not notified.get(p["user"]):
					frappe.get_doc(
						{
							"doctype": "Notification Log",
							"for_user": p["user"],
							"from_user": user,
							"type": "Alert",
							"document_type": "Intranet Post",
							"document_name": doc.name,
							"link": PAGE + "?p=" + doc.name,
							"subject": "📢 Tin công ty: " + snippet[:90],
						}
					).insert(ignore_permissions=True)
		res = {"name": doc.name}

	elif action == "post_delete":
		name = fd.get("name")
		doc = frappe.get_doc("Intranet Post", name)
		if doc.owner != user and not is_admin:
			frappe.throw("Bạn chỉ xóa được bài của mình.")
		for dt in ["Intranet Reaction", "Intranet Poll Vote", "Intranet Bookmark"]:
			for n in frappe.get_all(dt, filters={"post": name}, pluck="name"):
				frappe.delete_doc(dt, n, ignore_permissions=True)
		for n in frappe.get_all(
			"Comment", filters={"reference_doctype": "Intranet Post", "reference_name": name}, pluck="name"
		):
			frappe.delete_doc("Comment", n, ignore_permissions=True)
		for n in frappe.get_all(
			"File", filters={"attached_to_doctype": "Intranet Post", "attached_to_name": name}, pluck="name"
		):
			frappe.delete_doc("File", n, ignore_permissions=True)
		for n in frappe.get_all(
			"Notification Log",
			filters={"document_type": "Intranet Post", "document_name": name},
			pluck="name",
		):
			frappe.delete_doc("Notification Log", n, ignore_permissions=True)
		frappe.delete_doc("Intranet Post", name, ignore_permissions=True)
		res = {"ok": 1}

	elif action == "pin":
		if not is_admin:
			frappe.throw("Chỉ quản trị viên mới ghim được bài.")
		name = fd.get("name")
		v = 0 if frappe.db.get_value("Intranet Post", name, "pinned") else 1
		frappe.db.set_value("Intranet Post", name, "pinned", v, update_modified=False)
		res = {"pinned": v}

	elif action == "react":
		post = fd.get("post")
		rx = fd.get("reaction") or ""
		if not frappe.db.exists("Intranet Post", post):
			frappe.throw("Bài đăng không còn tồn tại.")
		old = frappe.get_all(
			"Intranet Reaction", filters={"post": post, "owner": user}, fields=["name", "reaction"]
		)
		prev = ""
		for o in old:
			prev = o.reaction
			frappe.delete_doc("Intranet Reaction", o.name, ignore_permissions=True)
		if rx and rx in REACTS and rx != prev:
			frappe.get_doc({"doctype": "Intranet Reaction", "post": post, "reaction": rx}).insert(
				ignore_permissions=True
			)
		else:
			rx = ""
		rs = {}
		who = []
		for x in frappe.get_all(
			"Intranet Reaction", filters={"post": post}, fields=["reaction", "owner"], order_by="creation asc"
		):
			rs[x.reaction] = (rs.get(x.reaction) or 0) + 1
			who.append((people_all.get(x.owner) or {"name": x.owner})["name"])
		res = {"reactions": rs, "my_reaction": rx, "reactors": who[:12]}

	elif action == "comment":
		post = fd.get("post")
		content = fd.get("content") or ""
		if not frappe.utils.strip_html(content).strip():
			frappe.throw("Bình luận trống.")
		pdoc = frappe.db.get_value("Intranet Post", post, ["name", "owner", "tom_tat"], as_dict=True)
		if not pdoc:
			frappe.throw("Bài đăng không còn tồn tại.")
		me = people_all.get(user) or {"name": user, "image": ""}
		c = frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Comment",
				"reference_doctype": "Intranet Post",
				"reference_name": post,
				"content": content,
				"comment_email": user,
				"comment_by": me["name"],
			}
		)
		c.insert(ignore_permissions=True)
		mentions = json.loads(fd.get("mentions") or "[]") or []
		if pdoc.owner != user and pdoc.owner not in mentions:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": pdoc.owner,
					"from_user": user,
					"type": "Alert",
					"document_type": "Intranet Post",
					"document_name": post,
					"link": PAGE + "?p=" + post,
					"subject": "💬 <b>"
					+ me["name"]
					+ "</b> đã bình luận bài của bạn: "
					+ frappe.utils.strip_html(content)[:80],
				}
			).insert(ignore_permissions=True)
		res = {
			"name": c.name,
			"owner": user,
			"author": me["name"],
			"image": me.get("image") or "",
			"content": c.content,
			"creation": c.creation,
			"can_delete": True,
		}

	elif action == "comment_delete":
		cn = fd.get("name")
		c = frappe.db.get_value("Comment", cn, ["owner", "reference_doctype"], as_dict=True)
		if not c or c.reference_doctype != "Intranet Post":
			frappe.throw("Không tìm thấy bình luận.")
		if c.owner != user and not is_admin:
			frappe.throw("Bạn chỉ xóa được bình luận của mình.")
		frappe.delete_doc("Comment", cn, ignore_permissions=True)
		res = {"ok": 1}

	elif action == "vote":
		post = fd.get("post")
		idx = frappe.utils.cint(fd.get("option"))
		p = frappe.db.get_value("Intranet Post", post, ["poll_options", "poll_multi"], as_dict=True)
		if not p or not p.poll_options:
			frappe.throw("Bài này không có bình chọn.")
		mine = frappe.get_all(
			"Intranet Poll Vote", filters={"post": post, "owner": user}, fields=["name", "option_index"]
		)
		had = None
		for m in mine:
			if m.option_index == idx:
				had = m.name
		if p.poll_multi:
			if had:
				frappe.delete_doc("Intranet Poll Vote", had, ignore_permissions=True)
			else:
				frappe.get_doc({"doctype": "Intranet Poll Vote", "post": post, "option_index": idx}).insert(
					ignore_permissions=True
				)
		else:
			for m in mine:
				frappe.delete_doc("Intranet Poll Vote", m.name, ignore_permissions=True)
			if not had:
				frappe.get_doc({"doctype": "Intranet Poll Vote", "post": post, "option_index": idx}).insert(
					ignore_permissions=True
				)
		res = {"ok": 1}

	elif action == "bookmark":
		post = fd.get("post")
		ex = frappe.get_all("Intranet Bookmark", filters={"post": post, "owner": user}, pluck="name")
		if ex:
			for n in ex:
				frappe.delete_doc("Intranet Bookmark", n, ignore_permissions=True)
			res = {"saved": 0}
		else:
			frappe.get_doc({"doctype": "Intranet Bookmark", "post": post}).insert(ignore_permissions=True)
			res = {"saved": 1}

	elif action == "announcement":
		an = frappe.get_doc("Internal Announcement", fd.get("name"))
		ok = is_admin or an.pham_vi == "Toàn công ty"
		if not ok:
			for r in an.nguoi_nhan:
				if r.user == user:
					ok = True
		if not ok or an.docstatus != 1:
			frappe.throw("Bạn không thuộc phạm vi nhận thông báo này.")
		res = {
			"name": an.name,
			"title": an.tieu_de,
			"type": an.loai_thong_bao,
			"date": an.ngay_ban_hanh,
			"content": an.noi_dung,
			"file": an.dinh_kem or "",
			"author": (people_all.get(an.owner) or {"name": an.owner})["name"],
		}

	elif action == "notifications":
		rows = frappe.get_all(
			"Notification Log",
			filters={"for_user": user, "document_type": "Intranet Post"},
			fields=["name", "subject", "from_user", "document_name", "read", "creation", "type"],
			order_by="creation desc",
			page_length=30,
		)
		out = []
		for r in rows:
			fu = people_all.get(r.from_user) or {"name": r.from_user or "", "image": ""}
			out.append(
				{
					"name": r.name,
					"subject": r.subject,
					"from": fu["name"],
					"image": fu.get("image") or "",
					"post": r.document_name,
					"read": r.read,
					"creation": r.creation,
					"type": r.type,
				}
			)
		res = {"items": out}

	elif action == "mark_read":
		for n in frappe.get_all(
			"Notification Log",
			filters={"for_user": user, "read": 0, "document_type": "Intranet Post"},
			pluck="name",
		):
			frappe.db.set_value("Notification Log", n, "read", 1, update_modified=False)
		res = {"ok": 1}

	elif action == "new_count":
		since = fd.get("since")
		res = {
			"count": frappe.db.count("Intranet Post", {"creation": [">", since], "owner": ["!=", user]})
			if since
			else 0,
			"unread": frappe.db.count(
				"Notification Log", {"for_user": user, "read": 0, "document_type": "Intranet Post"}
			),
		}

	else:
		frappe.throw("Thao tác không hợp lệ: " + action)

	frappe.response["message"] = res
