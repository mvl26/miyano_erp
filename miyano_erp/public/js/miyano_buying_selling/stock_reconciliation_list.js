// ---- Client Script gốc: Stock Reconciliation List - Hien thi day du ten ----
// Hien thi day du ten doi tac/tieu de tren danh sach Stock Reconciliation, ten dai tu xuong dong, can trai.
// CSS scope theo body[data-route] nen chi tac dong den danh sach Stock Reconciliation. Chen ngay khi nap, khong phu thuoc onload.
(function () {
	const id = "mvl-wrap-stock-reconciliation";
	if (document.getElementById(id)) return;
	const R = 'body[data-route="List/Stock Reconciliation/List"] .list-row-container .list-row';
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
