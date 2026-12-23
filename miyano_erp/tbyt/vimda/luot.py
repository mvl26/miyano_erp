# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lượt chạy công cụ VIMDA: chọn số cần tra, khóa chồng lượt, hạn giờ, kiểm tra đầu lượt, ghi TBYT VIMDA Run.

Lịch (thiết kế bản 2, mục 2.2), mọi kiểu tự động mặc định TẮT trong Settings:
- Mỗi giờ `0 8-17 * * 1-5`: số chưa từng tra. Bỏ qua ngày nghỉ trong Holiday List; không lấy số mới sau 17:30.
- Hằng đêm `0 22 * * *`: quét thu hồi, rồi tra lại số có mã hồ sơ vừa bị thu hồi, số có lần tra thành công gần
  nhất cách ≥ N ngày, số không tìm thấy hay lỗi ở lần trước, số còn tệp lỗi tải, số chưa từng tra. Không lấy việc
  mới sau 05:45.
- Chuyển đổi: chạy tay; bỏ qua số đã "Tìm thấy" ở lượt chuyển đổi trước, nên chạy lại không tra trùng.

Job cron của Frappe 16 chạy ở hàng đợi default (giới hạn 300 giây): job cron chỉ đẩy lượt sang hàng đợi `long`.
"""

import json
import traceback
from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, now_datetime

from miyano_erp.tbyt.vimda import kiem_tra_dau_luot, thu_hoi, tra
from miyano_erp.tbyt.vimda.client import BiChan, NhipChung, VimdaClient

MOI_GIO = "Mỗi giờ"
HANG_DEM = "Hằng đêm"
CHUYEN_DOI = "Chuyển đổi"
TRA_TAY = "Tra tay"
QUET_THU_HOI = "Quét thu hồi"

KHOA = "tbyt_vimda_luot"
DUNG_NHAN_MOI_GIO = time(17, 30)
DUNG_NHAN_DEM = time(5, 45)
KIEM_DAU_CON_HAN = timedelta(hours=1)
VAI_TRO_CHAY_TAY = ("System Manager", "Item Manager")


# --- chọn số ------------------------------------------------------------------------------------


def ma_dang_dung() -> list:
	"""Bản ghi Số lưu hành có số và đang gắn ít nhất một mặt hàng đang dùng (không tắt)."""
	return frappe.db.sql_list("""
		select distinct ma.name from `tabTBYT Marketing Authorization` ma
		join `tabItem` i on i.so_luu_hanh = ma.name and i.disabled = 0
		where ifnull(ma.so_luu_hanh, '') != ''
		order by ma.name""")


def _kq_gan_nhat() -> dict:
	"""{MA: (kết quả, thời điểm, tên Check)} của Kết quả tra gần nhất mỗi số."""
	rows = frappe.db.sql("""
		select c.marketing_authorization, c.ket_qua, c.thoi_diem, c.name from `tabTBYT VIMDA Check` c
		join (select marketing_authorization m, max(creation) cr from `tabTBYT VIMDA Check` group by marketing_authorization) x
		on x.m = c.marketing_authorization and x.cr = c.creation""")
	return {r[0]: (r[1], r[2], r[3]) for r in rows}


def chon_chuyen_doi(ds: list) -> list:
	da = set(
		frappe.get_all(
			"TBYT VIMDA Check",
			filters={"kieu": CHUYEN_DOI, "ket_qua": tra.TIM_THAY},
			pluck="marketing_authorization",
			distinct=True,
		)
	)
	return [m for m in ds if m not in da]


def chon_moi_gio(ds: list) -> list:
	da = set(frappe.get_all("TBYT VIMDA Check", pluck="marketing_authorization", distinct=True))
	return [m for m in ds if m not in da]


def chon_hang_dem(ds: list, sau_ngay: int, ma_ho_so_thu_hoi: list, bay_gio: datetime) -> list:
	gan = _kq_gan_nhat()
	thanh_cong = dict(
		frappe.db.sql(
			"""select marketing_authorization, max(thoi_diem) from `tabTBYT VIMDA Check`
		where ket_qua = %s group by marketing_authorization""",
			tra.TIM_THAY,
		)
	)
	moc = getdate(bay_gio) - timedelta(
		days=sau_ngay
	)  # theo NGÀY: tra 01/11 thì lượt đêm 01/12 tra lại (TC-30)
	thu_hoi_moi = set()
	if ma_ho_so_thu_hoi:
		thu_hoi_moi = set(
			frappe.get_all(
				"TBYT VIMDA Check",
				filters={"ma_ho_so": ["in", ma_ho_so_thu_hoi]},
				pluck="marketing_authorization",
				distinct=True,
			)
		)
	loi_tai = set(
		frappe.db.sql_list("""select distinct c.marketing_authorization from `tabTBYT VIMDA Check File` f
		join `tabTBYT VIMDA Check` c on c.name = f.parent where f.trang_thai_tai = 'Lỗi tải'
		and c.name in (select max(name) from `tabTBYT VIMDA Check` group by marketing_authorization)""")
	)
	nhom = [[], [], [], [], []]
	for m in ds:
		kq = gan.get(m)
		if m in thu_hoi_moi and (not kq or kq[0] != tra.DA_THU_HOI):
			nhom[0].append(m)
		elif kq and kq[0] == tra.DA_THU_HOI:
			continue  # đã thu hồi: không tra lại
		elif kq and kq[0] == tra.TIM_THAY and thanh_cong.get(m) and getdate(thanh_cong[m]) <= moc:
			nhom[1].append(m)
		elif kq and kq[0] in (tra.KHONG_THAY, tra.LOI_VIMDA, tra.THIEU, tra.CLAUDE_LOI):
			nhom[2].append(m)
		elif m in loi_tai:
			nhom[3].append(m)
		elif not kq:
			nhom[4].append(m)
	return [m for n in nhom for m in n]


def ngay_nghi(ngay, holiday_list: str | None) -> bool:
	hl = holiday_list
	if not hl:
		cty = frappe.defaults.get_global_default("company")
		hl = frappe.get_cached_value("Company", cty, "default_holiday_list") if cty else None
	return bool(hl and frappe.db.exists("Holiday", {"parent": hl, "holiday_date": getdate(ngay)}))


# --- khóa -----------------------------------------------------------------------------------------


def _lay_khoa(giay: int) -> bool:
	r = frappe.cache()
	return bool(r.set(r.make_key(KHOA), frappe.local.site or "1", ex=int(giay), nx=True))


def _tra_khoa():
	r = frappe.cache()
	r.delete(r.make_key(KHOA))


# --- lượt -------------------------------------------------------------------------------------------


def _kiem_dau_dat_gan(bo_qua: str, khong_truoc: datetime | None = None) -> str | None:
	"""Lượt gần nhất (trong 1 giờ) đã TỰ chạy kiểm tra đầu lượt và Đạt. Lượt chỉ dùng lại kết quả của lượt khác thì
	không tính, nếu không các lượt mỗi giờ nối nhau dùng lại mãi mà cả ngày không kiểm thật lần nào.
	`khong_truoc`: chỉ để test bỏ qua lượt thật trên site."""
	tu = now_datetime() - KIEM_DAU_CON_HAN
	if khong_truoc:
		tu = max(tu, khong_truoc)
	gan = frappe.get_all(
		"TBYT VIMDA Run",
		filters={
			"kiem_tra_dau_luot": "Đạt",
			"bat_dau": [">=", tu],
			"name": ["!=", bo_qua],
			"chi_tiet_kiem_tra": ["not like", '%"dung_lai"%'],
		},
		order_by="bat_dau desc",
		pluck="name",
		limit=1,
	)
	return gan[0] if gan else None


class Luot:
	def __init__(self, kieu: str, han: datetime, dung_nhan: datetime, client=None, nguoi=None, bay_gio=None):
		self.kieu, self.han, self.dung_nhan = kieu, han, dung_nhan
		# giờ "của lượt" = giờ thật - độ lệch; độ lệch khác 0 chỉ khi test truyền bay_gio
		self.lech = now_datetime() - bay_gio if bay_gio else timedelta(0)
		self.s = frappe.get_single("TBYT VIMDA Settings")
		self.client = client or VimdaClient(nhip=NhipChung(self.s.khoang_yeu_cau or 2))
		self.nk = []
		self.run = frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Run",
				"kieu": kieu,
				"ket_qua": "Đang chạy",
				"bat_dau": now_datetime(),
				"han_gio": han,
				"nguoi_chay": nguoi or frappe.session.user,
			}
		)
		self.run.insert(ignore_permissions=True)
		frappe.db.commit()

	def ghi(self, dong: str):
		self.nk.append(f"{now_datetime().strftime('%H:%M:%S')} {dong}")

	def luu(self, **them):
		for k, v in them.items():
			self.run.set(k, v)
		self.run.so_yeu_cau = self.client.so_yeu_cau
		self.run.nhat_ky = "\n".join(self.nk[-2000:])
		self.run.flags.tu_cong_cu = True
		self.run.save(ignore_permissions=True)
		frappe.db.commit()

	def con_gio(self) -> bool:
		return now_datetime() - self.lech < self.dung_nhan

	def kiem_dau(self) -> bool:
		gan = _kiem_dau_dat_gan(self.run.name)
		if gan:
			self.ghi(f"kiểm tra đầu lượt: dùng kết quả Đạt của {gan} (trong 1 giờ)")
			self.luu(kiem_tra_dau_luot="Đạt", chi_tiet_kiem_tra=json.dumps({"dung_lai": gan}))
			return True
		hom_nay = getdate()
		kq = kiem_tra_dau_luot.kiem(
			self.client,
			kiem_tra_dau_luot.danh_sach_mau(self.s),
			hom_nay.strftime("%d/%m/%Y"),
			add_days(hom_nay, -7).strftime("%d/%m/%Y"),
		)
		self.luu(
			kiem_tra_dau_luot="Đạt" if kq.dat else "Không đạt",
			chi_tiet_kiem_tra=json.dumps(kq.chi_tiet, ensure_ascii=False, indent=1),
		)
		if not kq.dat:
			sai = "; ".join(f"{x['mau']}: {', '.join(x['sai'])}" for x in kq.chi_tiet if not x["dat"])
			self.ghi("kiểm tra đầu lượt KHÔNG ĐẠT: " + sai)
			frappe.log_error(
				title="TBYT VIMDA: kiểm tra đầu lượt không đạt", message=f"{self.run.name}\n{sai}"
			)
		return kq.dat

	def tra_danh_sach(self, ds: list):
		self.luu(so_can_tra=len(ds))
		dem = {
			"so_da_tra": 0,
			"so_tim_thay": 0,
			"so_khong_thay": 0,
			"so_thu_hoi": 0,
			"so_loi": 0,
			"so_tep": 0,
		}
		for ma in ds:
			if not self.con_gio():
				self.ghi(f"hết giờ nhận việc mới; còn {len(ds) - dem['so_da_tra']} số")
				self.luu(**dem)
				return "Hết giờ"
			frappe.db.savepoint("tbyt_vimda_so")
			try:
				ten = tra.tra_mot_so(self.client, ma, self.kieu, self.run.name, bool(self.s.dung_claude))
			except BiChan:
				frappe.db.rollback(save_point="tbyt_vimda_so")
				raise
			except Exception:
				frappe.db.rollback(save_point="tbyt_vimda_so")
				dem["so_loi"] += 1
				dem["so_da_tra"] += 1
				self.ghi(f"{ma}: lỗi chương trình, xem Error Log")
				frappe.log_error(title=f"TBYT VIMDA: lỗi khi tra {ma}", message=traceback.format_exc())
				self.luu(**dem)
				continue
			kq = frappe.db.get_value("TBYT VIMDA Check", ten, ["ket_qua", "so_da_tra"], as_dict=True)
			dem["so_da_tra"] += 1
			dem["so_tep"] += frappe.db.count(
				"TBYT VIMDA Check File", {"parent": ten, "trang_thai_tai": "Đã tải"}
			)
			khoa = {
				tra.TIM_THAY: "so_tim_thay",
				tra.KHONG_THAY: "so_khong_thay",
				tra.DA_THU_HOI: "so_thu_hoi",
			}.get(kq.ket_qua, "so_loi")
			dem[khoa] += 1
			self.ghi(f"{ma} {kq.so_da_tra}: {kq.ket_qua} ({ten})")
			self.luu(**dem)
		return "Xong"


def chay_luot(
	kieu: str, ma: str | None = None, nguoi: str | None = None, client=None, bay_gio: datetime | None = None
):
	"""Chạy một lượt (gọi từ hàng đợi long). Trả tên TBYT VIMDA Run (hoặc None nếu bỏ qua vì đang có lượt khác)."""
	bay_gio = bay_gio or now_datetime()
	if kieu == MOI_GIO:
		dung = min(bay_gio + timedelta(minutes=50), datetime.combine(bay_gio.date(), DUNG_NHAN_MOI_GIO))
		han = dung + timedelta(minutes=10)
	elif kieu in (HANG_DEM, QUET_THU_HOI):
		mai = bay_gio.date() + timedelta(days=1) if bay_gio.time() > DUNG_NHAN_DEM else bay_gio.date()
		dung = datetime.combine(mai, DUNG_NHAN_DEM)
		han = dung + timedelta(minutes=15)
	elif kieu == CHUYEN_DOI:
		dung = bay_gio + timedelta(hours=8)
		han = dung + timedelta(minutes=15)
	else:
		dung = bay_gio + timedelta(minutes=20)
		han = dung + timedelta(minutes=10)
	if not _lay_khoa(int((han - bay_gio).total_seconds()) + 600):
		r = frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Run",
				"kieu": kieu,
				"ket_qua": "Bỏ qua",
				"bat_dau": bay_gio,
				"ket_thuc": bay_gio,
				"ly_do": "đang có lượt VIMDA khác chạy",
				"nguoi_chay": nguoi or frappe.session.user,
			}
		)
		r.insert(ignore_permissions=True)
		frappe.db.commit()
		return r.name
	l = None
	try:
		l = Luot(kieu, han, dung, client=client, nguoi=nguoi, bay_gio=bay_gio)
		if not l.kiem_dau():
			l.luu(
				ket_qua="Dừng do kiểm tra đầu lượt",
				ket_thuc=now_datetime(),
				ly_do="kiểm tra đầu lượt không đạt",
			)
			return l.run.name
		s = l.s
		ds_ma = ma_dang_dung()
		ket = "Xong"
		if kieu == TRA_TAY:
			ket = l.tra_danh_sach([ma])
		elif kieu == CHUYEN_DOI:
			ket = l.tra_danh_sach(chon_chuyen_doi(ds_ma))
		elif kieu == MOI_GIO:
			ket = l.tra_danh_sach(chon_moi_gio(ds_ma))
		else:
			# bấm tay (có người chạy) thì làm đủ việc của kiểu đó; lượt do lịch gọi thì theo công tắc trong Cài đặt
			tay = bool(nguoi)
			moi = []
			if kieu == QUET_THU_HOI or s.bat_quet_thu_hoi or (kieu == HANG_DEM and tay):
				q = thu_hoi.quet(l.client, l.run.name, l.con_gio)
				moi = q["moi"]
				l.ghi(
					f"quét thu hồi: {q['trang']} trang, {len(moi)} văn bản mới, {'xong' if q['xong'] else 'chưa xong'}"
				)
				l.luu(so_thu_hoi_moi=len(moi))
			if kieu == HANG_DEM and (s.bat_hang_dem or tay):
				ket = l.tra_danh_sach(chon_hang_dem(ds_ma, cint(s.tra_lai_sau_ngay) or 30, moi, bay_gio))
		l.luu(ket_qua=ket, ket_thuc=now_datetime())
		return l.run.name
	except BiChan as e:
		frappe.db.rollback()
		if l:
			l.ghi(f"BỊ CHẶN: {e}")
			l.luu(ket_qua="Dừng do bị chặn", ket_thuc=now_datetime(), ly_do=str(e)[:500])
		frappe.log_error(title="TBYT VIMDA: bị chặn / CAPTCHA, đã dừng lượt", message=str(e))
		return l.run.name if l else None
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title=f"TBYT VIMDA: lượt {kieu} lỗi", message=traceback.format_exc())
		if l:
			l.ghi("lỗi chương trình, xem Error Log")
			l.luu(ket_qua="Lỗi", ket_thuc=now_datetime())
		return l.run.name if l else None
	finally:
		_tra_khoa()


# --- lịch và nút ------------------------------------------------------------------------------------


def _day_vao_hang(kieu: str, gio: int, **kw):
	return frappe.enqueue(
		"miyano_erp.tbyt.vimda.luot.chay_luot",
		queue="long",
		timeout=gio * 3600,
		kieu=kieu,
		job_id=f"tbyt_vimda::{kieu}::{kw.get('ma') or ''}",
		deduplicate=True,
		**kw,
	)


def cron_moi_gio():
	s = frappe.get_cached_doc("TBYT VIMDA Settings")
	bay_gio = now_datetime()
	if not s.bat_moi_gio or bay_gio.time() >= DUNG_NHAN_MOI_GIO or ngay_nghi(bay_gio, s.holiday_list):
		return
	_day_vao_hang(MOI_GIO, 1)


def cron_hang_dem():
	s = frappe.get_cached_doc("TBYT VIMDA Settings")
	if s.bat_hang_dem or s.bat_quet_thu_hoi:
		_day_vao_hang(HANG_DEM, 9)


def _chi_vai_tro():
	if not set(VAI_TRO_CHAY_TAY) & set(frappe.get_roles()):
		frappe.throw(_("Only System Manager or Item Manager can start VIMDA runs."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def chay_tay_chuyen_doi():
	_chi_vai_tro()
	_day_vao_hang(CHUYEN_DOI, 9, nguoi=frappe.session.user)
	return _("Conversion Run")


@frappe.whitelist(methods=["POST"])
def chay_tay_hang_dem():
	_chi_vai_tro()
	_day_vao_hang(HANG_DEM, 9, nguoi=frappe.session.user)
	return _("Nightly Run")


@frappe.whitelist(methods=["POST"])
def chay_tay_thu_hoi():
	_chi_vai_tro()
	_day_vao_hang(QUET_THU_HOI, 9, nguoi=frappe.session.user)
	return _("Recall Scan")


@frappe.whitelist(methods=["POST"])
def tra_tay(ma: str):
	_chi_vai_tro()
	frappe.get_doc("TBYT Marketing Authorization", ma).check_permission("read")
	_day_vao_hang(TRA_TAY, 1, ma=ma, nguoi=frappe.session.user)
	return ma
