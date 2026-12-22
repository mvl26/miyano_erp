// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Trang hướng dẫn một trang (BA mục 6.5): 5 bước tạo điểm, 4 ví dụ hoàn chỉnh,
// và các lỗi thường gặp. Đặt trong hệ thống để người dùng tra ngay lúc đang
// cấu hình, thay vì phải mở file HDSD rời.

frappe.pages["huong_dan_thong_bao"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Notification Setup Guide"),
		single_column: true,
	});

	page.set_secondary_action(__("Notification Point List", null, "miyano_erp"), () =>
		frappe.set_route("List", "Supply Notification Point")
	);

	page.main.html(content());
};

function content() {
	return __(`<div class="guide" style="max-width: 900px">
	<h4>5 steps to create a new notification</h4>
	<ol>
		<li><b>Choose the document and the trigger</b> (tab 2). Example: <i>Purchase Receipt · Submit</i>.</li>
		<li><b>Add conditions</b> if it should fire only in certain cases. Example: <i>Warehouse = Kho Miyano</i>.</li>
		<li><b>Choose the recipients</b> (tab 3), then click <b>Preview Recipients</b> to see the actual list.</li>
		<li><b>Write the subject and email body</b> (tab 5) with the <b>Insert Field / Insert Block / Insert Snippet</b> buttons.</li>
		<li><b>Save → Preview Email with a real document → Send Test to Me</b>; only when all is well, tick <b>Enabled</b>.</li>
	</ol>

	<h4>Four complete examples</h4>
	<table class="table table-bordered">
		<thead><tr><th>Goal</th><th>Configuration</th></tr></thead>
		<tbody>
			<tr>
				<td>Notify the warehouse of a new Sales Order</td>
				<td>Sales Order · Submit · recipients: Warehouse department · email body contains <code>{{ bang_mat_hang() }}</code></td>
			</tr>
			<tr>
				<td>Remind of invoice due dates</td>
				<td>Purchase Invoice · Date Reminder · date field <i>Due Date</i> · offsets <code>-7, -3, -1</code> · condition <i>Outstanding Amount &gt; 0</i></td>
			</tr>
			<tr>
				<td>Notify at an approval step</td>
				<td>Payment Entry · Workflow Transition · select the target state of the active workflow</td>
			</tr>
			<tr>
				<td>Send a Purchase Order to the supplier</td>
				<td>Purchase Order · Manual · button label <i>Send to Supplier</i> · enable only the <i>External Email</i> channel · recipients: supplier contact person · CC: creator</td>
			</tr>
		</tbody>
	</table>

	<h4>Common problems</h4>
	<ul>
		<li><b>A department is selected but nobody receives anything:</b> the employees in that department have no linked user account (<code>user_id</code>). The <i>Preview Recipients</i> button shows how many people were skipped.</li>
		<li><b>The supplier/customer does not receive the email:</b> the party has no contact email. See the <i>Parties Missing Contact Email</i> report.</li>
		<li><b>No emails go out at all:</b> the scheduler is off, or notifications are turned off entirely in <i>Supply Notification Settings</i>.</li>
		<li><b>Emails only go to one unfamiliar address:</b> <b>Test Mode</b> is on in Supply Notification Settings.</li>
		<li><b>A point turned itself off:</b> it exceeded the hourly email cap — see the <i>Pause Reason</i> field on the point.</li>
	</ul>

	<h4>What you can change yourself</h4>
	<p class="text-muted">
		Business users can do these on their own: add points on existing documents, change recipients, change the wording, add conditions,
		change reminder offsets, change the notification sound and reminder time. A developer is needed for a <b>new content block</b> (for example a debt aging table)
		or a trigger type that does not exist yet.
	</p>
</div>`);
}
