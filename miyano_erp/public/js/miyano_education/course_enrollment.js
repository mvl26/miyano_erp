// ---- Client Script gốc: Total time course enrollment ----
// ===== Helpers =====
function toDisplay(hoursWhole, minutesRem) {
	// Trả chuỗi "X giờ Y phút"
	return `${hoursWhole} giờ ${minutesRem} phút`;
}

function sum_minutes_of_rows(rows, options = {}) {
	// options.completedOnly = true -> chỉ cộng những dòng có status = 'Hoàn thành'
	const completedOnly = !!options.completedOnly;
	let totalMinutes = 0;

	(rows || []).forEach((row) => {
		if (completedOnly) {
			if ((row.status || "").trim().toLowerCase() !== "hoàn thành") return;
		}
		const h = isNaN(Number(row.hours)) ? 0 : Number(row.hours);
		const m = isNaN(parseInt(row.minutes)) ? 0 : parseInt(row.minutes, 10);
		// cộng theo phút (dùng Math.round để tránh sai số 1.999999*60)
		totalMinutes += Math.round(h * 60) + (isNaN(m) ? 0 : m);
	});

	return totalMinutes;
}

function minutes_to_hours_minutes(totalMinutes) {
	const hoursWhole = Math.floor(totalMinutes / 60);
	const minutesRem = totalMinutes % 60;
	return { hoursWhole, minutesRem };
}

// ===== Tính & gán tổng vào parent.fields =====
function compute_and_set_totals(frm) {
	const rows = frm.doc.table_zkmq || [];

	// 1) Tổng tất cả dòng
	const totalMin = sum_minutes_of_rows(rows, { completedOnly: false });
	const { hoursWhole: tH, minutesRem: tM } = minutes_to_hours_minutes(totalMin);
	frm.set_value("total_hours", toDisplay(tH, tM)); // Data: "X giờ Y phút"

	// 2) Tổng các dòng Hoàn thành
	const doneMin = sum_minutes_of_rows(rows, { completedOnly: true });
	const { hoursWhole: dH, minutesRem: dM } = minutes_to_hours_minutes(doneMin);
	if (frm.fields_dict["complete_hours"]) {
		frm.set_value("complete_hours", toDisplay(dH, dM)); // Data: "X giờ Y phút"
	}
}

// ===== Chuẩn hoá phút nếu người dùng nhập >= 60 (tự quy đổi sang giờ) =====
function normalize_minutes_if_needed(frm, cdt, cdn) {
	const row = locals[cdt][cdn] || {};
	let m = isNaN(parseInt(row.minutes)) ? 0 : parseInt(row.minutes, 10);
	let h = isNaN(Number(row.hours)) ? 0 : Number(row.hours);

	if (m < 0) m = 0;

	if (m >= 60) {
		const extra_h = Math.floor(m / 60);
		m = m % 60;
		h = (h || 0) + extra_h;
		row.hours = h;
		row.minutes = m;
		frm.refresh_field("table_zkmq");
		frappe.show_alert({
			message: __("Minutes ≥ 60 have been converted to hours"),
			indicator: "blue",
		});
	}
}

// ===== Triggers trên CHILD doctype: Course Content =====
frappe.ui.form.on("Course Content", {
	hours(frm, cdt, cdn) {
		normalize_minutes_if_needed(frm, cdt, cdn);
		compute_and_set_totals(frm);
	},
	minutes(frm, cdt, cdn) {
		normalize_minutes_if_needed(frm, cdt, cdn);
		compute_and_set_totals(frm);
	},
	status(frm, cdt, cdn) {
		// đổi trạng thái -> cập nhật lại "complete_hours"
		compute_and_set_totals(frm);
	},
});

// ===== Triggers trên PARENT doctype: Course Enrollment =====
frappe.ui.form.on("Course Enrollment", {
	table_zkmq_add(frm) {
		compute_and_set_totals(frm);
	},
	table_zkmq_remove(frm) {
		compute_and_set_totals(frm);
	},
	refresh(frm) {
		compute_and_set_totals(frm);
	},
	before_save(frm) {
		compute_and_set_totals(frm);
	},
});

// ---- Client Script gốc: Tiến độ hoàn thành course percent ----
frappe.ui.form.on("Course Enrollment", {
	validate: function (frm) {
		calculate_percent(frm);
	},

	total_hours: function (frm) {
		calculate_percent(frm);
	},

	complete_hours: function (frm) {
		calculate_percent(frm);
	},
});

function calculate_percent(frm) {
	if (!frm.doc.total_hours || !frm.doc.complete_hours) return;

	function convert(text) {
		let h = text.match(/(\d+)\s*giờ/);
		let m = text.match(/(\d+)\s*phút/);

		let hours = h ? parseInt(h[1]) : 0;
		let minutes = m ? parseInt(m[1]) : 0;

		return hours * 60 + minutes;
	}

	let total = convert(frm.doc.total_hours);
	let complete = convert(frm.doc.complete_hours);

	if (!total) return;

	let percent = (complete / total) * 100;

	frm.set_value("completion_percent", percent);
}

// ---- Client Script gốc: Tiến độ hoàn thành course ----
frappe.ui.form.on("Course Enrollment", {
	refresh: function (frm) {
		render_progress(frm);
	},

	total_hours: function (frm) {
		render_progress(frm);
	},

	complete_hours: function (frm) {
		render_progress(frm);
	},
});

function render_progress(frm) {
	if (!frm.doc.total_hours || !frm.doc.complete_hours) {
		frm.fields_dict.progress_html.$wrapper.html("");
		return;
	}

	function convert_to_minutes(text) {
		let hours = 0;
		let minutes = 0;

		let hour_match = text.match(/(\d+)\s*giờ/);
		let minute_match = text.match(/(\d+)\s*phút/);

		if (hour_match) hours = parseInt(hour_match[1]);
		if (minute_match) minutes = parseInt(minute_match[1]);

		return hours * 60 + minutes;
	}

	let total = convert_to_minutes(frm.doc.total_hours);
	let complete = convert_to_minutes(frm.doc.complete_hours);

	if (total === 0) return;

	let percent = ((complete / total) * 100).toFixed(1);

	if (percent > 100) percent = 100;

	let html = `
        <div style="width:100%; background:#e9ecef; border-radius:8px;">
            <div style="
                width:${percent}%;
                background:#28a745;
                color:white;
                padding:6px;
                text-align:center;
                border-radius:8px;
                font-weight:600;
            ">
                ${percent}%
            </div>
        </div>
        <div style="margin-top:8px; font-size:13px;">
            ${__("Completed {0} / {1}", [frm.doc.complete_hours, frm.doc.total_hours])}
        </div>
    `;

	frm.fields_dict.progress_html.$wrapper.html(html);
}
