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
