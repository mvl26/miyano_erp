var __ctposo_en = String(frappe.boot.lang || "vi").indexOf("en") === 0;
frappe.query_reports["Bảng theo dõi chứng từ Mua hàng - Bán hàng"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __ctposo_en ? "From Date" : "Từ ngày",
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -3),
		},
		{
			fieldname: "to_date",
			label: __ctposo_en ? "To Date" : "Đến ngày",
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "supplier",
			label: __ctposo_en ? "Supplier" : "Nhà cung cấp",
			fieldtype: "Link",
			options: "Supplier",
		},
		{
			fieldname: "customer",
			label: __ctposo_en ? "Customer" : "Khách hàng",
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "view",
			label: __ctposo_en ? "View" : "Hiển thị",
			fieldtype: "Select",
			options: __ctposo_en
				? [
						"All",
						"Not completed",
						"With alerts",
						"Payable outstanding",
						"Receivable outstanding",
						"Purchase order without sale order",
				  ]
				: [
						"Tất cả",
						"Chưa hoàn tất",
						"Có cảnh báo",
						"Còn nợ NCC",
						"Còn phải thu",
						"Đơn mua chưa gắn đơn bán",
				  ],
			default: __ctposo_en ? "All" : "Tất cả",
		},
	],
	onload: function (report) {
		if (window.__ctposo_timer) clearInterval(window.__ctposo_timer);
		window.__ctposo_timer = setInterval(function () {
			if (
				!document.hidden &&
				frappe.get_route_str().indexOf("Bảng theo dõi chứng từ Mua hàng - Bán hàng") > -1
			)
				report.refresh();
		}, 120000);
	},
	formatter: function (value, row, column, data, default_formatter) {
		var R = {
			mr: "material-request",
			po: "purchase-order",
			pr: "purchase-receipt",
			pi: "purchase-invoice",
			prq: "payment-request",
			pe: "payment-entry",
			so: "sales-order",
			dn: "delivery-note",
			si: "sales-invoice",
			fei: "fast-einvoice-document",
			rc: "payment-entry",
		};
		var fn = column.fieldname;
		if (R[fn] && data) {
			var raw = data[fn];
			if (raw === "-") return "";
			if (!raw) return '<span style="color:#b1b8c4">✖</span>';
			return raw
				.split(",")
				.map(function (t) {
					var a = t.split("~"),
						n = a[0],
						sub = a[1] === "s";
					var short_name = n.replace(/^.*?-[0-9]{4}-/, "");
					var css = sub
						? "background:#e6f6ec;color:#1c7a4a"
						: "background:#fff3cd;color:#8a6d00";
					return (
						'<a href="/app/' +
						R[fn] +
						"/" +
						encodeURIComponent(n) +
						'" target="_blank" rel="noopener" title="' +
						n +
						(sub
							? __ctposo_en
								? " (submitted)"
								: " (đã nộp)"
							: __ctposo_en
							? " (draft)"
							: " (nháp)") +
						'" style="' +
						css +
						';padding:1px 5px;border-radius:4px;font-weight:600;text-decoration:none">' +
						(sub ? "✓ " : "📝 ") +
						short_name +
						"</a>"
					);
				})
				.join(" ");
		}
		var out = default_formatter(value, row, column, data);
		if (data && fn === "alert" && value)
			return '<span style="color:#b12a2a;font-weight:600">' + out + "</span>";
		if (data && (fn === "owed" || fn === "recv") && value > 0)
			return '<span style="color:#b12a2a;font-weight:700">' + out + "</span>";
		if (
			data &&
			(fn === "pay_due" || fn === "recv_due") &&
			value &&
			value < frappe.datetime.get_today()
		)
			return '<span style="color:#b12a2a;font-weight:700">' + out + "</span>";
		return out;
	},
};
