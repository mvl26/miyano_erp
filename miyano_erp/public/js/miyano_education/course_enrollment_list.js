// ---- Client Script gốc: Hiển thị percent trên list ----
frappe.listview_settings["Course Enrollment"] = {
	formatters: {
		completion_percent(val) {
			if (!val && val !== 0) return "";

			let percent = parseFloat(val).toFixed(1);

			let color = percent >= 80 ? "#28a745" : percent >= 50 ? "#ffc107" : "#dc3545";

			return `
                <div style="min-width:30px;">
                    <div style="
                        background:#e9ecef;
                        border-radius:6px;
                        height:8px;
                        position:relative;
                    ">
                        <div style="
                            width:${percent}%;
                            background:${color};
                            height:8px;
                            border-radius:6px;
                        "></div>
                    </div>
                    <div style="font-size:11px; margin-top:4px; text-align:right;">
                        ${percent}%
                    </div>
                </div>
            `;
		},
	},
};
