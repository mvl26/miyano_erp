# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đợt 3: tắt (không xoá) ba Client Script "đồ dùng văn phòng" trên Stock Entry, Stock
Reconciliation và Item của site chính — module đã thay bằng file JS."""

from miyano_erp.miyano_buying_selling.patches.v1_0.tat_script_cu import tat

CLIENT_SCRIPTS = (
	"Stock Entry - Che do do dung van phong",
	"Stock Reconciliation - Che do do dung van phong",
	"Item - Mac dinh do dung van phong",
)


def execute():
	tat((), CLIENT_SCRIPTS)
