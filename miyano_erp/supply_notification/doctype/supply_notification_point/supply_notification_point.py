# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Một điểm thông báo — toàn bộ nghiệp vụ của một loại thư nằm trong bản ghi này.

Vì nghiệp vụ tự cấu hình nên phần lớn giá trị của file này nằm ở **kiểm tra khi
lưu** (V1-V8 của BA mục 6.4): bắt lỗi ngay trên form, bằng tiếng Việt, có gợi ý —
thay vì để sai sót âm thầm biến thành thư gửi nhầm hay thư không bao giờ gửi.

Tham chiếu: docs/superpowers/specs/2026-09-23-thong-bao-tu-thiet-lap-design.md muc 3.2, 5.
"""

import difflib

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from miyano_erp.dich import N_
from miyano_erp.supply_notification import conditions, constants, context, registry

CONTENT_FIELDS = (
	("subject_template", N_("Title")),
	("body_template", N_("Email Body")),
	("inapp_template", N_("In-App Notification Text")),
	("external_subject_template", N_("Subject (External)")),
	("external_body_template", N_("Email Body (External)")),
)

EXTERNAL_CONTENT_FIELDS = ("external_subject_template", "external_body_template")

#: Dấu vết của đường dẫn nội bộ trong nội dung gửi ra ngoài (kiểm V4).
INTERNAL_URL_MARKERS = ("/app/", "/desk#", "get_url_to_form")


class SupplyNotificationPoint(Document):
	def validate(self):
		self._set_defaults()
		self._validate_reference_doctype()  # V8
		self._validate_trigger_parameters()  # V7
		self._validate_conditions()  # V3
		self._validate_templates()  # V1, V2
		self._validate_external_content()  # V4
		self._validate_external_email_fields()
		self._validate_print_format()  # V6
		self._validate_channels()  # V5
		self._warn()

	def on_update(self):
		registry.clear_cache()

	def after_delete(self):
		registry.clear_cache()

	def on_trash(self):
		if self.is_seed:
			frappe.throw(
				_(
					"{0} is a system default point. Disable it instead of deleting it to keep its history."
				).format(self.name)
			)

		if frappe.db.exists("Supply Notification Dispatch Log", {"point": self.name}):
			frappe.throw(
				_(
					"Point {0} already has a sending history. Disable it instead of deleting it to keep the audit trail."
				).format(self.name)
			)

	# --- chuẩn hoá -------------------------------------------------------

	def _set_defaults(self):
		if self.is_new() and not self.subject_prefix:
			from miyano_erp.supply_notification.doctype.supply_notification_settings.supply_notification_settings import (
				get_settings,
			)

			self.subject_prefix = get_settings().default_subject_prefix or constants.DEFAULT_PREFIX

		if self.trigger_event != constants.DATE_REMINDER:
			# Ô mốc nhắc có giá trị mặc định trên form; điểm không phải loại nhắc
			# theo ngày mà giữ lại giá trị đó chỉ làm người đọc cấu hình hiểu nhầm.
			self.reminder_offsets = ""
			self.date_field = None

	def reminder_offset_list(self) -> list[int]:
		"""Mốc nhắc đã chuẩn hoá: `-7, -3, -1` → [-7, -3, -1]."""
		offsets = []
		for part in (self.reminder_offsets or "").replace(";", ",").split(","):
			part = part.strip()
			if not part:
				continue
			try:
				offsets.append(int(part))
			except ValueError:
				frappe.throw(
					_("Reminder offset '{0}' is not a number. Valid examples: -7, -3, -1 or +1, +7.").format(
						part
					)
				)
		return offsets

	# --- V8 ---------------------------------------------------------------

	def _validate_reference_doctype(self):
		if not self.reference_doctype:
			return

		if self.reference_doctype in constants.BLOCKED_DOCTYPES:
			frappe.throw(
				_("Notifications cannot be set on {0} — it is a system or log document.").format(
					_(self.reference_doctype)
				)
			)

		meta = frappe.get_meta(self.reference_doctype)
		if meta.istable:
			frappe.throw(
				_("{0} is a child table; notifications cannot be set on it directly.").format(
					_(self.reference_doctype)
				)
			)
		if meta.issingle:
			frappe.throw(
				_("{0} is a settings record; notifications cannot be set on it.").format(
					_(self.reference_doctype)
				)
			)

	# --- V7 ---------------------------------------------------------------

	def _validate_trigger_parameters(self):
		if not self.reference_doctype:
			return

		meta = frappe.get_meta(self.reference_doctype)

		if self.trigger_event == constants.VALUE_CHANGE:
			self._require_field(meta, "watch_field", _("Select the field to watch for changes."))

		elif self.trigger_event == constants.WORKFLOW_TRANSITION:
			if not self.workflow_state:
				frappe.throw(_("Select the target approval state."))
			if not frappe.db.exists("Workflow", {"document_type": self.reference_doctype, "is_active": 1}):
				frappe.throw(
					_("{0} has no active approval Workflow, so there is no state to trigger on.").format(
						_(self.reference_doctype)
					)
				)

		elif self.trigger_event == constants.DATE_REMINDER:
			self._require_field(meta, "date_field", _("Select the date field for reminders."))
			if not self.reminder_offset_list():
				frappe.throw(_("Enter at least one reminder offset, e.g. -7, -3, -1."))

		elif self.trigger_event == constants.MANUAL and not self.button_label:
			frappe.throw(_('Set a label for the button on the document, e.g. "Send to Supplier".'))

		if self.trigger_event in (constants.SUBMIT, constants.CANCEL) and not meta.is_submittable:
			frappe.throw(
				_("{0} is not a submittable document, so it has no Submit / Cancel trigger.").format(
					_(self.reference_doctype)
				)
			)

	def _require_field(self, meta, fieldname: str, message: str):
		value = self.get(fieldname)
		if not value:
			frappe.throw(message)
		self._assert_field_exists(meta, value, self.meta.get_label(fieldname))

	def _assert_field_exists(self, meta, fieldname: str, label: str):
		if meta.has_field(fieldname):
			return
		frappe.throw(
			_("{0}: field {1} does not exist on {2}.{3}").format(
				label, fieldname, _(self.reference_doctype), _suggestion(meta, fieldname)
			)
		)

	# --- V3 ---------------------------------------------------------------

	def _validate_conditions(self):
		if not self.reference_doctype:
			return

		meta = frappe.get_meta(self.reference_doctype)

		for row in self.conditions or []:
			table, fieldname = conditions.split_fieldname(row.fieldname)
			target_meta = meta

			if table:
				parent_df = meta.get_field(table)
				if not parent_df or parent_df.fieldtype not in ("Table", "Table MultiSelect"):
					frappe.throw(
						_("Condition row {0}: {1} is not a child table of {2}.").format(
							row.idx, table, _(self.reference_doctype)
						)
					)
				target_meta = frappe.get_meta(parent_df.options)

			if not target_meta.has_field(fieldname):
				frappe.throw(
					_("Condition row {0}: field {1} does not exist on {2}.{3}").format(
						row.idx, fieldname, _(target_meta.name), _suggestion(target_meta, fieldname)
					)
				)

			if row.operator not in conditions.OPERATORS:
				frappe.throw(_("Condition row {0}: invalid operator.").format(row.idx))

			if row.operator in conditions.VALUELESS_OPERATORS:
				row.value = ""
			elif not (row.value or "").strip():
				frappe.throw(_("Condition row {0}: comparison value is missing.").format(row.idx))
			else:
				self._validate_condition_value(target_meta, row)

	def _validate_condition_value(self, meta, row):
		df = meta.get_field(conditions.split_fieldname(row.fieldname)[1])
		if not df or df.fieldtype != "Select" or not df.options:
			return

		allowed = [option.strip() for option in df.options.split("\n") if option.strip()]
		values = (
			conditions.split_values(row.value)
			if row.operator in (conditions.IN, conditions.NOT_IN)
			else [row.value.strip()]
		)

		for value in values:
			if value not in allowed:
				frappe.throw(
					_("{0} has no value '{1}'. Choose one of: {2}").format(
						_(df.label or df.fieldname), value, ", ".join(allowed)
					)
				)

	# --- V1, V2 -----------------------------------------------------------

	def _validate_templates(self):
		if not self.reference_doctype:
			return

		meta = frappe.get_meta(self.reference_doctype)
		known = set(context.BUILTIN_VARIABLES) | set(context.TEMPLATE_FUNCTIONS)

		for fieldname, label in CONTENT_FIELDS:
			template = self.get(fieldname)
			if not template:
				continue

			context.validate_syntax(template, _(label))

			for method in context.methods_called(template):
				frappe.throw(
					_("{0}: templates may only read document data and cannot call function {1}().").format(
						_(label), method
					)
				)

			for name in context.variables_used(template) - known:
				frappe.throw(
					_(
						"{0}: variable {1} does not exist. Use the Insert Field button to insert the correct name."
					).format(_(label), name)
				)

			for name in context.fields_used(template):
				if meta.has_field(name) or name in ("name", "owner", "doctype", "creation", "modified"):
					continue
				frappe.throw(
					_("{0}: field {1} does not exist on {2}.{3}").format(
						_(label), name, _(self.reference_doctype), _suggestion(meta, name)
					)
				)

	# --- V4 ---------------------------------------------------------------

	def _validate_external_content(self):
		for fieldname in EXTERNAL_CONTENT_FIELDS:
			template = self.get(fieldname) or ""
			if not template:
				continue

			for marker in INTERNAL_URL_MARKERS:
				if marker in template:
					frappe.throw(
						_("Emails to suppliers/customers must not contain internal links ({0}).").format(
							marker
						)
					)

			for block in context.INTERNAL_ONLY_BLOCKS:
				if block in context.variables_used(template) or f"{block}(" in template:
					frappe.throw(
						_(
							"Block {0} is for internal emails only and cannot be placed in external content."
						).format(block)
					)

			self._validate_external_snippets(template)

	def _validate_external_email_fields(self):
		# Gõ nhầm tên trường thì lúc gửi chỉ âm thầm không thấy email — chặn ngay khi lưu.
		if not self.reference_doctype:
			return

		meta = frappe.get_meta(self.reference_doctype)
		label = self.meta.get_label("external_email_fields")
		for row in self.external_email_fields or []:
			self._assert_field_exists(meta, row.fieldname, label)

	def _validate_external_snippets(self, template: str):
		from miyano_erp.supply_notification.doctype.supply_notification_snippet.supply_notification_snippet import (
			snippet_names_in,
		)

		for name in snippet_names_in(template):
			if not frappe.db.exists("Supply Notification Snippet", name):
				frappe.throw(_("There is no snippet named '{0}'.").format(name))

			scope = frappe.db.get_value("Supply Notification Snippet", name, "scope")
			if scope == "Nội bộ":
				frappe.throw(
					_("Snippet '{0}' is internal-only and cannot be inserted into external emails.").format(
						name
					)
				)

	# --- V6, V5 -----------------------------------------------------------

	def _validate_print_format(self):
		if not self.attach_pdf:
			self.print_format = None
			self.require_pdf = 0
			return

		if not self.print_format:
			frappe.throw(_("When PDF attachment is enabled, a Print Format must be selected."))

		doc_type = frappe.db.get_value("Print Format", self.print_format, "doc_type")
		if doc_type != self.reference_doctype:
			frappe.throw(
				_("Print Format {0} is for {1} and cannot be used for {2}.").format(
					self.print_format, doc_type, _(self.reference_doctype)
				)
			)

	def has_internal_recipients(self) -> bool:
		return bool(
			self.departments
			or self.users
			or self.recipient_groups
			or self.user_fields
			or self.notify_owner
			or self.notify_triggering_user
		)

	def has_external_recipients(self) -> bool:
		return bool(
			self.external_party_contact
			or self.external_email_fields
			or (self.external_fixed_emails or "").strip()
			or self.external_groups
		)

	def _validate_channels(self):
		if not self.enabled:
			return

		if not (self.send_email or self.send_inapp or self.notify_external):
			frappe.throw(_("An enabled point must have at least one sending channel turned on."))

		if (self.send_email or self.send_inapp) and not self.has_internal_recipients():
			frappe.throw(_("An internal channel is enabled but no recipients are selected."))

		if self.notify_external and not self.has_external_recipients():
			frappe.throw(_("External email is enabled but no external recipient source is selected."))

		if self.notify_external and not (self.external_subject_template or self.subject_template):
			frappe.throw(_("The external email has no subject."))

	# --- cảnh báo không chặn ---------------------------------------------

	def _warn(self):
		from miyano_erp.supply_notification.doctype.supply_notification_settings.supply_notification_settings import (
			get_settings,
		)

		messages = []
		settings = get_settings()

		if settings.test_mode:
			messages.append(
				_("<b>Test Mode</b> is on: all emails will go to {0}.").format(settings.test_email)
			)

		if not settings.enabled:
			messages.append(_("Notifications are <b>disabled globally</b> in Supply Notification Settings."))

		if self.enabled and self.has_value_changed("enabled") and self.trigger_event != constants.MANUAL:
			messages.append(
				_("The newly enabled point will send as soon as the next document meets its conditions.")
			)

		if self.trigger_event == constants.DATE_REMINDER and not cint(
			frappe.db.get_single_value("System Settings", "enable_scheduler")
		):
			messages.append(_("The Scheduler is disabled, so date reminders will not run."))

		messages.extend(self._department_warnings())

		if messages:
			frappe.msgprint("<br>".join(messages), title=_("Note"), indicator="orange", alert=False)

	def _department_warnings(self) -> list[str]:
		from miyano_erp.supply_notification import resolver

		names = [row.department for row in (self.departments or []) if row.department]
		if not names:
			return []

		missing = resolver.employees_without_user(names)
		if not missing:
			return []

		return [
			_(
				"{0} employees in the selected departments have no linked user account and will not receive it: {1}"
			).format(len(missing), ", ".join(sorted(missing)[:10]))
		]


def _suggestion(meta, fieldname: str) -> str:
	"""Gợi ý tên trường gần đúng — phần "Có phải ý bạn là..." của V2/V3."""
	candidates = [df.fieldname for df in meta.fields if df.fieldname]
	close = difflib.get_close_matches(fieldname, candidates, n=1, cutoff=0.6)
	if not close:
		return ""
	return " " + _("Did you mean {0}?").format(close[0])
