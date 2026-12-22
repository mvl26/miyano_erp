// ---- Client Script gốc: Payment Entry List - Tong gia tri ----
// Miyano – Dải tổng giá trị trên danh sách (tính theo bộ lọc hiện tại, bỏ chứng từ đã hủy)
window.mvlListTotal =
	window.mvlListTotal ||
	function (listview, cfg) {
		const dt = listview.doctype;
		const SPAN = {
			"this week": __("This Week"),
			"this month": __("This Month", null, "miyano_erp"),
			"this quarter": __("This Quarter"),
			"this year": __("This Year"),
			"last week": __("Last Week"),
			"last month": __("Last Month"),
			"last quarter": __("Last Quarter"),
			today: __("Today"),
		};
		const TYPE = {
			Receive: __("Receipts"),
			Pay: __("Payments", null, "miyano_erp"),
			"Internal Transfer": __("Internal Transfer", null, "miyano_erp"),
		};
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
		// frappe v16 chặn hàm SQL viết dạng chuỗi trong `fields`, chỉ nhận dạng dict; v15 chưa có dạng dict.
		const v16 = parseInt(((frappe.boot.versions || {}).frappe || "15").split(".")[0]) >= 16;
		const fields = v16
			? [{ SUM: cfg.amount, as: "total" }, { COUNT: "name", as: "cnt" }, "docstatus"]
			: [`sum(${cfg.amount}) as total`, "count(name) as cnt", "docstatus"];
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
				const head = `<b>${
					period
						? __("Total Value – {0}", [period])
						: __("Total Value (current filters)")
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
							? ` <span class="text-muted">(${__("including drafts: {0} · {1}", [
									fmt(dt_),
									dc,
							  ])})</span>`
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
	const s = (frappe.listview_settings["Payment Entry"] =
		frappe.listview_settings["Payment Entry"] || {});
	const _orig = s.refresh;
	s.refresh = function (listview) {
		if (_orig) _orig.apply(this, arguments);
		window.mvlListTotal(listview, {
			amount: "base_paid_amount",
			date: "posting_date",
			unit: __("entries"),
			type: "payment_type",
		});
	};
})();

// ---- Client Script gốc: Payment Entry List - Hien thi day du ten ----
// Hien thi day du ten doi tac/tieu de tren danh sach Payment Entry, ten dai tu xuong dong, can trai.
// CSS scope theo body[data-route] nen chi tac dong den danh sach Payment Entry. Chen ngay khi nap, khong phu thuoc onload.
(function () {
	const id = "mvl-wrap-payment-entry";
	if (document.getElementById(id)) return;
	const R = 'body[data-route="List/Payment Entry/List"] .list-row-container .list-row';
	const s = document.createElement("style");
	s.id = id;
	s.textContent =
		R +
		"{height:auto;min-height:40px;padding-top:8px;padding-bottom:8px;}" +
		R +
		" .list-subject .level-item.bold{flex:1 1 0;min-width:0;justify-content:flex-start;overflow:visible;text-overflow:clip;}" +
		R +
		" .list-subject .level-item.bold a{display:block;flex:1 1 auto;white-space:normal;overflow:visible;text-overflow:clip;word-break:break-word;text-align:left;direction:ltr;}";
	// Danh sach nhieu cot: noi rong cot Tieu de (ca dong tieu de cot) de giam so dong xuong dong
	const P = 'body[data-route="List/Payment Entry/List"] ';
	s.textContent +=
		P +
		".list-row-head .list-subject," +
		P +
		".list-row-container .list-row .list-subject{flex:2.2 1 0 !important;min-width:200px;}";
	document.head.appendChild(s);
})();

// ---- Client Script gốc: Payment Entry List - To mau theo trang thai ----
// Payment Entry List - To mau theo trang thai  [MVL-LSC v2 - bo script dung chung]
// To mau nen + vach mau ben trai cho tung dong tren List view theo trang thai chung tu.
// Cung mot ma cho moi doctype; chi khac 2 hang DT va HAS_STATUS. Sua bang mau o GROUPS
// thi sua dong loat tat ca script "... List - To mau theo trang thai".
// Mo rong listview_settings, noi tiep onload/refresh/add_fields cua script khac (khong de len).
(function () {
	const DT = "Payment Entry";
	const HAS_STATUS = true; // false: doctype khong co truong status -> dung docstatus

	// nhom: [mau nen, mau vach trai, cac trang thai]
	const GROUPS = {
		done: [
			"#d9f2df",
			"#2e9e4f",
			["Completed", "Paid", "Ordered", "Received", "Issued", "Transferred"],
		],
		deliver: ["#d9f4f4", "#1f9a9a", ["Delivered"]],
		partial: [
			"#fff1cc",
			"#e0a100",
			[
				"To Receive and Bill",
				"To Deliver and Bill",
				"Partially Ordered",
				"Partially Received",
				"Partly Paid",
				"Partially Paid",
				"Partly Paid and Discounted",
				"Partly Billed",
				"Partly Delivered",
				"Initiated",
				"Payment Ordered",
			],
		],
		pending: [
			"#ffe6cc",
			"#e07b00",
			[
				"To Receive",
				"To Deliver",
				"Pending",
				"Unpaid",
				"Unpaid and Discounted",
				"Requested",
			],
		],
		progress: ["#dde9ff", "#3b6fd8", ["To Bill", "Submitted", "Open", "Replied"]],
		overdue: ["#f8c4c4", "#b3261e", ["Overdue", "Overdue and Discounted"]],
		cancel: ["#fde0e0", "#d64545", ["Cancelled", "Lost", "Stopped", "Failed"]],
		draft: ["#ececec", "#8a8a8a", ["Draft", "Expired"]],
		closed: ["#e3e3f0", "#5a5a7a", ["Closed"]],
		special: [
			"#efe0ff",
			"#8a4fd6",
			[
				"On Hold",
				"Return",
				"Return Issued",
				"Credit Note Issued",
				"Debit Note Issued",
				"Internal Transfer",
			],
		],
	};
	const DOCSTATUS_GROUP = { 0: "draft", 1: "progress", 2: "cancel" };

	const STATUS_GROUP = {};
	Object.keys(GROUPS).forEach((g) =>
		GROUPS[g][2].forEach((s) => {
			STATUS_GROUP[s] = g;
		})
	);

	if (!document.getElementById("mvl-lsc-style-v2")) {
		let css = "";
		Object.keys(GROUPS).forEach((g) => {
			css +=
				".frappe-list .list-row-container.mvl-lsc-" +
				g +
				" .list-row{background-color:" +
				GROUPS[g][0] +
				" !important;box-shadow:inset 4px 0 0 " +
				GROUPS[g][1] +
				";}";
		});
		const st = document.createElement("style");
		st.id = "mvl-lsc-style-v2";
		st.textContent = css;
		document.head.appendChild(st);
	}

	function groupOf(d) {
		if (!d) return null;
		if (HAS_STATUS && d.status && STATUS_GROUP[d.status]) return STATUS_GROUP[d.status];
		if (d.docstatus === 2 || d.docstatus === 0) return DOCSTATUS_GROUP[d.docstatus];
		if (!HAS_STATUS && d.docstatus === 1) return DOCSTATUS_GROUP[1];
		return null;
	}

	function paint(listview) {
		if (!listview || !listview.$result) return;
		const byName = {};
		(listview.data || []).forEach((d) => {
			byName[d.name] = d;
		});
		listview.$result.find(".list-row-container").each(function () {
			const el = this;
			const cb = el.querySelector(".list-row-checkbox[data-name]");
			const g = groupOf(cb ? byName[cb.getAttribute("data-name")] : null);
			Array.from(el.classList)
				.filter((c) => c.indexOf("mvl-lsc-") === 0)
				.forEach((c) => el.classList.remove(c));
			if (g) el.classList.add("mvl-lsc-" + g);
		});
	}

	const S = (frappe.listview_settings[DT] = frappe.listview_settings[DT] || {});
	if (HAS_STATUS) S.add_fields = Array.from(new Set([...(S.add_fields || []), "status"]));

	const prevOnload = S.onload;
	S.onload = function (listview) {
		if (prevOnload) prevOnload.apply(this, arguments);
		if (listview.__mvlLscObs) return;
		let pending = false;
		listview.__mvlLscObs = new MutationObserver(() => {
			if (pending) return;
			pending = true;
			requestAnimationFrame(() => {
				pending = false;
				paint(listview);
			});
		});
		if (listview.$result && listview.$result[0]) {
			listview.__mvlLscObs.observe(listview.$result[0], { childList: true, subtree: true });
		}
		paint(listview);
	};

	const prevRefresh = S.refresh;
	S.refresh = function (listview) {
		if (prevRefresh) prevRefresh.apply(this, arguments);
		paint(listview);
	};
})();
