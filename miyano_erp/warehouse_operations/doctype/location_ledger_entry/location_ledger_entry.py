import frappe
from frappe import _
from frappe.model.document import Document


class LocationLedgerEntry(Document):
	def on_trash(self):
		frappe.throw(
			_(
				"Location ledger entries cannot be deleted. The ledger is append-only; cancelling a document posts reversing entries."
			)
		)
