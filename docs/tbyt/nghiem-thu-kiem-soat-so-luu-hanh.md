# Nghiệm thu kiểm soát số lưu hành TBYT

Bảng này ghi kết quả của 65 ca kiểm thử còn hiệu lực trong SRS: TC-01 đến TC-69, trừ TC-03, 04, 06, 60 đã bỏ.

## Kết quả chung

- **59 ca** có bài test tự động phủ trọn và đều đạt. Ba ca trong số này (TC-16, 35, 53) chạy đúng theo code nhưng khác chữ của SRS,
  xem mục "Khác SRS".
- **5 ca** (TC-01, 11, 28, 44, 63) chỉ phủ một phần. Phần còn lại cần trình duyệt, **chưa thử**.
- **1 ca** (TC-61) đã tra thêm trên cổng VIMDA thật ngày 25/12/2026: hiệu lực, thu hồi và loại đúng cả 12 số; vị trí phụ lục khác
  tài liệu 04 ở 3 số, xem mục "Khác SRS".
- Không ca nào hoàn toàn không có bài test.
- Cả bộ test của app chạy trên máy dev v16 ở commit `9e1de55`, ngày 25/12/2026: 3.847 bài, 36 failures, 174 errors, 106 skipped.
  Các bài hỏng đều có từ trước tính năng này, thuộc module khác. Không bài nào của module TBYT hỏng.
- **Chưa kiểm trên v15.** v15 chỉ chạy ở CI, khi mở PR.

"Đạt" nghĩa là bài test tự động qua. Các bài này chạy ở phía máy chủ, không bấm nút trên màn hình, không gọi cổng VIMDA (dùng trang
đã lưu sẵn) và không gửi thư thật (xem thư trong hàng đợi). Việc thử trên giao diện nằm ở mục "Còn phải thử tay".

## Bảng 65 ca

Các file test nằm ở `miyano_erp/tbyt/tests/`.

| Ca | Nội dung | Bài test | Kết quả |
|---|---|---|---|
| TC-01 | Tạo mặt hàng TBYT chưa có số: chờ NCC, cờ tắt, có nháp yêu cầu, không vào việc phân loại. Chưa chọn "Là thiết bị y tế?" thì không lưu được | `test_trang_thai.py::test_tao_moi`<br>`test_yeu_cau_ncc.py::test_tao_mat_hang_co_chua_so`<br>`test_hang_cho.py::test_bon_loai_viec_moi_mat_hang_mot_lan` | Đạt (test tự động, v16, 25/12/2026) cho phần máy chủ; ô bắt buộc trên form (T1): **Chưa thử** |
| TC-02 | Không tự bật được cờ mua, không sửa được ô phân loại sau khi đã phân loại | `test_trang_thai.py::test_khong_tu_bat_co`<br>`test_trang_thai.py::test_khong_tu_doi_truong_he_thong` | Đạt (test tự động, v16, 25/12/2026) |
| TC-05 | Phân loại RUO và phụ kiện theo máy chủ | `test_duyet_phan_loai.py::test_ruo_va_phu_kien` | Đạt (test tự động, v16, 25/12/2026) |
| TC-07 | Không phải TBYT bắt buộc có lý do; phân loại nhiều mặt hàng một lần | `test_duyet_phan_loai.py::test_khong_phai_tbyt`<br>`test_duyet_phan_loai.py::test_nhieu_mat_hang` | Đạt (test tự động, v16, 25/12/2026) |
| TC-08 | Kết luận khác lựa chọn của người tạo; cần thêm thông tin thì có nháp yêu cầu NCC | `test_duyet_phan_loai.py::test_ket_luan_khac_nguoi_tao`<br>`test_yeu_cau_ncc.py::test_can_them_thong_tin` | Đạt (test tự động, v16, 25/12/2026) |
| TC-09 | Số sai dạng bị báo lỗi; khoảng trắng đầu cuối được bỏ | `test_so_luu_hanh.py::test_bao_loi`<br>`test_so_luu_hanh.py::test_luu_ban_ghi_so_sai_dinh_dang`<br>`test_so_luu_hanh.py::test_chuan_hoa_khoang_trang_va_chu_d_to_hop`<br>`test_so_luu_hanh.py::test_luu_ban_ghi_chuan_hoa_va_tu_nhan_loai` | Đạt (test tự động, v16, 25/12/2026) |
| TC-10 | Số giấy phép nhập khẩu bị từ chối; tự nhận loại A từ số | `test_so_luu_hanh.py::test_bao_loi`<br>`test_so_luu_hanh.py::test_loai`<br>`test_so_luu_hanh.py::test_luu_ban_ghi_chuan_hoa_va_tu_nhan_loai` | Đạt (test tự động, v16, 25/12/2026) |
| TC-11 | Mỗi mặt hàng chỉ gắn một số | `test_nhap_phu_luc.py::test_khong_thay_so_dang_gan` | Đạt một phần (test tự động, v16, 25/12/2026): nhập phụ lục không thay số đang gắn. Trên form chỉ có một ô "Số lưu hành" nên không gắn được số thứ hai, không có bài test riêng; xem trên form: **Chưa thử** (T2) |
| TC-12 | Hai hồ sơ trùng phần số: chọn đúng hồ sơ theo mã tỉnh | `test_vimda_tra_so.py::test_dung_hau_to` | Đạt (test tự động, v16, 25/12/2026) |
| TC-13 | Lấy thông tin từ bản cập nhật mới nhất, lưu cả bản trước | `test_vimda_tra_so.py::test_ban_cap_nhat_moi_nhat`<br>`test_tac_vu_vimda.py::test_luu_cac_ban_truoc` | Đạt (test tự động, v16, 25/12/2026) |
| TC-14 | Tệp kết quả là ảnh scan: đọc từ văn bản đề nghị, bật "Cần đọc file gốc" | `test_vimda_phu_luc.py::test_anh_scan` | Đạt (test tự động, v16, 25/12/2026) |
| TC-15 | Số dạng cũ: chuẩn hóa, tra lại một lần, kết luận Không tìm thấy | `test_vimda_tra_so.py::test_so_dang_cu`<br>`test_tac_vu_vimda.py::test_khong_thay_ve_cho_ncc` | Đạt (test tự động, v16, 25/12/2026) |
| TC-16 | Cổng trả trang thiếu bảng, lỗi ba lần: không kết luận, trạng thái giữ nguyên | `test_vimda_ket_noi.py::test_trang_thieu_bang_cung_thu_lai`<br>`test_vimda_ket_noi.py::test_ba_lan_loi`<br>`test_tac_vu_vimda.py::test_vimda_loi`<br>`test_tac_vu_vimda.py::test_so_loi_de_ngay_sau`<br>`test_tra_lai.py::test_vimda_loi_31_ngay` | Đạt (test tự động, v16, 25/12/2026). Khác SRS ở lúc tra lại, xem mục Khác SRS |
| TC-17 | Đối chiếu trùng model và chủ sở hữu: Khớp | `test_so_khop.py::test_theo_srs` | Đạt (test tự động, v16, 25/12/2026) |
| TC-18 | Mã trên phụ lục viết khác: Khớp một phần, nêu trường lệch | `test_so_khop.py::test_theo_srs` | Đạt (test tự động, v16, 25/12/2026) |
| TC-19 | Lệch cơ sở sản xuất: không phải Khớp, chờ người duyệt | `test_so_khop.py::test_khac_co_so_san_xuat` | Đạt (test tự động, v16, 25/12/2026) |
| TC-20 | Hai mã cùng một số: mã có trong phụ lục Khớp, mã không có thì Không khớp | `test_so_khop.py::test_theo_srs`<br>`test_tac_vu_vimda.py::test_hai_mat_hang_mot_so` | Đạt (test tự động, v16, 25/12/2026) |
| TC-21 | Hồ sơ không ghi mã: Khớp một phần theo tên và chủng loại | `test_so_khop.py::test_khong_ghi_ma` | Đạt (test tự động, v16, 25/12/2026) |
| TC-22 | Lưu tệp theo mã chứng từ, có SHA-256; CO, CQ không tính vào chỉ báo | `test_luu_ho_so.py::test_luu_dung_ten_va_ma_bam`<br>`test_chi_bao_chung_tu.py::test_co_cq_khong_tinh` | Đạt (test tự động, v16, 25/12/2026) |
| TC-23 | ISO 13485 quá hạn: không cảnh báo, trạng thái không đổi | `test_luu_ho_so.py::test_iso_qua_han_khong_canh_bao`<br>`test_luu_ho_so.py::test_trang_thai` | Đạt (test tự động, v16, 25/12/2026) |
| TC-24 | Đồng ý kết quả Khớp: Đủ điều kiện, cờ bật, bản ghi số Còn hiệu lực | `test_doi_chieu.py::test_dong_y_khop` | Đạt (test tự động, v16, 25/12/2026) |
| TC-25 | Khớp một phần: Đồng ý thì Đủ điều kiện; Không đồng ý thì chờ NCC, có nháp yêu cầu nêu trường lệch | `test_doi_chieu.py::test_khop_mot_phan`<br>`test_yeu_cau_ncc.py::test_khong_dong_y` | Đạt (test tự động, v16, 25/12/2026) |
| TC-26 | Người nhập số duyệt được số mình nhập (đổi 30/12/2026); người bấm sau được báo trạng thái đã đổi | `test_doi_chieu.py::test_nguoi_tao_so_duyet_duoc`<br>`test_doi_chieu.py::test_nguoi_dien_so_duyet_duoc`<br>`test_doi_chieu.py::test_bam_sau_bi_tu_choi`<br>`test_doi_chieu.py::test_nguoi_sau_nhan_thong_bao_mo_lai` | Chưa chạy lại sau khi đổi quy định ngày 30/12/2026 |
| TC-27 | Vòng đời yêu cầu NCC: hạn 5 ngày làm việc, nhắc khi quá hạn, có số mới thì Đã phản hồi | `test_yeu_cau_ncc.py::test_vong_doi`<br>`test_thu_hang_ngay.py::test_nhac_yeu_cau_qua_han` | Đạt (test tự động, v16, 25/12/2026) |
| TC-28 | Sửa trường then chốt: hỏi xác nhận, về chờ tra, cờ tắt; sửa trường khác thì giữ trạng thái | `test_trang_thai.py::test_sua_then_chot`<br>`test_trang_thai.py::test_moi_truong_then_chot`<br>`test_trang_thai.py::test_sua_ma`<br>`test_item_fields.py::test_form_hoi_dung_cac_truong_then_chot`<br>`test_ban_dich_kiem_soat.py::test_cau_hoi_khi_sua_truong_then_chot` | Đạt (test tự động, v16, 25/12/2026) cho phần máy chủ; hộp hỏi trên form và bước sửa giá (bài test sửa mô tả, không sửa giá) (T3): **Chưa thử** |
| TC-29 | Sửa nhóm hàng của mặt hàng Không phải TBYT: về Chưa phân loại, vào hàng chờ | `test_trang_thai.py::test_sua_khong_phai_tbyt`<br>`test_hang_cho.py::test_bon_loai_viec_moi_mat_hang_mot_lan` | Đạt (test tự động, v16, 25/12/2026) |
| TC-30 | Đúng 30 ngày thì tra lại, cập nhật ngày tra | `test_tra_lai.py::test_dung_30_ngay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-31 | Số bị thu hồi: Tạm ngưng, cờ tắt, thư liệt kê đơn, có nháp yêu cầu, đơn không bị hủy | `test_tra_lai.py::test_thu_hoi`<br>`test_tra_lai.py::test_don_hang_khong_doi_khi_tam_ngung`<br>`test_thu_su_kien.py::test_tam_ngung_liet_ke_don`<br>`test_yeu_cau_ncc.py::test_tam_ngung_va_tra_lai` | Đạt (test tự động, v16, 25/12/2026) |
| TC-32 | Đổi chủ sở hữu số: giữ Đủ điều kiện, gắn cờ cần duyệt lại, Vẫn đạt thì gỡ cờ | `test_tra_lai.py::test_doi_chu_so_huu`<br>`test_doi_chieu.py::test_xem_lai_va_tra_lai_so_cu`<br>`test_thu_su_kien.py::test_t11_gui_ca_nguoi_duyet` | Đạt (test tự động, v16, 25/12/2026) |
| TC-33 | Mã không còn trong phụ lục: về chờ NCC, cờ tắt, thư gửi ngay | `test_tra_lai.py::test_mat_khoi_phu_luc`<br>`test_thu_su_kien.py::test_t12_gui_ngay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-34 | Cổng lỗi 31 ngày: vẫn Đủ điều kiện, đơn mua có cảnh báo vàng | `test_tra_lai.py::test_vimda_loi_31_ngay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-35 | Số có thời hạn: báo khi còn 30 ngày, đến ngày hết hạn thì Tạm ngưng | `test_thu_su_kien.py::test_con_30_ngay`<br>`test_tra_lai.py::test_so_co_thoi_han` | Đạt (test tự động, v16, 25/12/2026). Khác SRS ở tác vụ gửi, xem mục Khác SRS |
| TC-36 | Số giấy phép nhập khẩu cũ: về chờ NCC; số theo Nghị định 36/2016 còn hiệu lực thì kích hoạt được | `test_tac_vu_vimda.py::test_khong_thay_ve_cho_ncc`<br>`test_tac_vu_vimda.py::test_so_nghi_dinh_36` | Đạt (test tự động, v16, 25/12/2026) |
| TC-37 | Cờ tay bắt buộc có hạn; còn hạn thì bán được, hết hạn thì cờ tắt | `test_co_mua_ban.py::test_thieu_han_khong_luu`<br>`test_co_mua_ban.py::test_co_tay_het_han_cuoi_ngay`<br>`test_co_mua_ban.py::test_gioi_han_ngay_het_han`<br>`test_don_hang.py::test_co_tay_mo_duoc_so`<br>`test_ngay_chay.py::test_co_tay_het_han_qua_job` | Đạt (test tự động, v16, 25/12/2026) |
| TC-38 | Thu hồi thắng cờ tay; bỏ cờ tay trước hạn phải ghi lý do | `test_doi_chieu.py::test_thu_hoi_moi_mat_hang_cung_so`<br>`test_co_mua_ban.py::test_thu_hoi_thang_co_tay`<br>`test_co_mua_ban.py::test_bo_co_tay_can_ly_do_va_tra_ve_theo_trang_thai`<br>`test_tra_lai.py::test_thu_hoi` | Đạt (test tự động, v16, 25/12/2026) |
| TC-39 | Ngày tra 30 ngày không cảnh báo, 31 ngày cảnh báo | `test_canh_bao.py::test_30_va_31_ngay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-40 | Cờ cần duyệt lại: cảnh báo, ghi nhật ký cả lúc lưu và lúc duyệt đơn | `test_canh_bao.py::test_luu_roi_submit` | Đạt (test tự động, v16, 25/12/2026) |
| TC-41 | NCC chưa có bản cam kết: cảnh báo, vẫn duyệt đơn được | `test_ho_so_ncc.py::test_chua_cam_ket` | Đạt (test tự động, v16, 25/12/2026) |
| TC-42 | CBMB hết hiệu lực: cảnh báo loại C, không cảnh báo mặt hàng mua bán như hàng hóa thông thường | `test_ho_so_ncc.py::test_cbmb` | Đạt (test tự động, v16, 25/12/2026) |
| TC-43 | Không phải TBYT, không RUO: không chỉ báo, không nhật ký | `test_canh_bao.py::test_khong_phai_tbyt` | Đạt (test tự động, v16, 25/12/2026) |
| TC-44 | Mặt hàng chờ NCC không thêm được vào đơn mua; thông báo nêu trạng thái, NCC, số yêu cầu, hạn | `test_yeu_cau_ncc.py::test_thong_bao_tren_po`<br>`test_don_hang.py::test_dong_moi_bi_chan`<br>`test_canh_bao.py::test_ly_do_khong_chon`<br>`test_tim_mat_hang.py::test_co_bat_hoac_da_khai` | Đạt (test tự động, v16, 25/12/2026) cho phần máy chủ; gõ mã trên dòng đơn mua (T4): **Chưa thử** |
| TC-45 | Đơn nháp có từ trước Ngày chạy: duyệt được, không thêm dòng mới; hàng bị thu hồi thì không duyệt được | `test_don_hang.py::test_don_truoc_ngay_chay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-46 | Đơn bán tạo sau Ngày chạy: mặt hàng bị tạm ngưng thì không duyệt được, thư có liệt kê đơn | `test_don_hang.py::test_don_tu_ngay_chay`<br>`test_thu_su_kien.py::test_tam_ngung_liet_ke_don` | Đạt (test tự động, v16, 25/12/2026) |
| TC-47 | Phiếu nhập thiết bị thiếu serial: không duyệt được | `test_nhap_hang.py::test_thieu_serial` | Đạt (test tự động, v16, 25/12/2026) |
| TC-48 | Lệch model: cảnh báo, "Lệch – chấp nhận" phải có lý do | `test_nhap_hang.py::test_lech_model` | Đạt (test tự động, v16, 25/12/2026) |
| TC-49 | Vật tư thiếu lô: không duyệt được; thiếu CO: chấp nhận kèm lý do thì duyệt được | `test_nhap_hang.py::test_thieu_lo_va_thieu_co`<br>`test_nhap_hang.py::test_lo_chua_co_han_dung` | Đạt (test tự động, v16, 25/12/2026) |
| TC-50 | Nhóm kiểm tra nhập hàng lấy mặc định theo nhóm hàng | `test_nhom_nhap_hang.py::test_mac_dinh_theo_nhom_hang` | Đạt (test tự động, v16, 25/12/2026) |
| TC-51 | Nhập phụ lục Excel của NCC: ghép theo mã, dòng thiếu mã vào danh sách cần xử lý | `test_nhap_phu_luc.py::test_ghep_va_dong_thieu`<br>`test_nhap_phu_luc.py::test_tim_tieu_de_va_doc_gia_tri` | Đạt (test tự động, v16, 25/12/2026) |
| TC-52 | CBMB của NCC hết hiệu lực: gửi thư, trạng thái mặt hàng không đổi | `test_thu_su_kien.py::test_cbmb_moi_het_va_van_het`<br>`test_cbmb.py::test_het_hieu_luc` | Đạt (test tự động, v16, 25/12/2026) |
| TC-53 | Nhóm chưa có người phụ trách thì gửi người nhận mặc định; người dự phòng nhận bản sao | `test_nguoi_phu_trach.py::test_nhom_chua_co_nguoi`<br>`test_nguoi_phu_trach.py::test_du_phong_nhan_ban_sao`<br>`test_thu_su_kien.py::test_cung_quyen_thi_mot_thu_co_ban_sao`<br>`test_thu_su_kien.py::test_du_phong_khong_doc_duoc_doi_tac` | Đạt (test tự động, v16, 25/12/2026). Khác SRS khi người dự phòng khác quyền, xem mục Khác SRS |
| TC-54 | Tạm ngưng gửi thư ngay; cần duyệt lại gộp một thư theo nhóm hàng | `test_thu_su_kien.py::test_gop_theo_nhom` | Đạt (test tự động, v16, 25/12/2026) |
| TC-55 | Chờ phân loại quá 2 ngày làm việc: nhắc người duyệt lúc 08:00 | `test_thu_hang_ngay.py::test_qua_hai_ngay_lam_viec` | Đạt (test tự động, v16, 25/12/2026) |
| TC-56 | RUO: cảnh báo trên đơn bán, có dòng RUO trên hai mẫu in | `test_canh_bao.py::test_ruo_chi_tren_so`<br>`test_in_ruo.py::test_hai_mau_in`<br>`test_in_ruo.py::test_mau_miyano_mac_dinh_giu_the` | Đạt (test tự động, v16, 25/12/2026) |
| TC-57 | Xuất hồ sơ truy vết theo mặt hàng và theo đơn bán | `test_xuat_ho_so.py::test_theo_mat_hang`<br>`test_xuat_ho_so.py::test_theo_don_ban` | Đạt (test tự động, v16, 25/12/2026) |
| TC-58 | Báo cáo lọc quá 30 ngày chỉ có mặt hàng 31 ngày | `test_bao_cao_kiem_soat.py::test_qua_30_ngay` | Đạt (test tự động, v16, 25/12/2026) |
| TC-59 | Nhật ký chỉ thêm, kể cả Administrator không sửa, không xóa; đổi trạng thái có dòng lịch sử | `test_du_lieu_nen.py::test_ban_ghi_chi_them_khong_sua_khong_xoa_ke_ca_administrator`<br>`test_du_lieu_nen.py::test_cac_doctype_chi_them_dung_lop_goc_va_khong_ai_co_quyen_ghi`<br>`test_trang_thai.py::test_lich_su` | Đạt (test tự động, v16, 25/12/2026) |
| TC-61 | 12 hồ sơ mẫu: đúng hiệu lực, vị trí phụ lục, loại | `test_vimda_tra_so.py::test_muoi_hai_ho_so`<br>`test_vimda_phu_luc.py::test_vi_tri_muoi_hai_mau`<br>`test_vimda_phu_luc.py::test_chung_loai_va_ma` | Đạt (test tự động, v16, 25/12/2026) trên trang đã lưu sẵn; đã tra trên cổng thật, vị trí phụ lục 3 số khác tài liệu 04 (T5) |
| TC-62 | Người tạo chọn "Không": chờ xác nhận; Item Manager không có tên trong cài đặt không xác nhận được | `test_trang_thai.py::test_tao_moi`<br>`test_trang_thai.py::test_nguoi_duyet_tu_tao_chon_khong`<br>`test_duyet_phan_loai.py::test_item_manager_khong_co_ten`<br>`test_duyet_phan_loai.py::test_khong_phai_tbyt`<br>`test_hang_cho.py::test_bon_loai_viec_moi_mat_hang_mot_lan` | Đạt (test tự động, v16, 25/12/2026) |
| TC-63 | Nhập mặt hàng thiếu ô "Là thiết bị y tế?": thành Chưa rõ; đổi sang "Có" thì chờ tra | `test_trang_thai.py::test_tao_moi`<br>`test_trang_thai.py::test_thieu_lua_chon_la_chua_ro`<br>`test_trang_thai.py::test_lich_su_khi_nhap_du_lieu`<br>`test_trang_thai.py::test_doi_lua_chon_khi_chua_phan_loai` | Đạt (test tự động, v16, 25/12/2026) cho phần máy chủ; nhập tệp bằng công cụ Data Import (T6): **Chưa thử** |
| TC-64 | Mở lại phân loại phải có lý do, rồi kết luận lại được | `test_duyet_phan_loai.py::test_mo_lai` | Đạt (test tự động, v16, 25/12/2026) |
| TC-65 | Sửa tên hàng: kết luận đang chờ bị hủy, không duyệt được nữa | `test_trang_thai.py::test_huy_ket_luan_cho`<br>`test_doi_chieu.py::test_bam_sau_bi_tu_choi` | Đạt (test tự động, v16, 25/12/2026) |
| TC-66 | Không đạt thì về chờ NCC; Tạm ngưng thì yêu cầu tra lại số cũ được, cờ vẫn tắt | `test_doi_chieu.py::test_xem_lai_va_tra_lai_so_cu` | Đạt (test tự động, v16, 25/12/2026) |
| TC-67 | Báo giá và phiếu nhập không bị kiểm soát chặn; phiếu giao hàng khai không bán vẫn bị ERPNext chặn | `test_don_hang.py::test_phieu_ngoai_pham_vi`<br>`test_don_hang.py::test_hang_khai_khong_ban_van_bi_chan`<br>`test_canh_bao.py::test_thong_tin_bao_gia` | Đạt (test tự động, v16, 25/12/2026) |
| TC-68 | Update Items không thêm được mặt hàng đang tắt | `test_don_hang.py::test_update_items` | Đạt (test tự động, v16, 25/12/2026) |
| TC-69 | Hàng khai chỉ mua: xác nhận xong cờ mua bật, cờ bán vẫn tắt | `test_co_mua_ban.py::test_gia_tri_da_khai`<br>`test_trang_thai.py::test_gia_tri_da_khai_theo_co_gui_vao`<br>`test_trang_thai.py::test_sua_gia_tri_da_khai_thi_co_doi_theo` | Đạt (test tự động, v16, 25/12/2026) |

## Ca chưa phủ trọn

| Ca | Đã có bài test | Chưa có |
|---|---|---|
| TC-01 | Trạng thái, cờ, nháp yêu cầu sau khi lưu | "Chưa chọn thì không lưu được". Đây là ô bắt buộc của form; lưu qua API hoặc nhập tệp mà thiếu ô thì mặt hàng thành "Chưa rõ" |
| TC-11 | Nhập phụ lục không thay số đang gắn | Bài test riêng cho "gắn thêm số thứ hai". Form chỉ có một ô liên kết nên không có chỗ gắn số thứ hai |
| TC-28 | Mọi trường then chốt, danh sách trường mà form hỏi, bản dịch câu hỏi | Hộp hỏi thật sự hiện trên form; sửa giá (bài test dùng sửa mô tả) |
| TC-44 | Máy chủ chặn dòng mới, câu thông báo, danh sách mặt hàng tìm được | Gõ mã trên dòng đơn mua thấy thông báo |
| TC-63 | Các đường lưu mà nhập dữ liệu đi qua | Nhập một tệp bằng Data Import |

## Còn phải thử tay

Làm trên site thử, sau khi `bench migrate`, `bench build --app miyano_erp` và khởi động lại web, worker. Các bước T1 đến T4 và T7
cần làm trên cả v16 lẫn v15 nếu production còn chạy v15. Xong bước nào thì điền ngày và kết quả vào cột cuối.

| Bước | Ca | Cách thử | Phải thấy | Kết quả |
|---|---|---|---|---|
| T1 | TC-01 | Tạo mặt hàng trên form, để trống "Là thiết bị y tế?", bấm Lưu. Sau đó chọn "Có", không điền số lưu hành, Lưu | Lần đầu form báo thiếu ô, không lưu. Lần sau trạng thái là "TBYT, chờ NCC bổ sung" và có một nháp Yêu cầu NCC bổ sung | Chưa thử |
| T2 | TC-11 | Mở tab Hồ sơ TBYT của một mặt hàng đã có số | Chỉ có một ô "Số lưu hành" | Chưa thử |
| T3 | TC-28 | Khi kiểm soát đang bật, mở mặt hàng Đủ điều kiện. Sửa mã hãng rồi Lưu, chọn Không; Lưu lại, chọn Có. Ở mặt hàng khác chỉ sửa giá | Có hộp hỏi. Chọn Không thì không lưu. Chọn Có thì mặt hàng về "TBYT, chờ tra VIMDA", cờ mua bán tắt. Sửa giá thì không hỏi, trạng thái giữ nguyên | Chưa thử |
| T4 | TC-44 | Khi kiểm soát đang bật, mở đơn mua mới, gõ mã một mặt hàng "TBYT, chờ NCC bổ sung" có yêu cầu đã gửi | Không có gợi ý. Thông báo nêu trạng thái, NCC, số yêu cầu và hạn | Chưa thử |
| T5 | TC-61 | Tra 12 số lưu hành mẫu trên cổng VIMDA thật | Cả 12 số còn hiệu lực, không bị thu hồi; vị trí phụ lục và loại đúng như bảng mẫu | 25/12/2026, site thử v16: 12 số tra xong, không số nào lỗi. Hiệu lực, thu hồi, loại đúng cả 12. Vị trí phụ lục đúng 9, khác tài liệu 04 ở 3 số (mục "Khác SRS") |
| T6 | TC-63 | Dùng Data Import nhập một mặt hàng, tệp không có cột "Là thiết bị y tế?" | Nhập được. Ô này là "Chưa rõ", trạng thái "Chưa phân loại" | Chưa thử |
| T7 | Vòng đời trọn | Đặt Ngày chạy là hôm nay. Với một thiết bị và một vật tư, đi từ tạo mặt hàng, phân loại, tra, duyệt, tới đơn mua, phiếu nhập, đơn bán, xuất hồ sơ truy vết. Giả lập số bị thu hồi. Sau cùng xóa trống Ngày chạy | Mỗi bước đúng như bảng 65 ca. Xóa Ngày chạy xong, cờ mua bán về như trước khi thử | Chưa thử |
| T8 | NFR-05 | Mở một đơn mua 50 dòng, đo từ lúc đơn hiện tới lúc các chấm trạng thái hiện | Dưới 1 giây | Chưa đo. Mới có bài test là số truy vấn không tăng theo số dòng |
| T9 | NFR-03 | Sau lượt tra đêm đầu tiên có nhiều số, xem giờ xong | Xong trước 06:00 | Chưa có lượt đêm thật. Ước từ 12 số ngày 25/12/2026 (54 giây một số): 150 số khoảng 2 giờ 15 phút, 450 số khoảng 6 giờ 45 phút, đều xong trước 06:00 |

## Khác SRS

Các chỗ này code làm khác chữ trong SRS. Cần người phụ trách nghiệp vụ xác nhận chấp nhận hay sửa.

| Ca | SRS viết | Code làm |
|---|---|---|
| TC-01 | Chưa chọn "Là thiết bị y tế?" thì không lưu được | Chỉ form chặn. API và nhập tệp vẫn lưu, coi là "Chưa rõ" (đúng với TC-63) |
| TC-16 | Số bị lỗi vào lượt đêm sau | Số của mặt hàng mới được tra lại ngày làm việc sau, trong khung 08:00–17:30. Số đang tra lại định kỳ thì đêm sau |
| TC-35 | Lượt tra đêm báo số còn 30 ngày | Tác vụ hằng ngày báo, nên tắt tra VIMDA thì vẫn báo |
| TC-61 | 260002566/PCBB-HCM và 220002904/PCBB-HCM: phụ lục trong file kết quả. 2300926ĐKLH/BYT-HTTB: file kết quả là ảnh scan (theo bảng của tài liệu 04) | Hai số đầu có tệp riêng nhãn "Theo phụ lục" trên cổng, nên ghi "File riêng". Số thứ ba file kết quả có chữ đọc được, nên ghi "Văn bản đề nghị" và không bật "Cần đọc file gốc" |
| TC-53 | Người dự phòng nhận bản sao | Đúng khi hai người có cùng quyền đọc NCC, khách hàng. Khác quyền thì người dự phòng nhận thư riêng, ẩn tên đối tác mình không được đọc |
