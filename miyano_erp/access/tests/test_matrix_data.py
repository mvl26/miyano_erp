"""Coverage gate — the real matrix fragments must validate with zero errors against the real site."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.access.permissions.cells import parse_cell
from miyano_erp.access.permissions.matrix import load_matrix
from miyano_erp.access.permissions.site import SiteInfo
from miyano_erp.access.permissions.validate import validate

# DocTypes hooked by another access hook (not H8): H1 scopes Contract by party_type, not by [e]/[d].
# Daily Uniform 5S Check: Miyano Office limits staff to their own checks (was a Permission Query
# Server Script on the source site).
OTHER_HOOK_OWNERS = {"Contract", "Daily Uniform 5S Check"}


class TestMatrixData(FrappeTestCase):
	SHOW_TRANSACTION_COMMIT_WARNINGS = True

	def test_real_matrix_has_no_errors(self):
		p = validate(load_matrix(), SiteInfo.from_db())
		self.assertEqual(p.errors, [], "\n".join(p.errors))

	def test_data_import_log_roles_match_importers(self):
		m = load_matrix()
		importers = {
			code
			for entry in m.doctypes.values()
			for code, cell in entry.perms.items()
			if any("import" in ptypes for ptypes in parse_cell(cell).values())
		}
		log_roles = set(m.doctypes["Data Import Log"].perms) - {"SYS"}
		self.assertEqual(log_roles, importers)

	def test_every_scoped_doctype_is_hooked(self):
		"""hooks.py lists H8 by hand (it must not import miyano_erp.access) — keep it equal to the matrix."""
		from miyano_erp import hooks
		from miyano_erp.access.scope import ref_field, scoped_doctypes

		scoped = set(scoped_doctypes())
		# Chỉ dò trường trên DocType có trên site ("Business Trip" không có trong hrms gốc).
		unresolved = sorted(dt for dt in scoped if frappe.db.exists("DocType", dt) and ref_field(dt) is None)
		self.assertEqual(unresolved, [], "DocType có [e]/[d] nhưng không có trường Employee/Department")
		for name, method in (
			("has_permission", "miyano_erp.access.scope.has_permission"),
			("permission_query_conditions", "miyano_erp.access.scope.query_conditions"),
		):
			hooked = {dt for dt, value in getattr(hooks, name).items() if value == method}
			# DocTypes owned by another access hook, listed on purpose: H1 scopes Contract by party_type
			self.assertEqual(
				{dt for dt, value in getattr(hooks, name).items() if value != method} - OTHER_HOOK_OWNERS,
				set(),
				f"{name}: hook lạ ngoài danh sách",
			)
			self.assertEqual(sorted(scoped - hooked), [], f"{name}: thiếu DocType")
			self.assertEqual(sorted(hooked - scoped), [], f"{name}: thừa DocType")
