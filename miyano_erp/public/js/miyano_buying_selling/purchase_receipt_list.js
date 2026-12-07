// ---- Client Script gốc: Purchase Receipt List - Hide ID & Widen Title ----
frappe.listview_settings["Purchase Receipt"] = Object.assign(
	frappe.listview_settings["Purchase Receipt"] || {},
	{
		hide_name_column: true,
		onload: function (listview) {
			const applyWidths = () => {
				// Header + every data row share the same column order inside .list-header-subject / .list-row-container
				document
					.querySelectorAll(".list-header-subject, .list-row .level-left")
					.forEach((container) => {
						const cols = container.querySelectorAll(":scope > .list-row-col");
						cols.forEach((col) => {
							const label = (col.innerText || "").trim();
							if (col.classList.contains("list-subject")) {
								// Title column: make it much wider
								col.style.flex = "6 1 0%";
							} else if (col.classList.contains("tag-col")) {
								// leave tag col hidden
							} else {
								// other columns (Ngày, Loại phiếu): keep them narrow
								col.style.flex = "1 1 0%";
							}
						});
					});
			};
			// run after each render
			const _render = listview.render_list ? listview.render_list.bind(listview) : null;
			if (_render) {
				listview.render_list = function () {
					_render();
					setTimeout(applyWidths, 0);
				};
			}
			setTimeout(applyWidths, 300);
			setTimeout(applyWidths, 800);
		},
	}
);

// ---- Client Script gốc: Purchase Receipt List - To mau theo trang thai ----
// Purchase Receipt List - To mau theo trang thai  [MVL-LSC v2 - bo script dung chung]
// To mau nen + vach mau ben trai cho tung dong tren List view theo trang thai chung tu.
// Cung mot ma cho moi doctype; chi khac 2 hang DT va HAS_STATUS. Sua bang mau o GROUPS
// thi sua dong loat tat ca script "... List - To mau theo trang thai".
// Mo rong listview_settings, noi tiep onload/refresh/add_fields cua script khac (khong de len).
(function () {
	const DT = "Purchase Receipt";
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

// ---- Client Script gốc: PR List - Hien thi day du ten NCC ----
// Hien thi day du ten doi tac/tieu de tren danh sach Purchase Receipt, ten dai tu xuong dong, can trai.
// CSS scope theo body[data-route] nen chi tac dong den danh sach Purchase Receipt. Chen ngay khi nap, khong phu thuoc onload.
(function () {
	const id = "mvl-wrap-purchase-receipt";
	if (document.getElementById(id)) return;
	const R = 'body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row';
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

// Sua loi cot bi cat: noi rong phan cot, co dinh do rong Status/Ngay/Loai phieu
(function () {
	const id = "mvl-pr-list-fit";
	if (document.getElementById(id)) return;
	const s = document.createElement("style");
	s.id = id;
	s.textContent =
		'body[data-route="List/Purchase Receipt/List"] .list-row-head .level-left,body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-left{flex:1 1 auto !important;max-width:none !important;min-width:0;}body[data-route="List/Purchase Receipt/List"] .list-row-head .level-right,body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-right{flex:0 0 auto !important;padding-left:10px;}body[data-route="List/Purchase Receipt/List"] .list-row-head .level-left > .list-row-col:nth-child(3){flex:0 0 104px !important;min-width:104px !important;max-width:104px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-head .level-left > .list-row-col:nth-child(4){flex:0 0 92px !important;min-width:92px !important;max-width:92px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-head .level-left > .list-row-col:nth-child(5){flex:0 0 92px !important;min-width:92px !important;max-width:92px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-head .level-left > .list-row-col.list-subject{flex:1 1 0 !important;min-width:0 !important;}body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-left > .list-row-col:nth-child(3){flex:0 0 104px !important;min-width:104px !important;max-width:104px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-left > .list-row-col:nth-child(4){flex:0 0 92px !important;min-width:92px !important;max-width:92px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-left > .list-row-col:nth-child(5){flex:0 0 92px !important;min-width:92px !important;max-width:92px !important;white-space:nowrap;}body[data-route="List/Purchase Receipt/List"] .list-row-container .list-row .level-left > .list-row-col.list-subject{flex:1 1 0 !important;min-width:0 !important;}';
	document.head.appendChild(s);
})();
