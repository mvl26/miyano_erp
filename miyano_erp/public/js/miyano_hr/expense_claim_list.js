// ---- Client Script gốc: Expense Claim List - Do rong cot ----
frappe.listview_settings["Expense Claim"] = Object.assign(
	frappe.listview_settings["Expense Claim"] || {},
	{
		onload(listview) {
			if (!document.getElementById("exp-col-width-css")) {
				const s = document.createElement("style");
				s.id = "exp-col-width-css";
				s.textContent =
					'div[id="page-List/Expense Claim/List"] .container { max-width: 1600px !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-col { padding-right: 6px !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-col.list-subject { flex: 1.5 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-head .level-left > .list-row-col:nth-child(3), div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(3) { flex: 0.7 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-head .level-left > .list-row-col:nth-child(4), div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(4) { flex: 1.1 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-head .level-left > .list-row-col:nth-child(5), div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(5) { flex: 1.2 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-head .level-left > .list-row-col:nth-child(6), div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(6) { flex: 0.85 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row-head .level-left > .list-row-col:nth-child(7), div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(7) { flex: 1.45 !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(4) span, div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(5) span, div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(6) span, div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(7) span, div[id="page-List/Expense Claim/List"] .list-row .level-left > .list-row-col:nth-child(7) a { font-size: 12px !important; }\ndiv[id="page-List/Expense Claim/List"] .list-row .level-right, div[id="page-List/Expense Claim/List"] .list-row-head .level-right { flex: 0 0 108px !important; max-width: 108px !important; justify-content: flex-end !important; }';
				document.head.appendChild(s);
			}
		},
	}
);
