// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Quy tắc sinh mã vật tư: Mã nhóm đã lưu thì khóa — nó đã, hoặc sắp, nằm trong mã vật tư.
// Chỉ người được đổi mã vật tư mới mở khóa được (server kiểm lại khi lưu).
frappe.ui.form.on("Item Group", {
	refresh(frm) {
		if (!frappe.boot.miyano_material_code) return;
		const rule_mode = frappe.defaults.get_default("item_naming_by") === "Quy tắc mã vật tư";
		const locked = rule_mode && !frm.is_new() && !!frm.doc.item_group_code;
		frm.set_df_property("item_group_code", "read_only", locked ? 1 : 0);
		if (!locked) return;

		const name = frm.doc.name;
		frappe
			.call("miyano_erp.miyano_material_code.item_code_rule.may_change_codes")
			.then((r) => {
				if (!r.message || frm.doc.name !== name) return;
				frm.add_custom_button(__("Đổi mã nhóm (Change Item Group Code)"), () => {
					frm.set_df_property("item_group_code", "read_only", 0);
				});
			});
	},
});
