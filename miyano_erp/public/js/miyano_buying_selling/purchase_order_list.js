// ---- Client Script gốc: PO List - Can phai ten NCC ----
frappe.listview_settings["Purchase Order"] = frappe.listview_settings["Purchase Order"] || {};
const _po_onload = frappe.listview_settings["Purchase Order"].onload;
frappe.listview_settings["Purchase Order"].onload = function (listview) {
	if (_po_onload) _po_onload(listview);
	// Chi can phai ten NCC tren danh sach Purchase Order (scope theo body[data-route])
	let s = document.getElementById("po-supplier-tail");
	if (!s) {
		s = document.createElement("style");
		s.id = "po-supplier-tail";
		document.head.appendChild(s);
	}
	s.textContent =
		'body[data-route="List/Purchase Order/List"] .list-row-container .list-row .list-subject .level-item.bold{flex:1 1 0;min-width:0;}body[data-route="List/Purchase Order/List"] .list-row-container .list-row .list-subject .level-item.bold a{display:flex;justify-content:flex-end;white-space:nowrap;direction:ltr;}';
};

// ---- Client Script gốc: Purchase Order List - Tong gia tri ----
// Miyano – Dải tổng giá trị trên danh sách (tính theo bộ lọc hiện tại, bỏ chứng từ đã hủy)
window.mvlListTotal =
	window.mvlListTotal ||
	function (listview, cfg) {
		const dt = listview.doctype;
		const SPAN = {
			"this week": "Tuần này",
			"this month": "Tháng này",
			"this quarter": "Quý này",
			"this year": "Năm nay",
			"last week": "Tuần trước",
			"last month": "Tháng trước",
			"last quarter": "Quý trước",
			today: "Hôm nay",
		};
		const TYPE = { Receive: "Thu", Pay: "Chi", "Internal Transfer": "Chuyển nội bộ" };
		const fmt = (v) => format_currency(v || 0, "VND", 0);
		let $bar = listview.$frappe_list.find(".mvl-total-bar");
		if (!$bar.length) {
			$bar = $(
				'<div class="mvl-total-bar" style="margin:8px 15px;padding:8px 12px;border-radius:8px;background:var(--subtle-fg,#f4f5f6);font-size:13px;line-height:1.6"></div>'
			);
			listview.$result.before($bar);
		}
		const filters = (listview.get_filters_for_args() || []).slice();
		if (!filters.some((f) => f[1] === "docstatus")) filters.push([dt, "docstatus", "!=", 2]);
		let period = "";
		filters.forEach((f) => {
			if (f[1] !== cfg.date) return;
			if (f[2] === "Timespan") period = SPAN[f[3]] || f[3];
			else if (f[2] === "Between" && Array.isArray(f[3]))
				period =
					frappe.datetime.str_to_user(f[3][0]) +
					" → " +
					frappe.datetime.str_to_user(f[3][1]);
		});
		const seq = (listview.__mvl_seq = (listview.__mvl_seq || 0) + 1);
		const fields = [`sum(${cfg.amount}) as total`, "count(name) as cnt", "docstatus"];
		let group_by = "docstatus";
		if (cfg.type) {
			fields.push(cfg.type);
			group_by = cfg.type + ", docstatus";
		}
		frappe
			.call({
				method: "frappe.client.get_list",
				args: { doctype: dt, filters, fields, group_by, limit_page_length: 0 },
			})
			.then((r) => {
				if (seq !== listview.__mvl_seq) return;
				const rows = r.message || [];
				const head = `<b>Tổng giá trị${
					period ? " – " + period : " (theo bộ lọc hiện tại)"
				}:</b> `;
				const part = (rs) => {
					const t = rs.reduce((a, x) => a + (x.total || 0), 0),
						c = rs.reduce((a, x) => a + (x.cnt || 0), 0);
					const d = rs.filter((x) => x.docstatus === 0),
						dt_ = d.reduce((a, x) => a + (x.total || 0), 0),
						dc = d.reduce((a, x) => a + (x.cnt || 0), 0);
					return (
						`<b>${fmt(t)}</b> · ${c} ${cfg.unit}` +
						(dc
							? ` <span class="text-muted">(trong đó nháp: ${fmt(
									dt_
							  )} · ${dc})</span>`
							: "")
					);
				};
				let html;
				if (cfg.type) {
					const parts = Object.keys(TYPE)
						.map((k) => {
							const rs = rows.filter((x) => x[cfg.type] === k);
							return rs.length ? `${TYPE[k]}: ${part(rs)}` : "";
						})
						.filter(Boolean);
					html = head + (parts.length ? parts.join(" &nbsp;|&nbsp; ") : "0");
				} else {
					html = head + part(rows);
				}
				$bar.html(html);
			});
	};

(function () {
	const s = (frappe.listview_settings["Purchase Order"] =
		frappe.listview_settings["Purchase Order"] || {});
	const _orig = s.refresh;
	s.refresh = function (listview) {
		if (_orig) _orig.apply(this, arguments);
		window.mvlListTotal(listview, {
			amount: "base_grand_total",
			date: "transaction_date",
			unit: "đơn",
		});
	};
})();
