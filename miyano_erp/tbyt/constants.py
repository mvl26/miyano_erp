# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hằng số dùng chung của hồ sơ pháp lý TBYT.

Gom vào một chỗ vì cả resolver, validate, job hết hạn và report đều đọc chúng —
để rải rác thì sửa một chỗ quên chỗ khác.
"""

# --- Cấp phạm vi: tờ giấy nói về chủ thể nào ---
SCOPE_COMPANY = "Company"
SCOPE_OWNER = "Owner"
SCOPE_AUTHORIZATION = "Authorization"
SCOPE_BATCH = "Batch"
SCOPE_ITEM = "Item"
SCOPE_TRANSACTION = "Transaction"

SCOPE_LEVELS = (
	SCOPE_COMPANY,
	SCOPE_OWNER,
	SCOPE_AUTHORIZATION,
	SCOPE_BATCH,
	SCOPE_ITEM,
	SCOPE_TRANSACTION,
)

# Ánh xạ cấp phạm vi sang DocType thật. `Transaction` không có mặt: hồ sơ phân
# phối dùng đính kèm sẵn có của Delivery Note / Sales Invoice, ngoài phạm vi.
SCOPE_DOCTYPE = {
	SCOPE_COMPANY: "Company",
	SCOPE_OWNER: "Manufacturer",
	SCOPE_AUTHORIZATION: "TBYT Marketing Authorization",
	SCOPE_BATCH: "Batch",
	SCOPE_ITEM: "Item",
}

# --- Mức bắt buộc theo ma trận Thông tư ---
LEVEL_BB = "BB"
LEVEL_BB_STAR = "BB*"
LEVEL_NC = "NC"
LEVEL_TH = "TH"
LEVEL_NA = "KHONG_AP_DUNG"

LEVELS = (LEVEL_BB, LEVEL_BB_STAR, LEVEL_NC, LEVEL_TH, LEVEL_NA)

DEVICE_CLASSES = ("A", "B", "C", "D")

# --- Trạng thái số lưu hành ---
AUTH_STATUS_PENDING = "Đang đăng ký"
AUTH_STATUS_VALID = "Còn hiệu lực"
AUTH_STATUS_EXPIRED = "Hết hiệu lực"
AUTH_STATUS_REVOKED = "Bị thu hồi"

AUTH_STATUSES = (
	AUTH_STATUS_PENDING,
	AUTH_STATUS_VALID,
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
)

# --- Trạng thái từng chứng từ ---
DOC_STATUS_VALID = "Còn hiệu lực"
DOC_STATUS_EXPIRING = "Sắp hết hạn"
DOC_STATUS_EXPIRED = "Hết hạn"
DOC_STATUS_SUPERSEDED = "Đã thay thế"

DOC_STATUSES = (
	DOC_STATUS_VALID,
	DOC_STATUS_EXPIRING,
	DOC_STATUS_EXPIRED,
	DOC_STATUS_SUPERSEDED,
)

# --- Trạng thái hồ sơ của Item, xếp từ nặng tới nhẹ ---
ITEM_STATUS_AUTH_INVALID = "Số lưu hành hết hiệu lực"
ITEM_STATUS_AUTH_PENDING = "Chưa có số lưu hành"
ITEM_STATUS_EXPIRED = "Có chứng từ hết hạn"
ITEM_STATUS_MISSING = "Thiếu chứng từ bắt buộc"
ITEM_STATUS_EXPIRING = "Sắp hết hạn"
ITEM_STATUS_OK = "Đủ hồ sơ mặt hàng"

# Thứ tự này là hợp đồng: `get_item_status` trả về giá trị đầu tiên khớp.
ITEM_STATUSES = (
	ITEM_STATUS_AUTH_INVALID,
	ITEM_STATUS_AUTH_PENDING,
	ITEM_STATUS_EXPIRED,
	ITEM_STATUS_MISSING,
	ITEM_STATUS_EXPIRING,
	ITEM_STATUS_OK,
)

# Loại hình suy trực tiếp từ phân loại, không phải lựa chọn độc lập: Nghị định
# 98/2021 cho A/B công bố tiêu chuẩn áp dụng, còn C/D phải đăng ký lưu hành.
# Bảng quy tắc đã seed cũng mã hóa đúng ràng buộc này (so_cong_bo_tieu_chuan chỉ
# áp dụng ở A/B, gcn_dang_ky_luu_hanh chỉ ở C/D).
LOAI_HINH_CONG_BO = "Số công bố tiêu chuẩn"
LOAI_HINH_DANG_KY = "Số đăng ký lưu hành"

LOAI_HINH_BY_CLASS = {
	"A": LOAI_HINH_CONG_BO,
	"B": LOAI_HINH_CONG_BO,
	"C": LOAI_HINH_DANG_KY,
	"D": LOAI_HINH_DANG_KY,
}

# Chứng từ chứng minh chính số lưu hành đó — dùng để điền sẵn khi tải lên.
AUTH_DOCUMENT_BY_CLASS = {
	"A": "so_cong_bo_tieu_chuan",
	"B": "so_cong_bo_tieu_chuan",
	"C": "gcn_dang_ky_luu_hanh",
	"D": "gcn_dang_ky_luu_hanh",
}

# Số ngày trước hạn thì bắt đầu cảnh báo.
EXPIRY_WARNING_DAYS = 90

# Thư mục gốc chứa toàn bộ file hồ sơ TBYT.
ROOT_FOLDER = "Home/TBYT"
ARCHIVE_FOLDER_NAME = "_Luu-tru"

# Tiền tố số giữ cây thư mục đúng thứ tự trong giao diện File.
SCOPE_FOLDER_NAME = {
	SCOPE_COMPANY: "01-Cong-ty",
	SCOPE_OWNER: "02-Chu-so-huu",
	SCOPE_AUTHORIZATION: "03-So-luu-hanh",
	SCOPE_BATCH: "04-Lo",
	SCOPE_ITEM: "05-Item",
}

# --- Trạng thái kiểm soát của mặt hàng (SRS mục 3.1) ---
TT_CHUA_PHAN_LOAI = "Chưa phân loại"
TT_KHONG_PHAI = "Không phải TBYT"
TT_CHO_TRA = "TBYT, chờ tra VIMDA"
TT_CHO_NCC = "TBYT, chờ NCC bổ sung"
TT_DU_DIEU_KIEN = "Đủ điều kiện"
TT_TAM_NGUNG = "Tạm ngưng"

CAC_TRANG_THAI = (
	TT_CHUA_PHAN_LOAI,
	TT_KHONG_PHAI,
	TT_CHO_TRA,
	TT_CHO_NCC,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)

# Chỉ hai trạng thái này được mua, được bán (khi không có cờ tay).
TRANG_THAI_CHO_PHEP = (TT_KHONG_PHAI, TT_DU_DIEU_KIEN)

# --- Ô "Là thiết bị y tế?" người tạo chọn ---
CHON_CO = "Có"
CHON_KHONG = "Không"
CHON_CHUA_RO = "Chưa rõ"

CAC_LUA_CHON = (CHON_CO, CHON_KHONG, CHON_CHUA_RO)

# --- Kết luận phân loại của người duyệt (FR-03) ---
PL_KHONG_PHAI = "Không phải TBYT"
PL_TBYT = "TBYT"
PL_CAN_THEM = "Cần thêm thông tin"

CAC_KET_LUAN_PHAN_LOAI = (PL_KHONG_PHAI, PL_TBYT, PL_CAN_THEM)

NHOM_THUONG = "TBYT thường"
NHOM_IVD = "IVD"
NHOM_PHU_KIEN = "Phụ kiện theo máy chủ"
NHOM_RUO = "RUO"

CAC_NHOM = (NHOM_THUONG, NHOM_IVD, NHOM_PHU_KIEN, NHOM_RUO)

# --- Nhóm kiểm tra nhập hàng (FR-16) ---
NHOM_NHAP_THIET_BI = "Thiết bị"
NHOM_NHAP_VAT_TU = "Vật tư tiêu hao"

CAC_NHOM_NHAP_HANG = (NHOM_NHAP_THIET_BI, NHOM_NHAP_VAT_TU)

# --- Kết quả kiểm tra chứng từ trên Phiếu nhập (FR-16) ---
KQ_DU = "Đủ"
KQ_THIEU = "Thiếu – chấp nhận"
KQ_LECH = "Lệch – chấp nhận"

# --- Kết luận đối chiếu với VIMDA (FR-06) ---
KL_KHOP = "Khớp"
KL_MOT_PHAN = "Khớp một phần"
KL_KHONG_KHOP = "Không khớp"
KL_KHONG_THAY = "Không tìm thấy"
KL_HET_HIEU_LUC = "Hết hiệu lực hoặc Đã thu hồi"

CAC_KET_LUAN_TRA = (KL_KHOP, KL_MOT_PHAN, KL_KHONG_KHOP, KL_KHONG_THAY, KL_HET_HIEU_LUC)

# Chỉ hai kết luận này được người duyệt Đồng ý.
KET_LUAN_DUYET_DUOC = (KL_KHOP, KL_MOT_PHAN)

# --- Quyết định trên một kết luận đối chiếu (FR-08) ---
QD_DONG_Y = "Đồng ý"
QD_KHONG_DONG_Y = "Không đồng ý"
QD_TU_DONG = "Tự động"
QD_DA_HUY = "Đã hủy"

CAC_QUYET_DINH = (QD_DONG_Y, QD_KHONG_DONG_Y, QD_TU_DONG, QD_DA_HUY)

# --- Yêu cầu NCC bổ sung (FR-09) ---
YC_NHAP = "Nháp"
YC_DA_GUI = "Đã gửi"
YC_DA_PHAN_HOI = "Đã phản hồi"
YC_DONG = "Đóng"
YC_HUY = "Hủy"

# --- Cờ tay (FR-13) ---
TH_TON_TRUOC_2022 = "Hàng nhập, sản xuất trước 01/01/2022"

CAC_TRUONG_HOP_CO_TAY = (
	"Nghiên cứu, thử nghiệm, đào tạo, sửa chữa",
	"Viện trợ, nhân đạo, hội chợ, triển lãm, quà tặng",
	"Cấp bách phòng chống dịch, thiên tai",
	"Sản xuất để xuất khẩu, triển lãm ở nước ngoài",
	TH_TON_TRUOC_2022,
)
