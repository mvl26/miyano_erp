# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tra MỘT số lưu hành trên VIMDA và ghi MỘT Kết quả tra (TBYT VIMDA Check). Thiết kế bản 2, mục 2.3.

1. Chuẩn hóa số, nhận loại theo hậu tố.
2. GET theo phần chữ số; chỉ lấy dòng ĐÚNG NGUYÊN số (giữ hậu tố tỉnh, PCBA/PCBB). Không thấy: tra lại một lần
   bằng nguyên số đã chuẩn hóa.
3. Vẫn không thấy: lấy mã hồ sơ đã biết từ các Kết quả tra trước, đối chiếu bảng thu hồi đã quét, rồi trang thu hồi.
4. Có cập nhật: qua trang lịch sử, lấy bản mới nhất. Mở trang chi tiết của bản đó.
5. Tải tệp (kết quả mọi bản, phụ lục, chứng từ cốt lõi); đọc phụ lục: đọc thẳng → Claude (có kiểm chứng) → cờ
   "Cần đọc file gốc" nếu là ảnh scan.
6. Ghi Kết quả tra cùng tệp bằng chứng. Không ghi gì lên Số lưu hành hay mặt hàng.

VIMDA lỗi / dữ liệu thiếu: ghi kết quả kỹ thuật tương ứng, không kết luận gì về số. Bị chặn: ném BiChan lên lượt.
"""

import hashlib
import json

import frappe
from frappe.model.naming import make_autoname
from frappe.utils import now_datetime

from miyano_erp.tbyt.vimda import pages, phu_luc, so_luu_hanh, tep, thu_hoi
from miyano_erp.tbyt.vimda.client import BiChan, LoiVIMDA

TIM_THAY = "Tìm thấy"
KHONG_THAY = "Không tìm thấy"
DA_THU_HOI = "Đã thu hồi"
LOI_VIMDA = "Lỗi VIMDA"
THIEU = "Dữ liệu thiếu"
CLAUDE_LOI = "Claude lỗi"

TRUONG_VAN_TAY = [
	"trang_thai_vimda",
	"ma_ho_so",
	"lan_cap_nhat",
	"loai_tbyt",
	"ten_tbyt",
	"chung_loai",
	"ma_san_pham",
	"quy_cach",
	"co_so_san_xuat",
	"dia_chi_san_xuat",
	"chu_so_huu_tbyt",
	"doanh_nghiep",
	"da_thu_hoi",
]
NHAN_PHU_LUC = {
	"chung_loai": "Chủng loại",
	"ma_san_pham": "Mã sản phẩm",
	"co_so_san_xuat": "Tên cơ sở sản xuất",
	"dia_chi_san_xuat": "Địa chỉ cơ sở sản xuất",
}


def _ngay(vn: str):
	try:
		dd, mm, yy = vn.split("/")
		return f"{yy}-{mm}-{dd}"
	except (ValueError, AttributeError):
		return None


def ma_ho_so_da_biet(ma: str) -> str:
	"""Mã hồ sơ ghi ở Kết quả tra "Tìm thấy" gần nhất của bản ghi Số lưu hành."""
	r = frappe.get_all(
		"TBYT VIMDA Check",
		filters={"marketing_authorization": ma, "ket_qua": TIM_THAY, "ma_ho_so": ["is", "set"]},
		fields=["ma_ho_so"],
		order_by="creation desc",
		limit=1,
	)
	return r[0].ma_ho_so if r else ""


def _tep_da_tai(ma: str) -> dict:
	rows = frappe.db.sql(
		"""
		select f.file_id, f.file, f.sha256, f.kich_thuoc, f.so_trang, f.la_scan
		from `tabTBYT VIMDA Check File` f join `tabTBYT VIMDA Check` c on c.name = f.parent
		where c.marketing_authorization = %s and f.trang_thai_tai = 'Đã tải' and ifnull(f.file_id, '') != ''
		order by c.creation""",
		ma,
		as_dict=True,
	)
	return {r.file_id: (r.file, r.sha256, r.kich_thuoc, r.so_trang, r.la_scan) for r in rows}


def van_tay(doc: dict) -> str:
	goc = {k: str(doc.get(k) or "") for k in TRUONG_VAN_TAY}
	goc["dong_phu_luc"] = sorted(
		"|".join(
			str(d.get(k) or "")
			for k in ("ten_tbyt", "chung_loai", "ma_san_pham", "quy_cach", "co_so_san_xuat")
		)
		for d in doc.get("dong_phu_luc") or []
	)
	goc["tep"] = sorted(
		t["sha256"]
		for t in doc.get("tep") or []
		if t.get("sha256") and t.get("ma_chung_tu") in ("CBTC", "SLH", "PHULUC")
	)
	return hashlib.sha256(json.dumps(goc, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _so_voi_truoc(doc: dict) -> None:
	truoc = frappe.get_all(
		"TBYT VIMDA Check",
		filters={
			"marketing_authorization": doc["marketing_authorization"],
			"ket_qua": ["in", [TIM_THAY, DA_THU_HOI, CLAUDE_LOI]],
		},
		fields=["name", "dau_van_tay", *TRUONG_VAN_TAY],
		order_by="creation desc",
		limit=1,
	)
	if not truoc:
		return
	t = truoc[0]
	doc["kiem_truoc"] = t.name
	if t.dau_van_tay != doc["dau_van_tay"]:
		doi = [k for k in TRUONG_VAN_TAY if str(t.get(k) or "") != str(doc.get(k) or "")]
		doc["truong_doi"] = ", ".join(doi) or "phụ lục hoặc tệp"


def _ghi(doc: dict, ten: str | None = None) -> str:
	doc["doctype"] = "TBYT VIMDA Check"
	doc.setdefault("thoi_diem", now_datetime())
	if doc.get("ket_qua") in (TIM_THAY, DA_THU_HOI, CLAUDE_LOI):
		doc["dau_van_tay"] = van_tay(doc)
		_so_voi_truoc(doc)
	d = frappe.get_doc(doc)
	d.insert(ignore_permissions=True, set_name=ten)
	return d.name


def tra_mot_so(
	client, ma: str, kieu: str, ten_luot: str | None = None, dung_claude: bool = True, goi_claude=None
) -> str:
	"""Tra bản ghi Số lưu hành `ma`. Trả tên Kết quả tra. BiChan ném lên (lượt dừng, không ghi kết quả)."""
	so = frappe.db.get_value("TBYT Marketing Authorization", ma, "so_luu_hanh") or ""
	sl = so_luu_hanh.phan_tich(so)
	goc = {
		"marketing_authorization": ma,
		"so_da_tra": so[:140],
		"so_chuan_hoa": sl.chuan[:140],
		"loai_so": sl.loai,
		"kieu": kieu,
		"luot": ten_luot,
	}
	nhat_ky = {"canh_bao": list(sl.canh_bao), "yeu_cau": []}
	dau = client.so_yeu_cau

	def xong(ket_qua: str, thong_bao: str = "", ten: str | None = None, **them) -> str:
		nhat_ky["so_yeu_cau"] = client.so_yeu_cau - dau
		return _ghi(
			{
				**goc,
				**them,
				"ket_qua": ket_qua,
				"thong_bao": thong_bao[:1000],
				"nhat_ky": json.dumps(nhat_ky, ensure_ascii=False, indent=1),
			},
			ten,
		)

	if not sl.tra_duoc:
		return xong(KHONG_THAY, "không có phần chữ số để tra: " + "; ".join(sl.canh_bao))
	try:
		ds, ph = client.tim(sl.phan_so)
		goc["url_ket_qua"] = ph.url
		dong = [d for d in ds.dong if so_luu_hanh.cung_so(d.so, sl.chuan)]
		if not dong and "DKLH" in sl.chuan:
			sl2 = so_luu_hanh.phan_tich(so, sua_loi_go=True)
			dong = [d for d in ds.dong if so_luu_hanh.cung_so(d.so, sl2.chuan)]
			nhat_ky["canh_bao"] += list(sl2.canh_bao)
		if not dong and ds.tong and ds.tong > len(ds.dong):
			nhat_ky["canh_bao"].append(f"phần số có {ds.tong} kết quả, trang 1 có {len(ds.dong)}")
		if not dong and sl.chuan != sl.phan_so:
			ds2, ph2 = client.tim(sl.chuan)  # tra lại một lần bằng nguyên số (TC-15)
			nhat_ky["yeu_cau"].append(ph2.url)
			dong = [d for d in ds2.dong if so_luu_hanh.cung_so(d.so, sl.chuan)]
	except BiChan:
		raise
	except pages.DuLieuThieu as e:
		return xong(THIEU, f"trang kết quả: {e}")
	except LoiVIMDA as e:
		return xong(LOI_VIMDA, str(e))

	if len(dong) > 1:
		return xong(THIEU, f"{len(dong)} hồ sơ cùng số {sl.chuan}: " + ", ".join(d.ma_ho_so for d in dong))
	if not dong:
		return _khong_thay(client, ma, xong)
	d = dong[0]
	goc.update(
		{
			"ma_ho_so": d.ma_ho_so,
			"ho_so_id": d.ho_so_id,
			"trang_thai_vimda": d.trang_thai,
			"thu_tuc": d.thu_tuc,
			"ngay_cong_bo": _ngay(d.ngay_cong_bo),
			"doanh_nghiep": d.doanh_nghiep,
			"ten_tbyt": d.ten_tbyt,
		}
	)
	try:
		if d.da_cap_nhat and d.url_lich_su:
			ban, _ = client.lich_su(d.url_lich_su)
		else:
			ban = [pages.BanCapNhat("Cấp mới", d.so, d.ma_ho_so, d.trang_thai, d.url_chi_tiet, d.url_tep)]
		ban = sorted(ban, key=lambda b: b.thu_tu)
		moi = ban[-1]
		if not moi.url_chi_tiet:
			return xong(THIEU, "bản mới nhất không có liên kết chi tiết")
		ct, ph_ct = client.chi_tiet(moi.url_chi_tiet)
	except BiChan:
		raise
	except pages.DuLieuThieu as e:
		return xong(THIEU, f"lịch sử/chi tiết: {e}")
	except LoiVIMDA as e:
		return xong(LOI_VIMDA, str(e))

	goc.update(
		{
			"lan_cap_nhat": moi.lan,
			"so_ban_cap_nhat": len(ban),
			"url_chi_tiet": ph_ct.url,
			"loai_tbyt": ct.loai,
			"ten_tbyt": ct.ten_tbyt or goc.get("ten_tbyt"),
			"chung_loai": ct.chung_loai,
			"ma_san_pham": ct.ma_san_pham,
			"quy_cach": ct.quy_cach,
			"co_so_san_xuat": ct.co_so_san_xuat,
			"dia_chi_san_xuat": ct.dia_chi_san_xuat,
			"chu_so_huu_tbyt": ct.chu_so_huu,
			"dia_chi_chu_so_huu": ct.dia_chi_chu_so_huu,
			"vi_tri_phu_luc": ", ".join(
				n for k, n in NHAN_PHU_LUC.items() if "Theo phụ lục" in (ct.truong.get(n) or "")
			),
		}
	)
	if not ct.loai:
		nhat_ky["canh_bao"].append("trang chi tiết không ghi loại A/B/C/D")

	ten = make_autoname("TBYT-VC-.YYYY.-.######", "TBYT VIMDA Check")
	ds_tep = tep.chon_tep(ct, ban, ct.loai, sl.loai)
	tep.tai_va_luu(client, ds_tep, ten, sl.chuan, _tep_da_tai(ma))  # BiChan ném lên
	ket_qua, thong_bao = TIM_THAY, ""
	dong_pl, can_doc = _doc_phu_luc(ds_tep, ct, dung_claude, goi_claude, nhat_ky)
	if isinstance(dong_pl, phu_luc.ClaudeLoi):
		ket_qua, thong_bao, dong_pl = CLAUDE_LOI, str(dong_pl), []
	loi_tai = [t for t in ds_tep if t.trang_thai_tai == "Lỗi tải" and not t.khong_luu]
	khong_luu = [t for t in ds_tep if t.khong_luu]
	if loi_tai:
		thong_bao = (
			thong_bao + "; " if thong_bao else ""
		) + f"{len(loi_tai)} tệp lỗi tải, lượt đêm sẽ tải lại"
	if khong_luu:
		thong_bao = (
			thong_bao + "; " if thong_bao else ""
		) + f"{len(khong_luu)} tệp ERP không cho lưu (xem Ghi chú ở bảng Tệp), mở tệp gốc trên VIMDA theo URL"
		if any(t.la_ket_qua or t.la_phu_luc for t in khong_luu):
			can_doc = True
	return xong(
		ket_qua,
		thong_bao,
		ten,
		can_doc_file_goc=1 if can_doc else 0,
		dong_phu_luc=dong_pl,
		tep=[t.dong() for t in ds_tep],
	)


def _doc_phu_luc(ds_tep: list, ct, dung_claude: bool, goi_claude, nhat_ky: dict):
	"""(dòng phụ lục, cần đọc file gốc). Lỗi Claude trả về dưới dạng ClaudeLoi ở vị trí dòng."""
	nguon = [t for t in ds_tep if t.la_phu_luc and t.pdf] or [t for t in ds_tep if t.la_ket_qua and t.pdf][
		-1:
	]
	dong = []
	for t in nguon:
		for d in t.pdf.dong:
			x = d.dict()
			x["tep_nguon"] = t.ten_goc
			dong.append(x)
	can_doc = any(t.pdf.la_scan for t in nguon)
	if any(phu_luc.tro_sang_noi_khac(x) for x in dong):
		nhat_ky["canh_bao"].append("bảng kê chỉ trỏ sang tài liệu khác (vd. phụ lục kết quả phân loại)")
		return dong, True
	if dong or not ct.theo_phu_luc:
		return dong, can_doc and not dong
	co_chu = [t for t in nguon if not t.pdf.la_scan]
	if not co_chu:
		return [], True if nguon else False
	if not dung_claude:
		nhat_ky["canh_bao"].append("phụ lục không đọc thẳng được, Claude đang tắt")
		return [], True
	try:
		dong_claude = phu_luc.boc_bang_claude("\n".join(t.pdf.chu for t in co_chu), goi=goi_claude)
	except phu_luc.ClaudeLoi as e:
		return e, False
	ra = []
	for d in dong_claude:
		x = d.dict()
		x["tep_nguon"] = co_chu[0].ten_goc
		ra.append(x)
	return ra, False


def _khong_thay(client, ma: str, xong) -> str:
	ma_hs = ma_ho_so_da_biet(ma)
	if not ma_hs:
		return xong(KHONG_THAY, "không có hồ sơ nào đúng nguyên số trên trang văn bản công bố")
	da = thu_hoi.ma_ho_so_bi_thu_hoi([ma_hs])
	if ma_hs in da:
		ngay, url = da[ma_hs]
		return xong(
			DA_THU_HOI,
			"mã hồ sơ có trong bảng thu hồi đã quét",
			ma_ho_so=ma_hs,
			da_thu_hoi=1,
			ngay_thu_hoi=ngay,
			url_thu_hoi=url,
		)
	try:
		th, _ = client.thu_hoi(keyword=ma_hs)
	except BiChan:
		raise
	except pages.DuLieuThieu as e:
		return xong(THIEU, f"không thấy trên trang công bố; trang thu hồi: {e}", ma_ho_so=ma_hs)
	except LoiVIMDA as e:
		return xong(LOI_VIMDA, f"không thấy trên trang công bố; trang thu hồi: {e}", ma_ho_so=ma_hs)
	trung = [x for x in th.dong if x.ma_ho_so == ma_hs]
	if trung:
		thu_hoi.ghi_dong(trung, None)
		x = trung[0]
		return xong(
			DA_THU_HOI,
			"mã hồ sơ có trên trang văn bản thu hồi",
			ma_ho_so=ma_hs,
			da_thu_hoi=1,
			ngay_thu_hoi=_ngay(x.ngay_thu_hoi),
			url_thu_hoi=x.url_chi_tiet,
			thu_tuc=x.thu_tuc,
			doanh_nghiep=x.doanh_nghiep,
		)
	return xong(
		KHONG_THAY,
		f"không thấy trên trang công bố; mã hồ sơ đã biết {ma_hs} không có trên trang thu hồi",
		ma_ho_so=ma_hs,
	)
