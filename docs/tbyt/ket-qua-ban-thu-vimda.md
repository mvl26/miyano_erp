# Kết quả bản thử với cổng VIMDA

Chạy ngày 24/12/2026, 09:41 đến 09:48, từ máy dev. Hồ sơ mẫu: `miyano_erp/tbyt/tests/vimda_mau/`.

**Kết luận: nên đi tiếp.** Tra được cả 12 hồ sơ của tài liệu 04 và 260002566/PCBB-HN bằng GET thường, không gặp CAPTCHA, đăng nhập hay chặn. Có bốn điểm khác tài liệu 04 hoặc kế hoạch cần quyết trước Task 14 (mục 1).

## 1. Việc cần user quyết

1. **Hồ sơ bị thu hồi biến mất khỏi trang Kết quả dịch vụ công.** Thử 5 hồ sơ có trong Văn bản thu hồi: cả 5 trả "Không có dữ liệu" ở trang Kết quả. Theo kế hoạch hiện tại (tìm số, rồi mới lấy mã hồ sơ đi tra thu hồi), số đã thu hồi sẽ bị kết luận "Không tìm thấy". Trang Thu hồi tìm được bằng cả số lưu hành (thử 1 số). Đề xuất: luôn tra trang Thu hồi, bằng mã hồ sơ nếu có, không thì bằng số đầy đủ.
2. **2100277ĐKLH/BYT-TB-CT đã quá ngày ghi trên giấy.** Giấy chứng nhận in "hiệu lực từ 30/08/2021 đến 30/08/2026", trong khi VIMDA vẫn ghi "Còn hiệu lực". FR-12 điểm 5 và TC-36 coi số này hợp lệ theo VIMDA. Cần pháp chế xác nhận: theo VIMDA, hay theo ngày trên giấy. Hệ thống có thể đọc ngày này từ file kết quả để cảnh báo người duyệt.
3. **2602598 và 2300926 không phải ảnh scan** như tài liệu 04 ghi. File kết quả của cả hai có lớp chữ thật (phông nhúng, đã xem ảnh trang), pypdf đọc được bảng. TC-14 và `test_anh_scan` của Task 16 đang đòi cờ "Cần đọc file gốc" bật cho 2602598. Đề xuất: sửa TC-14 cho đúng thực tế; thử ảnh scan bằng `van_ban_scan.txt` (mục 5).
4. **Nhãn vị trí phụ lục.** 260002566/PCBB-HCM và 220002904/PCBB-HCM có bảng kê ở cả hai chỗ: trong file kết quả (tài liệu 04 ghi chỗ này) và trong file riêng "Theo phụ lục". Task 16 tìm file riêng trước nên sẽ trả `File riêng`. Đề xuất giữ thứ tự của Task 16; `mong_doi.json` ghi theo đó và giữ giá trị của tài liệu 04 ở `khac_tai_lieu_04`.

## 2. Kết nối

| Mục | Giá trị |
|---|---|
| Lỗi TLS | Cổng chỉ gửi chứng chỉ của mình, thiếu chứng chỉ trung gian |
| Chứng chỉ trung gian | GlobalSign GCC R46 OV TLS CA 2025, hạn 23/06/2029 |
| Địa chỉ AIA | `http://secure.globalsign.com/cacert/gsgccr46ovtlsca2025.crt` (DER) |
| SHA-256 trung gian | `D1:60:E2:DE:4E:56:CB:10:B6:6C:1C:B0:AD:CB:79:CF:93:C7:8D:CD:9D:B3:0C:20:18:22:02:62:C0:40:63:F9` |
| Gốc trong `certifi` | GlobalSign Root R46, SHA-256 `4F:A3:12:6D:8D:3A:11:D1:C4:85:5A:4F:80:7C:BA:D6:CF:91:9D:3A:5A:88:B0:3B:EA:2C:63:72:D9:3C:40:C9` |
| Kiểm chuỗi | Chứng chỉ cổng → trung gian → gốc: chữ ký, hạn, tên máy chủ đều đúng (`cryptography.x509.verification`) |
| Chứng chỉ của cổng | Hết hạn 12/02/2027. Lần gia hạn có thể đổi trung gian; khi đó tra sẽ lỗi TLS và phải thêm trung gian mới |

Mọi yêu cầu tới trang của cổng dùng `certifi` cộng chứng chỉ trung gian, không lần nào tắt kiểm chứng chỉ. Chỉ bước đọc chứng chỉ của cổng để lấy địa chỉ AIA là bắt tay TLS chưa kiểm, không gửi yêu cầu nào. GET đầu tiên của một phiên mới, chưa có cookie, đã trả kết quả, nên không cần mở trang chủ trước.

## 3. Địa chỉ và tham số

Địa chỉ đúng là `/web/guest/van-ban-cong-bo` (Kết quả dịch vụ công) và `/web/guest/van-ban-thu-hoi` (Văn bản thu hồi). `/web/guest/ket-qua-dich-vu-cong` trả 404.

Tham số chung: `p_p_id=<portlet>`, `p_p_lifecycle=0`, `p_p_state=normal`, `p_p_mode=view`, `p_p_col_id=column-1`, `p_p_col_count=1`. Tham số tìm có tiền tố `_<portlet>_`.

| Trang | `<portlet>` | Tham số tìm đã dùng |
|---|---|---|
| Kết quả | `vanbancongbo_WAR_trangthietbiyteportlet` | `tthcId` (0 = mọi thủ tục), `keyword`, `tenTTBYT`, `tenDoanhNghiep`, `delta`, `cur` |
| Thu hồi | `vanbanthuhoi_WAR_trangthietbiyteportlet` | `tthcId`, `keyword`, `delta`, `cur` |

Cách ô `keyword` hoạt động:

| Gõ | Kết quả |
|---|---|
| Phần chữ số `260002566` | 4 dòng: PCBA-HCM, PCBA-HN, PCBB-HCM, PCBB-HN |
| Số đầy đủ `260002566/PCBB-HN`, `2602598ĐKLH/HTTB-ĐKKD` | Đúng 1 dòng |
| Mã hồ sơ | Đúng 1 dòng |
| `2602598DKLH/HTTB-DKKD` (không dấu), `2602598 ĐKLH/…` (thừa khoảng trắng) | Không có dữ liệu |
| `NK/BYT-TB-CT` | Trả các số GPNK/BYT-TB-CT, tức khớp một phần chuỗi; phải so đúng cả số |

`tenTTBYT` kết hợp `tenDoanhNghiep` chạy được: "Bơm tiêm điện" + "AN SINH" còn 2 dòng, có 2602598.

**`tthcId` của CBMB: 2235** (Công bố đủ điều kiện mua bán thiết bị y tế thuộc loại B, C, D). Hồ sơ nộp theo mẫu cũ nằm ở **5**. Số có dạng `220001975/PCBMB-HN`; cột Tên TBYT để trống. Task 28 nên tra bằng `tthcId=0` và số đầy đủ để bao cả hai. Mẫu: `cbmb/danh_sach.html`. Thủ tục khác: 2132 loại B, 2231 loại A, 1318 loại C, D nhập khẩu, 1317 IVD C, D nhập khẩu, 1302 C, D trong nước.

## 4. Đọc trang

**Danh sách.** `table.oep-table`, 8 cột: STT, Mã hồ sơ, Số công bố, Thông tin hồ sơ, Tên doanh nghiệp/Cá nhân, Tên TBYT, Trạng thái, Văn bản công bố. Cột 4 chứa link chi tiết, "Ngày công bố" và "(Đã cập nhật lần n)". Cột 8 chứa link PDF gốc và popup lịch sử.

**Không có dữ liệu.** Bảng vẫn có, chỉ còn dòng tiêu đề, kèm `<div class="alert alert-info">Không có dữ liệu</div>`. Trang thiếu bảng không có cả hai. Bản thử không gặp trang thiếu bảng nào, nên `thieu_bang.html` là trang thật đã cắt bảng.

**Trạng thái.** Mọi dòng đã thấy đều ghi "Còn hiệu lực". Chưa biết cổng ghi chữ gì khi số hết hiệu lực; code nên coi mọi giá trị khác "Còn hiệu lực" là không đạt.

**Hồ sơ cập nhật.** Danh sách chỉ có **một** dòng mỗi số, không phải nhiều dòng như Task 15 giả định. Các bản trước nằm ở popup lịch sử (`lichsu.jsp`, mẫu `lich_su.html` của hai hồ sơ): 2402699 có 3 bản, 220000596 có 4 bản. Trang chi tiết hiện nội dung **mới nhất**; link "Thông tin công bố" là PDF **gốc**, link "Thông tin công bố cập nhật" là thông báo thay đổi. Vì vậy với hồ sơ đã cập nhật phải ưu tiên trang chi tiết.

**Chi tiết.** Mỗi ô là `<p>- Nhãn: <span class="text_value">giá trị</span></p>`:

| Trường | Nhãn |
|---|---|
| Tên, chủng loại, mã, quy cách | mục 3: "Tên trang thiết bị y tế", "Chủng loại", "Mã sản phẩm", "Quy cách đóng gói (nếu có)" |
| Loại | "Loại trang thiết bị y tế": `TBYT Loại B` hoặc `TTBYT Loại B` |
| Cơ sở sản xuất | "Tên cơ sở sản xuất" |
| Chủ sở hữu | "Tên chủ sở hữu": mục 5 ở A, B; mục 4 ở C, D |
| Chủ sở hữu số | mục 1, "Tên cơ sở công bố" hoặc "Tên cơ sở đăng ký" |
| Phụ lục | Giá trị "Theo phụ lục" là link PDF, lặp ở nhiều ô. 2100277 đặt link này dưới chữ "ARES", nên nhận theo link trong ô, không theo chữ |

**Thu hồi.** 5 cột: STT, Mã hồ sơ, Thông tin hồ sơ (có "Đã thu hồi", "Ngày thu hồi"), Tên doanh nghiệp, Văn bản thu hồi. Bảng không có cột số lưu hành. Khoảng 2.859 trang × 10 dòng, nên tra từng số, không tải cả danh sách.

## 5. Mười hai hồ sơ

Cả 12: tìm thấy, "Còn hiệu lực", không có trong Văn bản thu hồi, loại A/B/C/D đúng tài liệu 04. Lấy đủ trang danh sách, chi tiết, file kết quả và phụ lục. Không tải ISO, giấy ủy quyền, nhãn, hướng dẫn sử dụng vì không dùng để đối chiếu.

| Thư mục | Số | Loại | Vị trí phụ lục | Khác tài liệu 04 |
|---|---|---|---|---|
| `a_oy_osr` | 240001800/PCBA-HN | A | File riêng | |
| `a_giay_dien_tim` | 220000596/PCBA-HCM | A | Văn bản đề nghị | Giấy monitor nay ghi 152mm x 90mm (cập nhật lần 1); tài liệu 04 ghi 90m theo bản gốc |
| `a_khung_banh` | 220001975/PCBA-HCM | A | File riêng | Phụ lục có cột Mã sản phẩm: R300, R400, R700, **R800**, A500, A600, **A800**. Tài liệu 04 ghi "Không ghi riêng", thiếu hai mã |
| `b_banh_vet_mo` | 260002566/PCBB-HCM | B | File riêng | Tài liệu 04: file kết quả (có ở cả hai) |
| `b_tam_x_quang` | 220002904/PCBB-HCM | B | File riêng | Như trên |
| `b_may_tho` | 230001133/PCBB-HN | B | Văn bản đề nghị | |
| `c_bom_tiem_dien` | 2602598ĐKLH/HTTB-ĐKKD | C | Văn bản đề nghị | Tài liệu 04: ảnh scan |
| `c_theo_doi_benh_nhan` | 2501300ĐKLH/BYT-HTTB | C | File riêng | |
| `c_myoglobin` | 2300926ĐKLH/BYT-HTTB | C | Văn bản đề nghị | Tài liệu 04: ảnh scan |
| `d_bung_du` | 2402699ĐKLH/BYT-HTTB | D | Văn bản đề nghị | |
| `d_syphilis` | 2503740ĐKLH/HTTB-ĐKKD | D | File riêng | Đủ bốn mã: 07P6001, 07P6010, 07P6022, 07P6032 |
| `d_chi_phau_thuat` | 2100277ĐKLH/BYT-TB-CT | D | File riêng | 90 mã; giấy ghi hạn 30/08/2026 |

Mẫu thêm: `b_ham_thao_lap` (260002566/PCBB-HN, loại B), `cbmb`, `thu_hoi.html` (mã 000.00.19.H26-241002-0013), `thu_hoi_khong_co.html`, `khong_co_du_lieu.html`, `thieu_bang.html`.

Trong `mong_doi.json`, các trường chính ghi giá trị **đọc được trên cổng**; chỗ khác tài liệu 04 ghi ở `khac_tai_lieu_04`. `tep` nối nhãn, địa chỉ với file lưu tại chỗ. `*.txt` là chữ pypdf trích, các trang cách nhau bằng `\f`; `van_ban_scan.txt` là ảnh scan thật của 2602598 (3 trang, 0 ký tự).

## 6. Đọc PDF bằng pypdf

**Đạt** (pypdf 6.21.4). Trích đủ mọi mã và chủng loại của 7 phụ lục riêng, không thiếu mục nào. Không bắt buộc thêm `pdfplumber`. v15 dùng pypdf 6.15.0, chưa thử.

Lưu ý cho Task 16:

- Chế độ mặc định của pypdf làm lệch cột: ô chủng loại nhảy xuống cuối dòng, có chỗ dính chữ (`REPUBLIC OFSP-8800`). `extract_text(extraction_mode="layout")` giữ được cột trên trang đã xem; nên dùng chế độ này.
- `pdfplumber` tách bảng đúng ngay ở cả 4 phụ lục đã thử, là phương án dự phòng. Frappe v16 đã có, v15 không có.
- Dòng 17 của 260002566/PCBB-HCM vắt sang trang 3: "Sunoptic Technologies," và "LLC" ở hai trang.
- Ô chủng loại có chuỗi giống mã nhưng không phải mã của dòng: `ML-0505`, `CT-1000`.
- Ngưỡng "dưới 20 ký tự là ảnh scan" không bắt được ảnh scan có lớp OCR kém. Ba thông báo cập nhật của 220000596 là loại này: 819 đến 2.735 ký tự nhưng sai chữ nặng.

## 7. Tỷ lệ lỗi, thời gian

120 yêu cầu, giãn cách trên 2 giây. 117 đạt ngay lần đầu. 3 lần 404 đều do bản thử gọi địa chỉ sai ở mục 3. Không lần nào hết giờ, lỗi máy chủ hay thiếu bảng: 0/117. Mẫu nhỏ, chạy một buổi sáng, nên chưa nói được về ban đêm hay lúc cổng tải cao; vẫn cần thử lại 3 lần như kế hoạch.

| Yêu cầu | Số lần | Trung vị | Lâu nhất |
|---|---|---|---|
| Danh sách | 39 | 0,74 giây | 2,48 giây |
| Thu hồi | 17 | 0,45 giây | 1,78 giây |
| Chi tiết | 17 | 0,19 giây | 1,52 giây |
| Lịch sử | 14 | 0,10 giây | 0,33 giây |
| Tệp PDF | 27 | 0,32 giây | 2,05 giây |
| Trang không tham số | 3 | 0,26 giây | 0,45 giây |

Một số cần 5 đến 6 yêu cầu (danh sách, chi tiết, thu hồi, 1 đến 2 tệp, lịch sử nếu có cập nhật). Tính ra khoảng 10 đến 13 giây mỗi số, phần lớn là giãn cách; 100 số khoảng 20 phút.

## 8. Dữ liệu cá nhân

Trang chi tiết công khai cả họ tên, số CCCD hoặc hộ chiếu, điện thoại, email người đại diện. **Bản chụp trang chi tiết lưu làm bằng chứng trên ERP (Task 18) sẽ chứa các dữ liệu này**; đề xuất lọc cùng cách trước khi lưu.

Cách lọc hồ sơ mẫu: thay giá trị các ô Họ và tên, CMND/Định danh/Hộ chiếu, ngày cấp, nơi cấp, Điện thoại, Fax, Email bằng `[đã xoá]`; xoá tên người ký; bỏ script, đầu và chân trang; bỏ metadata PDF. Kiểm lại:

1. So 94 giá trị đã xoá với toàn bộ file, kể cả chữ trong PDF: không còn giá trị nào (trừ ba tên địa danh dùng chung).
2. Tìm mẫu điện thoại, email, số 12 chữ số: chỉ còn mã số thuế công ty và mã sản phẩm 08252629190.
3. Đọc lại phần chữ của các trang và tệp đã lọc.

Các link trong HTML mẫu vẫn trỏ tới tệp công khai trên cổng.
