// ---- Client Script gốc: Delivery Note List - Hien thi day du ten ----
// Hien thi day du ten doi tac/tieu de tren danh sach Delivery Note, ten dai tu xuong dong, can trai.
// CSS scope theo body[data-route] nen chi tac dong den danh sach Delivery Note. Chen ngay khi nap, khong phu thuoc onload.
(function () {
	const id = "mvl-wrap-delivery-note";
	if (document.getElementById(id)) return;
	const R = 'body[data-route="List/Delivery Note/List"] .list-row-container .list-row';
	const s = document.createElement("style");
	s.id = id;
	s.textContent =
		R +
		"{height:auto;min-height:40px;padding-top:8px;padding-bottom:8px;}" +
		R +
		" .list-subject .level-item.bold{flex:1 1 0;min-width:0;justify-content:flex-start;overflow:visible;text-overflow:clip;}" +
		R +
		" .list-subject .level-item.bold a{display:block;flex:1 1 auto;white-space:normal;overflow:visible;text-overflow:clip;word-break:break-word;text-align:left;direction:ltr;}";
	document.head.appendChild(s);
})();

// ---- Client Script gốc: Delivery Note List - Cot gon va % giao SO ----
// Danh sach Delivery Note: ten KH viet tat, ngay giao, % da giao cua Sales Order, ID rut gon (bo "MAT-"), sap xep ngay moi nhat len dau. Ap dung cho moi user.
(function () {
	const S = (frappe.listview_settings["Delivery Note"] =
		frappe.listview_settings["Delivery Note"] || {});
	const ABBR = [
		[/^CÔNG TY (TNHH|CỔ PHẦN|CP)( MTV)?\s+/i, ""],
		[/^CÔNG TY\s+/i, ""],
		[/THIẾT BỊ Y TẾ/i, "TBYT"],
		[/PHÒNG KHÁM/i, "PK"],
		[/BỆNH VIỆN/i, "BV"],
	];
	const KEEP = ["TBYT", "PK", "BV", "TNHH", "CP", "MTV"];
	function shortName(c) {
		if (!c) return "";
		if (c.length <= 25) return c;
		let s = c;
		ABBR.forEach(([re, rep]) => (s = s.replace(re, rep)));
		return s
			.trim()
			.split(/\s+/)
			.map((w) =>
				KEEP.includes(w.toUpperCase())
					? w.toUpperCase()
					: w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()
			)
			.join(" ");
	}
	const cache = {};
	S.add_fields = Array.from(new Set([...(S.add_fields || []), "customer", "posting_date"]));
	S.formatters = Object.assign({}, S.formatters, {
		title(value, df, doc) {
			return frappe.utils.escape_html(shortName(doc.customer) || value);
		},
		per_installed(value, df, doc) {
			const p = cache[doc.name];
			if (p === undefined) return '<span class="text-muted">…</span>';
			if (p === null) return '<span class="text-muted">–</span>';
			const pct = Math.round(p);
			return (
				'<div title="' +
				__("{0}% delivered (Sales Order)", [pct]) +
				'" style="display:flex;align-items:center;gap:6px;width:100%"><div class="progress" style="flex:1;height:6px;margin:0"><div class="progress-bar" style="width:' +
				pct +
				'%"></div></div><span>' +
				pct +
				"%</span></div>"
			);
		},
	});
	const prevOnload = S.onload,
		prevRefresh = S.refresh;
	S.onload = function (lv) {
		prevOnload && prevOnload.apply(this, arguments);
		lv.sort_by = "posting_date";
		lv.sort_order = "desc";
		if (lv.sort_selector && lv.sort_selector.set_value)
			lv.sort_selector.set_value("posting_date", "desc");
	};
	S.refresh = function (lv) {
		prevRefresh && prevRefresh.apply(this, arguments);
		lv.$result.find(".list-row-head .list-row-col, .list-row-head span").each(function () {
			if ($(this).text().trim() === __("% Installed")) $(this).text("% Delivered (SO)");
		});
		lv.$result.find(".list-row-container").each(function () {
			$(this)
				.find("span, a, div")
				.filter(function () {
					return !$(this).children().length && /^MAT-DN-/.test($(this).text().trim());
				})
				.each(function () {
					$(this).text($(this).text().trim().replace(/^MAT-/, ""));
				});
		});
		const missing = (lv.data || []).map((d) => d.name).filter((n) => cache[n] === undefined);
		if (!missing.length) return;
		frappe
			.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Delivery Note Item",
					parent: "Delivery Note",
					filters: { parent: ["in", missing] },
					fields: ["parent", "against_sales_order"],
					limit_page_length: 0,
				},
			})
			.then((r) => {
				const map = {};
				(r.message || []).forEach((i) => {
					if (i.against_sales_order)
						(map[i.parent] = map[i.parent] || new Set()).add(i.against_sales_order);
				});
				const sos = Array.from(new Set(Object.values(map).flatMap((s) => Array.from(s))));
				const done = (soPct) => {
					missing.forEach((n) => {
						const l = map[n]
							? Array.from(map[n])
									.map((s) => soPct[s])
									.filter((v) => v != null)
							: [];
						cache[n] = l.length ? l.reduce((a, b) => a + b, 0) / l.length : null;
					});
					lv.render_list ? lv.render_list() : lv.render();
					setTimeout(() => S._dom(lv), 0);
				};
				if (!sos.length) return done({});
				frappe
					.call({
						method: "frappe.client.get_list",
						args: {
							doctype: "Sales Order",
							filters: { name: ["in", sos] },
							fields: ["name", "per_delivered"],
							limit_page_length: 0,
						},
					})
					.then(
						(r2) => {
							const m = {};
							(r2.message || []).forEach((s) => (m[s.name] = s.per_delivered));
							done(m);
						},
						() => done({})
					);
			});
	};
	S._dom = function (lv) {
		lv.$result.find(".list-row-head span").each(function () {
			if ($(this).text().trim() === __("% Installed")) $(this).text("% Delivered (SO)");
		});
		lv.$result
			.find(".list-row-container span, .list-row-container a, .list-row-container div")
			.filter(function () {
				return !$(this).children().length && /^MAT-DN-/.test($(this).text().trim());
			})
			.each(function () {
				$(this).text($(this).text().trim().replace(/^MAT-/, ""));
			});
	};
})();

// ---- Client Script gốc: Delivery Note List - To mau theo trang thai ----
// Delivery Note List - To mau theo trang thai  [MVL-LSC v2 - bo script dung chung]
// To mau nen + vach mau ben trai cho tung dong tren List view theo trang thai chung tu.
// Cung mot ma cho moi doctype; chi khac 2 hang DT va HAS_STATUS. Sua bang mau o GROUPS
// thi sua dong loat tat ca script "... List - To mau theo trang thai".
// Mo rong listview_settings, noi tiep onload/refresh/add_fields cua script khac (khong de len).
(function () {
	const DT = "Delivery Note";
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
