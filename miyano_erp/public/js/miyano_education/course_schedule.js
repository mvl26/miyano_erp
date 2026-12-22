// ---- Client Script gốc: Course Schedule - Tài liệu buổi học ----
frappe.ui.form.on("Course Schedule", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.course) return;
		mvl_render_materials(frm);
	},
});

async function mvl_render_materials(frm) {
	const token = (frm.__mvl_token = (frm.__mvl_token || 0) + 1);
	const esc = frappe.utils.escape_html;
	const call = (method, args) => frappe.call({ method, args }).then((r) => r.message);
	const link = (dt, name, label) =>
		'<a href="' +
		frappe.utils.get_form_link(dt, name) +
		'" target="_blank">' +
		esc(label || name) +
		"</a>";
	const typeLabel = { Article: __("Lesson"), Quiz: __("Quiz"), Video: "Video" };

	try {
		const course = await call("frappe.client.get", {
			doctype: "Course",
			name: frm.doc.course,
		});
		const topics = [];
		for (const t of course.topics || []) {
			const topic = await call("frappe.client.get", { doctype: "Topic", name: t.topic });
			topics.push(topic);
		}

		// Tệp đính kèm: Lịch học, Khóa học, Chủ đề, và các bài giảng
		const pairs = [
			["Course Schedule", frm.doc.name],
			["Course", course.name],
		];
		topics.forEach((tp) => {
			pairs.push(["Topic", tp.name]);
			(tp.topic_content || []).forEach((c) => pairs.push([c.content_type, c.content]));
		});
		const files = await call("frappe.client.get_list", {
			doctype: "File",
			fields: ["name", "file_name", "file_url", "attached_to_doctype", "attached_to_name"],
			filters: [
				["attached_to_doctype", "in", [...new Set(pairs.map((p) => p[0]))]],
				["attached_to_name", "in", [...new Set(pairs.map((p) => p[1]))]],
				["is_folder", "=", 0],
			],
			limit_page_length: 200,
		});
		const ok = new Set(pairs.map((p) => p[0] + "||" + p[1]));
		const myFiles = (files || []).filter((f) =>
			ok.has(f.attached_to_doctype + "||" + f.attached_to_name)
		);

		if (token !== frm.__mvl_token) return;

		let html = '<div class="mvl-tailieu" style="padding:4px 0">';
		html +=
			'<div style="margin-bottom:6px"><b>' +
			__("Course:") +
			"</b> " +
			link("Course", course.name, course.course_name) +
			"</div>";
		if (!topics.length)
			html += __('<div class="text-muted">This course has no topics yet.</div>');
		topics.forEach((tp) => {
			html +=
				'<div style="margin:6px 0"><b>' +
				__("Topic:") +
				"</b> " +
				link("Topic", tp.name, tp.topic_name || tp.name) +
				'<ul style="margin:4px 0 0 0;padding-left:20px">';
			const items = tp.topic_content || [];
			if (!items.length) html += __('<li class="text-muted">No content yet</li>');
			items.forEach((c) => {
				html +=
					"<li>" +
					esc(typeLabel[c.content_type] || c.content_type) +
					": " +
					link(c.content_type, c.content) +
					"</li>";
			});
			html += "</ul></div>";
		});
		if (myFiles.length) {
			html += __(
				'<div style="margin:6px 0"><b>Attachments:</b><ul style="margin:4px 0 0 0;padding-left:20px">'
			);
			myFiles.forEach((f) => {
				html +=
					'<li><a href="' +
					esc(f.file_url) +
					'" target="_blank">' +
					esc(f.file_name) +
					"</a></li>";
			});
			html += "</ul></div>";
		}
		html += "</div>";

		$(frm.layout.wrapper).find(".mvl-tailieu-section").remove();
		const sec = frm.dashboard.add_section(
			html,
			__("Session Materials"),
			"form-dashboard-section mvl-tailieu-section"
		);
		frm.dashboard.show();
	} catch (e) {
		console.error("Session Materials", e);
	}
}
