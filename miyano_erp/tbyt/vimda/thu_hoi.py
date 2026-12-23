# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Quét trang "Văn bản thu hồi" của VIMDA và ghi vào TBYT VIMDA Recall (chỉ thêm, khóa theo mã hồ sơ).

Hồ sơ bị thu hồi BIẾN MẤT khỏi trang văn bản công bố, và trang thu hồi không có cột số lưu hành: chỉ đối chiếu được
qua MÃ HỒ SƠ đã ghi ở các Kết quả tra trước.

- Lần đầu: quét toàn bộ (~28.600 dòng, 200 dòng/trang), nhớ trang kế tiếp để lượt sau quét tiếp nếu hết giờ.
- Sau đó: quét theo ngày, từ ngày quét gần nhất tới hết hôm nay (bộ lọc "Đến" không tính chính ngày đó, nên đặt
  ngày mai).
"""

from datetime import date, timedelta

DELTA = 200


def _vn(d: date) -> str:
	return d.strftime("%d/%m/%Y")


def _iso(vn: str):
	if not vn:
		return None
	dd, mm, yy = vn.split("/")
	return f"{yy}-{mm}-{dd}"


def ghi_dong(dong: list, ten_luot: str | None) -> list:
	"""Ghi các dòng chưa có. Trả danh sách mã hồ sơ MỚI."""
	import frappe

	moi = []
	for d in dong:
		if not d.ma_ho_so or frappe.db.exists("TBYT VIMDA Recall", {"ma_ho_so": d.ma_ho_so}):
			continue
		frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Recall",
				"ma_ho_so": d.ma_ho_so,
				"thu_tuc": d.thu_tuc,
				"ngay_thu_hoi": _iso(d.ngay_thu_hoi),
				"doanh_nghiep": d.doanh_nghiep,
				"url_chi_tiet": d.url_chi_tiet,
				"url_tep": d.url_tep,
				"luot": ten_luot,
			}
		).insert(ignore_permissions=True)
		moi.append(d.ma_ho_so)
	return moi


def quet(client, ten_luot: str | None, con_gio, hom_nay: date | None = None) -> dict:
	"""Quét một lượt. `con_gio()` trả False khi phải dừng nhận việc mới. Trả {"moi": [...], "trang": n, "xong": bool}."""
	import frappe

	hom_nay = hom_nay or date.today()
	s = frappe.get_single("TBYT VIMDA Settings")
	moi, so_trang = [], 0
	if not s.da_quet_toan_bo:
		trang = max(int(s.trang_quet_toan_bo or 0), 1)
		if trang == 1:
			# mốc bắt đầu quét toàn bộ: lượt quét theo ngày sau đó lấy từ ngày này để bù dòng mới xen vào lúc quét
			frappe.db.set_single_value(
				"TBYT VIMDA Settings", "ngay_quet_gan_nhat", hom_nay - timedelta(days=1)
			)
		while con_gio():
			ds, _ = client.thu_hoi(cur=trang)
			so_trang += 1
			moi += ghi_dong(ds.dong, ten_luot)
			het = not ds.dong or trang * DELTA >= (ds.tong or 0)
			trang += 1
			frappe.db.set_single_value("TBYT VIMDA Settings", "trang_quet_toan_bo", 0 if het else trang)
			if het:
				frappe.db.set_single_value("TBYT VIMDA Settings", "da_quet_toan_bo", 1)
				break
			frappe.db.commit()
		frappe.db.commit()
		s.reload()
		if not s.da_quet_toan_bo:
			return {"moi": moi, "trang": so_trang, "xong": False}
	tu = s.ngay_quet_gan_nhat or (hom_nay - timedelta(days=7))
	tu = tu if isinstance(tu, date) else date.fromisoformat(str(tu))
	trang = 1
	while con_gio():
		ds, _ = client.thu_hoi(tu=_vn(tu), den=_vn(hom_nay + timedelta(days=1)), cur=trang)
		so_trang += 1
		moi += ghi_dong(ds.dong, ten_luot)
		if not ds.dong or trang * DELTA >= (ds.tong or 0):
			frappe.db.set_single_value("TBYT VIMDA Settings", "ngay_quet_gan_nhat", hom_nay)
			frappe.db.commit()
			return {"moi": moi, "trang": so_trang, "xong": True}
		trang += 1
	frappe.db.commit()
	return {"moi": moi, "trang": so_trang, "xong": False}


def ma_ho_so_bi_thu_hoi(ma_ho_so_list: list) -> dict:
	"""{mã hồ sơ: (ngày thu hồi, url)} cho các mã đã có trong bảng thu hồi đã quét."""
	import frappe

	if not ma_ho_so_list:
		return {}
	rows = frappe.get_all(
		"TBYT VIMDA Recall",
		filters={"ma_ho_so": ["in", list(set(ma_ho_so_list))]},
		fields=["ma_ho_so", "ngay_thu_hoi", "url_chi_tiet"],
	)
	return {r.ma_ho_so: (r.ngay_thu_hoi, r.url_chi_tiet) for r in rows}
