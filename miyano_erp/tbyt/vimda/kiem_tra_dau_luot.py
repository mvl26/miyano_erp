# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kiểm tra đầu lượt: tra các số mẫu đã biết và mở trang thu hồi. Sai một điểm thì dừng lượt, không ghi kết quả tra
nào (VIMDA có thể đã đổi giao diện hay trả dữ liệu sai; kết luận lúc đó không tin được).
"""

from dataclasses import asdict, dataclass

from miyano_erp.tbyt.vimda import so_luu_hanh
from miyano_erp.tbyt.vimda.client import BiChan
from miyano_erp.tbyt.vimda.pages import DuLieuThieu

# Mẫu mặc định (khảo sát 22/12/2026). Bảng "Số mẫu" trong Settings, nếu có dòng, thay thế danh sách này.
MAU_MAC_DINH = [
	{
		"so": "260002566/PCBB-HCM",
		"ma_ho_so": "H29.19-260701-180058",
		"ho_so_id": "740401",
		"loai_tbyt": "B",
		"lan_cap_nhat_toi_thieu": 0,
	},
	{
		"so": "220000596/PCBA-HCM",
		"ma_ho_so": "",
		"ho_so_id": "",
		"loai_tbyt": "A",
		"lan_cap_nhat_toi_thieu": 0,
	},
	{
		"so": "2402699ĐKLH/BYT-HTTB",
		"ma_ho_so": "19010559/ĐKLH-BYT-TB-CT",
		"ho_so_id": "113747",
		"loai_tbyt": "D",
		"lan_cap_nhat_toi_thieu": 2,
	},
	{
		"so": "2501300ĐKLH/BYT-HTTB",
		"ma_ho_so": "000.00.04.G18-220315-0022",
		"ho_so_id": "222617",
		"loai_tbyt": "C",
		"lan_cap_nhat_toi_thieu": 0,
	},
]


@dataclass
class KetQuaKiem:
	dat: bool
	chi_tiet: list

	def dict(self):
		return asdict(self)


def danh_sach_mau(settings=None) -> list:
	dong = [d.as_dict() for d in (settings.so_mau if settings else [])] if settings else []
	return [
		{k: d.get(k) or ("" if k != "lan_cap_nhat_toi_thieu" else 0) for k in MAU_MAC_DINH[0]} for d in dong
	] or [dict(x) for x in MAU_MAC_DINH]


def kiem(client, mau: list, hom_nay_vn: str, tuan_truoc_vn: str) -> KetQuaKiem:
	"""`hom_nay_vn`, `tuan_truoc_vn`: dd/mm/yyyy cho bộ lọc ngày trang thu hồi. BiChan ném thẳng lên."""
	ghi = []
	dat = True
	for m in mau:
		sai = []
		try:
			sl = so_luu_hanh.phan_tich(m["so"], sua_loi_go=True)
			ds, _ph = client.tim(sl.phan_so)
			dong = [d for d in ds.dong if so_luu_hanh.cung_so(d.so, sl.chuan)]
			if len(dong) != 1:
				sai.append(f"tìm thấy {len(dong)} dòng đúng số")
			else:
				d = dong[0]
				if d.trang_thai != "Còn hiệu lực":
					sai.append(f"trạng thái '{d.trang_thai}'")
				if m.get("ma_ho_so") and d.ma_ho_so != m["ma_ho_so"]:
					sai.append(f"mã hồ sơ '{d.ma_ho_so}'")
				if m.get("ho_so_id") and d.ho_so_id != str(m["ho_so_id"]):
					sai.append(f"hoSoId '{d.ho_so_id}'")
				can_lich_su = int(m.get("lan_cap_nhat_toi_thieu") or 0) > 0
				if can_lich_su:
					if not d.url_lich_su:
						sai.append("không có liên kết lịch sử")
					else:
						ban, _ = client.lich_su(d.url_lich_su)
						lan = max(b.thu_tu for b in ban)
						if lan < int(m["lan_cap_nhat_toi_thieu"]):
							sai.append(f"lần cập nhật {lan}")
				if m.get("loai_tbyt"):
					ct, _ = client.chi_tiet(d.url_chi_tiet)
					if ct.loai != m["loai_tbyt"]:
						sai.append(f"loại '{ct.loai}'")
		except BiChan:
			raise
		except (DuLieuThieu, Exception) as e:  # mọi lỗi khác: mẫu không đạt
			sai.append(f"{type(e).__name__}: {str(e)[:200]}")
		ghi.append({"mau": m["so"], "dat": not sai, "sai": sai})
		dat = dat and not sai
	try:
		th, _ = client.thu_hoi(tu=tuan_truoc_vn, den=hom_nay_vn)
		ok = bool(th.dong) and all(x.ma_ho_so for x in th.dong)
		ghi.append(
			{
				"mau": "trang thu hồi 7 ngày",
				"dat": ok,
				"sai": [] if ok else ["không có dòng thu hồi nào trong 7 ngày"],
			}
		)
		dat = dat and ok
	except BiChan:
		raise
	except Exception as e:
		ghi.append({"mau": "trang thu hồi", "dat": False, "sai": [f"{type(e).__name__}: {str(e)[:200]}"]})
		dat = False
	return KetQuaKiem(dat, ghi)
