# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lấy XML hóa đơn bằng mã tra cứu ghi trong email (MISA meInvoice).

Nhiều nhà cung cấp dùng MISA chỉ gửi mã và link, không đính kèm XML. Mỗi 10 phút, việc nền tìm các thư đó,
tra mã trên trang tra cứu công khai của MISA rồi đính XML vào chính thư. Từ đó đi tiếp như thư có sẵn XML
(hook `File.after_insert` ở `nhan.py`).

Ba điều cố ý:
- Không mở link trong thư. Chỉ lấy mã từ thư; địa chỉ gọi tới là hằng trong code, nên thư giả mạo không
  dẫn máy chủ đi chỗ khác được.
- Chỉ gửi mã tra cứu, không gửi email hay tên công ty, và không báo "đã xem hóa đơn" cho người bán.
- Đi chậm và biết dừng: MISA chặn (HTTP 429) khi tra dồn, và đòi captcha sau vài lần sai mã. Gặp một trong
  hai thì nghỉ, không tìm cách vượt qua.
"""

import html
import re
import time

import frappe
import requests
from frappe.utils import add_days, cint, now_datetime, today

from miyano_erp.miyano_einvoice.dau_vao import doc_xml
from miyano_erp.miyano_einvoice.dau_vao.nhan import cai_dat

DIA_CHI = "https://www.meinvoice.vn/tra-cuu/GetInvoiceDataByTransactionID"

SO_NGAY = 120  # Thư cũ hơn thì không tra nữa.
MOI_LUOT = 5  # 45 lượt trong hai phút là bị chặn (đo ngày 29/12/2026).
GIAN_CACH = 3  # giây, giữa hai lần tra
NGHI_KHI_BI_CHAN = 3600
NGHI_KHI_SAP_CAPTCHA = 24 * 3600
CHO_THU_LAI = (3600, 4 * 3600, 12 * 3600, 24 * 3600, 48 * 3600)  # hết danh sách thì thôi

_KHOA_NGHI = "hddt_dau_vao_tra_cuu_nghi"
_KHOA_MA = "hddt_dau_vao_tra_cuu_ma"

_MA_TRONG_LINK = re.compile(
	r"meinvoice\.vn/tra-cuu/?\?(?:[^\s\"'<>]*&)?sc=([A-Za-z0-9_]{8,40})", re.IGNORECASE
)
_MA_TRONG_CHU = re.compile(
	r"meinvoice\.vn/tra-cuu\b.{0,60}?\bmã(?:\s+(?:số|tra cứu))*\s*:?\s*([A-Z0-9_]{8,40})\b", re.DOTALL
)
# Thay bằng dấu cách: bỏ hẳn thẻ thì mã dính liền chữ đứng sau.
_THE_HTML = re.compile(r"<[^>]*>")


class BiChan(Exception):
	"""Trang tra cứu không cho tra tiếp lúc này."""


def ma_trong_thu(noi_dung):
	"""Mã tra cứu MISA trong nội dung thư (HTML hoặc chữ); None nếu không có."""
	noi_dung = html.unescape(noi_dung or "")
	khop = _MA_TRONG_LINK.search(noi_dung) or _MA_TRONG_CHU.search(_THE_HTML.sub(" ", noi_dung))
	return khop.group(1) if khop else None


def tai_xml_con_thieu():
	"""Việc nền mỗi 10 phút. Trả số thư đã đính được XML."""
	cd = cai_dat()
	if not cd.bat or not cd.tra_ma or frappe.cache.get_value(_KHOA_NGHI, expires=True):
		return 0

	da_tra = da_dinh = 0
	for thu in _thu_thieu_xml(cd.hop_thu):
		ma = ma_trong_thu(thu.content)
		if not ma or not _den_luot(ma):
			continue
		if da_tra >= MOI_LUOT:
			break
		if da_tra:
			time.sleep(GIAN_CACH)
		da_tra += 1
		try:
			xml = _tra(ma)
		except BiChan as e:
			frappe.cache.set_value(_KHOA_NGHI, 1, expires_in_sec=e.args[0])
			break
		except requests.RequestException:
			# Mất mạng hoặc MISA đang hỏng: không phải lỗi của mã, lượt sau tra lại.
			break
		if xml and doc_xml.doc(xml):
			_dinh_vao_thu(thu.name, ma, xml)
			frappe.cache.hdel(_KHOA_MA, ma)
			da_dinh += 1
		else:
			_hen_lai(ma)
	return da_dinh


def _thu_thieu_xml(hop_thu):
	"""Thư mới trước: hóa đơn vừa về không phải chờ thư cũ."""
	return frappe.db.sql(
		"""
		select c.name, c.content
		from `tabCommunication` c
		where c.email_account = %s and c.sent_or_received = 'Received'
			and c.communication_date >= %s and c.content like '%%meinvoice.vn/tra-cuu%%'
			and not exists (
				select 1 from `tabFile` f
				where f.attached_to_doctype = 'Communication' and f.attached_to_name = c.name
					and lower(f.file_name) like '%%.xml'
			)
		order by c.communication_date desc
		""",
		(hop_thu, add_days(today(), -SO_NGAY)),
		as_dict=True,
	)


def _tra(ma):
	"""XML của hóa đơn; None khi MISA chưa trả được. Ném `BiChan` khi phải nghỉ."""
	tra_loi = requests.post(DIA_CHI, data={"transactionID": ma}, timeout=30, allow_redirects=False)
	if tra_loi.status_code >= 500:
		raise requests.HTTPError(f"MISA trả mã {tra_loi.status_code}")
	try:
		kq = tra_loi.json() if tra_loi.status_code == 200 else None
	except ValueError:
		kq = None
	if not isinstance(kq, dict):
		raise BiChan(NGHI_KHI_BI_CHAN)

	if kq.get("success"):
		return kq.get("data")
	if "InvalidTransactionID" in str(kq.get("errorCode")):
		_bo_ma(ma)
		# `customData` là số lần sai mã liên tiếp; trang hiện captcha khi quá 2.
		if cint(kq.get("customData")) >= 2:
			raise BiChan(NGHI_KHI_SAP_CAPTCHA)
	return None


def _dinh_vao_thu(thu, ma, xml):
	tep = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"meinvoice_{ma}.xml",
			"attached_to_doctype": "Communication",
			"attached_to_name": thu,
			"is_private": 1,
			"content": xml.encode("utf-8"),
		}
	)
	tep.insert(ignore_permissions=True)


# --- Mã chưa tra được -----------------------------------------------------------------------------
# Lưu ở Redis: mất thì chỉ tra lại từ đầu, nên không cần bảng riêng. Mã không bao giờ tra được vẫn hiện ở
# email 07:30 "thư không có XML đọc được".


def _den_luot(ma):
	nho = frappe.cache.hget(_KHOA_MA, ma)
	return not nho or (nho["lan"] <= len(CHO_THU_LAI) and now_datetime().timestamp() >= nho["sau"])


def _hen_lai(ma):
	lan = (frappe.cache.hget(_KHOA_MA, ma) or {"lan": 0})["lan"] + 1
	cho = CHO_THU_LAI[min(lan, len(CHO_THU_LAI)) - 1]
	frappe.cache.hset(_KHOA_MA, ma, {"lan": lan, "sau": now_datetime().timestamp() + cho})


def _bo_ma(ma):
	frappe.cache.hset(_KHOA_MA, ma, {"lan": len(CHO_THU_LAI) + 1, "sau": 0})
