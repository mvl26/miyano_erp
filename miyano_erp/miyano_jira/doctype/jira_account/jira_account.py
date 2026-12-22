# Copyright (c) 2026, Miyano Vietnam and contributors
# For license information, please see license.txt

"""Tài khoản Jira cá nhân: mỗi người dùng ERP một bản ghi (email + API token của chính họ).

Issue tạo từ ERP gọi Jira bằng tài khoản của người bấm nút, nên trên Jira người tạo /
reporter và lịch sử issue ghi đúng người đó thay vì tài khoản chung trong Jira Settings.

- Jira Site URL, project và loại issue mặc định vẫn lấy ở Jira Settings (dùng chung).
- Job nền (kéo issue, kéo trạng thái) không có người bấm nên vẫn dùng tài khoản chung.
- Mỗi người chỉ thấy và sửa được bản ghi của chính mình, kể cả System Manager
  (`query_conditions` / `has_permission` khai trong hooks.py); riêng Administrator thấy hết.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from miyano_erp.miyano_jira.doctype.jira_settings.jira_settings import (
	JiraError,
	get_settings,
	jira_request,
)

DOCTYPE = "Jira Account"
# cùng quy ước với `miyano_erp.access.scope.KHONG_Y_KIEN`
KHONG_Y_KIEN: bool | None = True if int(frappe.__version__.split(".")[0]) >= 16 else None


class JiraAccount(Document):
	def validate(self):
		if self.user != frappe.session.user and frappe.session.user != "Administrator":
			frappe.throw(_("You can only set up a Jira account for yourself."), frappe.PermissionError)
		if self.auth_email:
			self.auth_email = self.auth_email.strip()


class PersonalSettings:
	"""Jira Settings nhưng xác thực bằng email + token của một Jira Account.

	Dùng được ở mọi chỗ đang nhận `settings` (jira_request, issue_url...): thuộc tính nào
	không phải thông tin xác thực thì lấy từ Jira Settings.
	"""

	def __init__(self, settings, account):
		self._settings = settings
		self._account = account
		self.auth_email = account.auth_email
		self.personal = True

	def __getattr__(self, name):
		return getattr(self._settings, name)

	def get(self, key, default=None):
		if key == "auth_email":
			return self.auth_email
		return self._settings.get(key, default)

	def get_password(self, fieldname="api_token", raise_exception=True):
		return self._account.get_password(fieldname, raise_exception=raise_exception)


def has_account(user: str | None = None) -> bool:
	return bool(frappe.db.exists(DOCTYPE, {"user": user or frappe.session.user, "enabled": 1}))


def get_user_settings(user: str | None = None):
	"""Cấu hình để gọi Jira thay mặt `user`: tài khoản cá nhân nếu có, không thì tài khoản chung.

	Jira Settings bật "Require Personal Account" thì người chưa khai tài khoản bị từ chối.
	"""
	settings = get_settings()
	user = user or frappe.session.user
	name = frappe.db.get_value(DOCTYPE, {"user": user, "enabled": 1})
	if name:
		return PersonalSettings(settings, frappe.get_doc(DOCTYPE, name))
	if settings.get("require_personal_account"):
		frappe.throw(
			_(
				"You have not set up a personal Jira account. Go to Jira Account and enter your email and API token."
			),
			JiraError,
		)
	return settings


@frappe.whitelist(methods=["POST"])
def test_connection(name: str):
	"""Gọi /myself bằng token cá nhân; ghi kết quả vào chính bản ghi Jira Account."""
	account = frappe.get_doc(DOCTYPE, name)
	account.check_permission("write")
	settings = PersonalSettings(get_settings(), account)

	try:
		me = jira_request("GET", "/rest/api/3/myself", settings=settings)
	except JiraError as e:
		_save_status(account, f"Lỗi: {e}", None)
		frappe.db.commit()  # giữ trạng thái lỗi dù request bị rollback
		raise

	connected_as = f"{me.get('displayName')} <{me.get('emailAddress') or account.auth_email}>"
	_save_status(account, "Đã kết nối", connected_as)
	return {"display_name": me.get("displayName"), "account_id": me.get("accountId")}


def _save_status(account, status: str, connected_as: str | None):
	account.db_set(
		{"connection_status": status[:140], "connected_as": connected_as, "last_tested": now_datetime()},
		update_modified=False,
	)


# ---------------------------------------------------------------------------
# phân quyền: mỗi người chỉ thấy bản ghi của mình (hooks.py)


def query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	return f"`tabJira Account`.`user` = {frappe.db.escape(user, percent=False)}"


def has_permission(
	doc, ptype: str | None = None, user: str | None = None, debug: bool = False
) -> bool | None:
	"""False khi bản ghi của người khác; còn lại để quyền theo vai trò quyết định.

	"Không ý kiến" là None trên frappe v15 nhưng phải là True trên v16 (v16 coi None là từ chối).
	"""
	user = user or frappe.session.user
	# bản ghi mới chưa có user: validate() chặn khai hộ
	if user == "Administrator" or not doc.get("user") or doc.user == user:
		return KHONG_Y_KIEN
	return False
