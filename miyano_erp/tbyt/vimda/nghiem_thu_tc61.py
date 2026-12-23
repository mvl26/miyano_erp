# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""TC-61: tra 12 hồ sơ của tài liệu 04 (phụ lục, chạy thử 17/12/2026) trên CỔNG VIMDA THẬT.

Chỉ chạy tay trên site thử (không phải test tự động, không chạy trên production):
    bench --site <site thử> execute miyano_erp.tbyt.vimda.nghiem_thu_tc61.chay

Tạo (nếu chưa có) bản ghi Số lưu hành cho 12 số, chạy kiểm tra đầu lượt, tra từng số theo đúng luồng của công cụ
(tuần tự, ≥ 2 giây/yêu cầu), rồi in bảng so với kỳ vọng của tài liệu 04: còn hiệu lực, không thu hồi, loại, vị trí
phụ lục. Gặp CAPTCHA hay bị chặn: dừng ngay.
"""

import json

import frappe

from miyano_erp.tbyt.vimda import kiem_tra_dau_luot, luot, tra
from miyano_erp.tbyt.vimda.client import BiChan, VimdaClient

# (số, loại kỳ vọng, nơi có danh mục chủng loại/mã: "file_phu_luc" | "file_ket_qua" | "ghi_thang" | "scan").
# Tài liệu 04 không ghi vị trí phụ lục của 2503740 và 2100277; lần chạy 23/12/2026 cho thấy VIMDA ghi "Theo phụ lục"
# và có tệp PHU_LUC chứa đúng các mã tài liệu 04 liệt kê (07P6001…, KAA…), nên kỳ vọng là file_phu_luc.
# "scan" chỉ để ghi nhận: 2602598 và 2300926 nay đã có lớp chữ.
MAU_TAI_LIEU_04 = [
	("240001800/PCBA-HN", "A", "file_phu_luc"),
	("220000596/PCBA-HCM", "A", "ghi_thang"),
	("220001975/PCBA-HCM", "A", "file_phu_luc"),
	("260002566/PCBB-HCM", "B", "file_ket_qua"),
	("220002904/PCBB-HCM", "B", "file_ket_qua"),
	("230001133/PCBB-HN", "B", "ghi_thang"),
	("2602598ĐKLH/HTTB-ĐKKD", "C", "scan"),
	("2501300ĐKLH/BYT-HTTB", "C", "file_phu_luc"),
	("2300926ĐKLH/BYT-HTTB", "C", "scan"),
	("2402699ĐKLH/BYT-HTTB", "D", "ghi_thang"),
	("2503740ĐKLH/HTTB-ĐKKD", "D", "file_phu_luc"),
	("2100277ĐKLH/BYT-TB-CT", "D", "file_phu_luc"),
]


def _ma(so: str, loai: str) -> str:
	ten = frappe.db.get_value("TBYT Marketing Authorization", {"so_luu_hanh": so})
	if ten:
		return ten
	nsx = (
		frappe.db.get_value("Manufacturer", {})
		or frappe.get_doc({"doctype": "Manufacturer", "short_name": "_TC61 Hãng thử"})
		.insert(ignore_permissions=True)
		.name
	)
	d = frappe.get_doc(
		{
			"doctype": "TBYT Marketing Authorization",
			"so_luu_hanh": so,
			"phan_loai": loai,
			"loai_hinh": "Số đăng ký lưu hành" if loai in "CD" else "Số công bố tiêu chuẩn",
			"chu_so_huu": nsx,
			"hang_nhap_khau": 1,
			"trang_thai": "Còn hiệu lực",
			"khong_thoi_han": 1,
			"ngay_cap": "2020-01-01",
		}
	)
	d.insert(ignore_permissions=True)
	return d.name


def chay():
	if not frappe.conf.get("allow_tests") and not frappe.conf.get("tbyt_vimda_cho_phep_tc61"):
		print("Chỉ chạy trên site thử (allow_tests hoặc tbyt_vimda_cho_phep_tc61 trong site_config).")
		return
	cl = VimdaClient()
	run = frappe.get_doc(
		{
			"doctype": "TBYT VIMDA Run",
			"kieu": luot.TRA_TAY,
			"ket_qua": "Đang chạy",
			"bat_dau": frappe.utils.now_datetime(),
			"ly_do": "TC-61 (tài liệu 04)",
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()
	ket = []
	try:
		hom_nay = frappe.utils.getdate()
		kq = kiem_tra_dau_luot.kiem(
			cl,
			kiem_tra_dau_luot.danh_sach_mau(),
			hom_nay.strftime("%d/%m/%Y"),
			frappe.utils.add_days(hom_nay, -7).strftime("%d/%m/%Y"),
		)
		print("Kiểm tra đầu lượt:", "ĐẠT" if kq.dat else "KHÔNG ĐẠT")
		print(json.dumps(kq.chi_tiet, ensure_ascii=False, indent=1))
		if not kq.dat:
			return
		for so, loai, noi in MAU_TAI_LIEU_04:
			ma = _ma(so, loai)
			frappe.db.commit()
			ten = tra.tra_mot_so(
				cl,
				ma,
				luot.TRA_TAY,
				run.name,
				dung_claude=bool(frappe.db.get_single_value("TBYT VIMDA Settings", "dung_claude")),
			)
			frappe.db.commit()
			c = frappe.get_doc("TBYT VIMDA Check", ten)
			tep_pl = [t for t in c.tep if t.ma_chung_tu == "PHULUC"]
			scan = any(t.la_scan for t in c.tep if t.ma_chung_tu in ("CBTC", "SLH", "PHULUC"))
			loi = []
			if c.ket_qua != tra.TIM_THAY:
				loi.append(f"kết quả {c.ket_qua}")
			if c.trang_thai_vimda != "Còn hiệu lực":
				loi.append(f"trạng thái {c.trang_thai_vimda}")
			if c.da_thu_hoi:
				loi.append("có trong thu hồi")
			if c.loai_tbyt != loai:
				loi.append(f"loại {c.loai_tbyt or '?'}")
			if noi == "file_phu_luc" and not (tep_pl and c.vi_tri_phu_luc):
				loi.append("không thấy file phụ lục")
			if noi == "file_ket_qua" and not c.dong_phu_luc:
				loi.append("không bóc được bảng kê trong file kết quả")
			if noi == "ghi_thang" and c.vi_tri_phu_luc:
				loi.append(f"trang ghi 'Theo phụ lục' ở {c.vi_tri_phu_luc}")
			ket.append(
				{
					"so": so,
					"check": ten,
					"dat": not loi,
					"loi": loi,
					"loai": c.loai_tbyt,
					"lan": c.lan_cap_nhat,
					"ma_ho_so": c.ma_ho_so,
					"vi_tri_phu_luc": c.vi_tri_phu_luc,
					"dong_phu_luc": len(c.dong_phu_luc),
					"scan": scan,
					"can_doc_file_goc": c.can_doc_file_goc,
					"tep_da_tai": sum(t.trang_thai_tai == "Đã tải" for t in c.tep),
					"tep_tong": len(c.tep),
					"thong_bao": c.thong_bao,
				}
			)
			print(
				f"{'ĐẠT ' if not loi else 'SAI '} {so}: loại {c.loai_tbyt}, lần {c.lan_cap_nhat}, phụ lục [{c.vi_tri_phu_luc}], "
				f"{len(c.dong_phu_luc)} dòng, scan={scan}, tệp {ket[-1]['tep_da_tai']}/{len(c.tep)} {'; '.join(loi)}"
			)
	except BiChan as e:
		print("BỊ CHẶN / CAPTCHA, DỪNG:", e)
	finally:
		run.reload()
		run.flags.tu_cong_cu = True
		run.ket_qua = "Xong" if len(ket) == len(MAU_TAI_LIEU_04) else "Lỗi"
		run.so_yeu_cau = cl.so_yeu_cau
		run.so_da_tra = len(ket)
		run.so_tim_thay = sum(1 for k in ket if not any(x.startswith("kết quả") for x in k["loi"]))
		run.ket_thuc = frappe.utils.now_datetime()
		run.nhat_ky = json.dumps(ket, ensure_ascii=False, indent=1)
		run.save(ignore_permissions=True)
		frappe.db.commit()
		print(
			f"TC-61: {sum(k['dat'] for k in ket)}/{len(MAU_TAI_LIEU_04)} đạt; {cl.so_yeu_cau} yêu cầu; lượt {run.name}"
		)
