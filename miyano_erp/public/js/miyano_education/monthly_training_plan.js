// ---- Client Script gốc: fillter theo course student đã chọn ----
// Doctype: Monthly Training Plan  (Type = Form)
frappe.ui.form.on("Monthly Training Plan", {
	refresh(frm) {
		set_child_course_enrollment_query(frm);
	},
	student(frm) {
		// Khi đổi Student ở form cha → cập nhật lại filter
		set_child_course_enrollment_query(frm);

		// Làm mới dropdown CE ở các hàng đang có
		try {
			frm.fields_dict.items?.grid?.grid_rows?.forEach((r) => {
				r.refresh_field("course_enrollment");
			});
		} catch (e) {
			// ignore
		}
	},
});

/**
 * Gắn query cho cột Link `course_enrollment` trong child table `items`
 * - `student` lấy từ form cha: frm.doc.student
 * - `course` lấy từ dòng hiện tại: row.link_course
 */
function set_child_course_enrollment_query(frm) {
	// Nếu form chưa có student thì vẫn set query để không lỗi
	frm.set_query("course_enrollment", "table_talu", function (doc, cdt, cdn) {
		const row = locals[cdt][cdn] || {};
		return {
			filters: {
				student: frm.doc.student || "",
				course: row.link_course || "",
			},
		};
	});
}

frappe.ui.form.on("Monthly Training Plan Table", {
	refresh(frm) {
		// your code here
	},
});

frappe.ui.form.on("Monthly Training Plan Table", {
	refresh(frm) {
		// your code here
	},
});
