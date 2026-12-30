# TBYT (hồ sơ pháp lý và kiểm soát số lưu hành) — lưu ý khi triển khai

Module có hai phần: hồ sơ pháp lý (chứng từ theo phân loại, báo cáo tình trạng hồ sơ) và kiểm soát
số lưu hành. Kiểm soát chỉ cho mua, bán một mặt hàng khi trạng thái kiểm soát là Đủ điều kiện hoặc
Không phải TBYT, hoặc khi người duyệt đặt cờ tay. File này nói về phần kiểm soát.

## Bật, tắt kiểm soát

- **Không đặt Ngày chạy trước khi xong cả 4 đợt.** Trước đó hàng y tế chưa có đủ đường để lên Đủ
  điều kiện: đặt Ngày chạy là dừng mua bán hàng loạt mặt hàng. Các bước chuẩn bị ở [hướng dẫn Ngày chạy](huong-dan-ngay-chay.md).
- Ngày chạy trống thì không cờ mua bán nào đổi, không đơn nào bị chặn. Thay đổi thấy ngay sau khi cài:
  - ô "Là thiết bị y tế?" bắt buộc khi tạo mặt hàng trên form;
  - ô "Là thiết bị / vật tư y tế" chỉ đọc và không còn tự tích theo nhóm hàng.
- **Tắt khẩn cấp:** mở TBYT Settings (Cài đặt TBYT), xóa trống Ngày chạy, lưu. Cờ mua, cờ bán của mọi mặt hàng trở về
  giá trị đã khai ("Dùng để mua", "Dùng để bán"), kể cả mặt hàng đang có cờ tay. Trạng thái, lịch sử,
  cờ tay vẫn còn trong dữ liệu.
- Khi đang kiểm soát, Ngày chạy chỉ xóa trống được, không đổi sang ngày khác.
- Hộp xác nhận khi lưu Ngày chạy có hai con số, có thể khác nhau:
  - "mặt hàng không mua bán được" đếm mọi mặt hàng đang dùng mà kiểm soát sẽ tắt ít nhất một cờ đang bật, tính theo
    cờ tay còn hạn **hôm nay**;
  - phần trăm "đã xong" chia theo nhóm. Nhóm có đơn đang mở chỉ xét chiều mà đơn cần (đơn mua cần mua, đơn bán cần bán);
    nhóm phát sinh trong 6 tháng coi là xong khi đã duyệt hoặc có cờ tay đang cho mua hay bán. Cờ tay tính đến **Ngày chạy**,
    và không xét ô khai có mua, có bán.
- **Tới Ngày chạy mà chưa kích hoạt:** tác vụ đêm gặp xung đột với phiên khác thì tự thử lại, tối đa 3 lần. Vẫn hỏng thì:
  - người nhận mặc định nhận email (chưa có thì người duyệt), nếu đã bật gửi email;
  - xem Error Log "TBYT: tác vụ đêm kích hoạt, tính cờ mua bán bị lỗi", và Scheduled Job Log của `tac_vu_hang_dem`. Redis
    hỏng thì không có Error Log này, xem tệp log `tbyt` của site;
  - xử lý nguyên nhân rồi bấm **Kích hoạt ngay** trong Cài đặt TBYT, hoặc chờ đêm sau. Các đêm thường hỏng cũng báo ở
    Error Log đó: cờ mua bán giữ như hôm trước tới lần chạy sau.

## Trước khi dùng

- Phải `bench migrate`, `bench build --app miyano_erp`, rồi khởi động lại web và worker. Chưa khởi động lại mà trình duyệt
  đã nạp script mới thì form báo lỗi không tìm thấy hàm.
- Chưa migrate thì không tạo được Yêu cầu NCC bổ sung: số YC-NCC lấy từ một SEQUENCE trong MariaDB, chỉ `bench migrate` mới tạo.
- **Nhập bản cam kết đã ký của các NCC trước Ngày chạy.** Từ Ngày chạy, mọi dòng TBYT trên đơn mua của NCC chưa có
  cam kết đều hiện cảnh báo.
- Người duyệt phải có tên trong TBYT Settings **và** có vai trò Item Manager, kể cả tài khoản Administrator.
- Nút Đặt cờ tay chỉ hiện khi đang kiểm soát, nên trước Ngày chạy không đặt cờ tay được trên form, dù báo cáo sẵn sàng có tính cờ tay.
- **Cần ít nhất hai người:** người nhập số lưu hành không tự duyệt được kết quả tra của số đó.
- **Người duyệt không nên có User Permission loại Supplier, Account, Price List hoặc Customer.** Các loại này có ở bảng con của
  mặt hàng: Hàng chờ duyệt vẫn liệt kê mặt hàng nhưng mở chi tiết thì bị từ chối. Kiểm trên site chính trước Ngày chạy.
- Nhà cung cấp có số CBMB sai dạng (đúng dạng là 9 chữ số + `/PCBMB-` + mã tỉnh) bị cảnh báo trên đơn mua loại B, C, D, không bị
  chặn. Lọc "CBMB không đạt" ở báo cáo Hồ sơ NCC để có danh sách cần sửa.
- Bản ghi số có từ trước để trống "Người nhập số" (`nguoi_nhap_so`), nên với các bản ghi này hệ thống
  chỉ chặn được người tạo bản ghi tự duyệt. Ai từng điền số vào bản ghi do người khác tạo thì không bị nhận ra.

## Nâng ERPNext

Bản vá `tbyt/core_patches.py` sửa hàm `validate_item_type` của ERPNext (`erpnext.controllers.buying_controller`)
để chỉ đơn mua, đơn bán bị chặn. Bản vá so mã băm của hàm gốc; hiện nhận v15.128.0 và v16.63.0.

- Bản ERPNext mới đổi hàm này thì bản vá **không được áp**. Phải đọc lại hàm gốc, xem đoạn neo còn đúng chỗ, rồi mới thêm mã băm.
- Mã băm lệch khi **đang kiểm soát**: ERPNext chặn cả báo giá, phiếu nhập, phiếu giao, hoá đơn của mặt
  hàng bị tắt cờ. Dấu hiệu là mỗi ngày một dòng Error Log tên "TBYT: core patch not applied".
- Mã băm lệch khi chưa kiểm soát: không đặt được Ngày chạy, form báo bản vá không khớp.

## Hành vi cố ý

- **Cờ tay Bật không có tác dụng khi số lưu hành đã bị thu hồi.** Máy chủ vẫn ghi dòng cờ; form báo rõ khi đặt.
- Form mặt hàng chỉ hiện nhãn trạng thái, lịch sử và nút Đặt cờ tay khi đang kiểm soát. Nút Mở lại phân
  loại, Tra lại số cũ hiện cho người duyệt cả trước Ngày chạy, vì hàng cũ được phân loại trong giai đoạn đó.
- Số YC-NCC có thể nhảy cóc (ví dụ 00012 rồi 00014): lần tạo bị hủy giữa chừng vẫn dùng mất một số. Không phải mất dữ liệu.
- Phần "việc cần làm" gợi ý sẵn trong Yêu cầu NCC lấy từ bản dịch (`translations/vi.csv`). Đổi câu ở đó thì các nháp đã có
  giữ câu cũ: hệ thống coi đó là chữ người dùng viết nên không thay, chỉ thêm câu mới bên dưới. Sửa tay câu cũ trong nháp.
- Lý do, ghi chú hệ thống tự viết luôn **lưu bằng tiếng Việt**, chỉ dịch lúc hiện trên Hàng chờ duyệt, lịch sử ở form mặt hàng và
  dòng thời gian của Yêu cầu NCC. Mẫu câu ở `tbyt/cau_ly_do.py`: thêm câu mới thì khai mẫu ở đó, thêm bản dịch vào `en.csv`, `ja.csv`.
  Mở thẳng TBYT Status Log hoặc TBYT VIMDA Check thì vẫn thấy câu gốc. Đổi chữ của một mẫu thì câu đã lưu không còn được dịch.
- Dòng "Chỉ dùng cho nghiên cứu (RUO)" in trên Phiếu giao hàng, Hóa đơn bán hàng **cả trước Ngày chạy**, hễ mặt hàng có cờ
  RUO. Mẫu Standard, các mẫu Tax Invoice và Sales Invoice Return không in tên hàng nên không có dòng này.
- Đổi mã mặt hàng có tên trùng mã thì ERPNext đổi luôn tên. Việc này **không** đưa mặt hàng về chờ tra lại.
- Gộp mã bị chặn khi một trong hai mã còn cờ tay hiệu lực; người duyệt phải bỏ cờ trước.
- Biến thể:
  - Hàng mẫu đang bị tắt bán mà lưu biến thể với cờ bán = 0 thì hệ thống coi đó là giá trị chép từ mẫu, không phải người dùng
    khai không bán. Muốn khai không bán thì bỏ tích "Dùng để bán" trên biến thể. Cờ mua cũng vậy.
  - Hàng mẫu có trên 30 biến thể: ERPNext cập nhật các biến thể bằng job nền, nên biến thể đổi sau khi lưu mẫu một lúc.
- Các trường TBYT trên mặt hàng theo `tbyt/custom/item.json`: sửa tay bằng Customize Form sẽ bị ghi đè khi migrate.

## Người phụ trách nhóm hàng

- Danh sách "Người phụ trách nhóm hàng TBYT" (`TBYT Item Group Owner`): mỗi nhóm hàng một người chính, một người dự phòng. Chỉ người duyệt sửa được.
- Nhóm không có dòng riêng thì lấy nhóm cha gần nhất. Người chính đã nghỉ thì gửi người dự phòng.
  Không có ai, hoặc cả hai đã nghỉ, thì gửi người nhận mặc định.
- Người dự phòng nhận bản sao khi cùng quyền đọc NCC, khách hàng với người chính; khác quyền thì nhận thư riêng. Thư danh sách đơn của
  Ngày chạy luôn gửi riêng từng người.

## Lịch các tác vụ

Giờ của máy chủ, khai trong `hooks.py`; đổi lịch phải `bench migrate`.

| Khi nào | Hàm (trong `miyano_erp.tbyt`) | Việc | Chỉ chạy khi |
|---|---|---|---|
| Mỗi giờ 08:00–17:00, thứ Hai đến thứ Sáu | `tac_vu_vimda.tra_hang_moi` | Tra bù số của mặt hàng chờ tra; lượt tự dừng lúc 17:30 | Bật `bat_tra_vimda`, là ngày làm việc |
| 22:00 mỗi đêm | `tac_vu_vimda.tra_lai_dinh_ky` | Tra lại số đến hạn (`so_ngay_tra_lai`, mặc định 30 ngày), số CBMB của NCC, gửi thư gộp; dừng lúc 06:00 | Bật `bat_tra_vimda` |
| 08:00 mỗi ngày | `thu_hang_ngay.gui_hang_ngay` | Thư cho người duyệt, nhắc yêu cầu NCC quá hạn | Bật `bat_email`, là ngày làm việc |
| Hằng ngày | `expiry.update_document_status` | Số, chứng từ hết hạn; báo số sắp hết hạn | Luôn chạy; thư cần `bat_email` |
| Hằng ngày | `co_mua_ban.tac_vu_hang_dem` | Kích hoạt khi tới Ngày chạy, tính lại cờ (cờ tay hết hạn), xóa tệp ZIP hồ sơ truy vết cũ | Luôn chạy; tính cờ khi đang kiểm soát |

Ngày làm việc: thứ Hai đến thứ Sáu, trừ Holiday List mặc định của công ty mặc định.

## Tra VIMDA

- Công tắc `bat_tra_vimda` trong TBYT Settings, mặc định tắt. Tắt thì không lượt nào gọi cổng.
- Một số có thể có nhiều hồ sơ của các công ty khác nhau (thật: 2100031ĐKLH/BYT-TB-CT, của USM Healthcare và Cao Khả).
  `so_khop.chon_ho_so` chọn hồ sơ cho từng mặt hàng: hồ sơ đã duyệt, rồi hồ sơ khớp nhất. Một hồ sơ bị thu hồi thì chỉ mặt
  hàng của nó Tạm ngưng, bản ghi số giữ nguyên; mọi hồ sơ đều hết thì số mới hết. Không phân biệt được thì không ra Khớp.
- Mặt hàng vào Chờ tra (lưu mới, đổi số, sửa trường then chốt) thì tra ngay ở nền, mọi giờ. Lượt mỗi giờ, 08:00–17:30 ngày làm việc,
  chỉ tra bù số lỗi hoặc số chưa tới lượt. Hàng đợi `long` đang bận thì việc tra ngay phải chờ.
- **Tự quyết sau khi tra** (`duyet.quyet_tu_dong`, quyết định 28/12/2026, thay việc mọi kết luận đều phải có người duyệt):
  - Khớp, không trường nào lệch (ERP chưa ghi cơ sở sản xuất thì không tính là lệch), không cần đọc file gốc, có bằng chứng, đã điền nhóm thiết bị: Đủ điều kiện (T06), không ghi tên người duyệt.
    Quy định "người nhập số không tự duyệt" vì vậy không áp dụng cho đường này.
  - Không khớp, Không tìm thấy, Hết hiệu lực hoặc Đã thu hồi: Chờ NCC bổ sung (T07).
  - Còn lại giữ Chờ tra, vào Hàng chờ duyệt.
- **Nhập số thì tự điền** (`dien_so.py`, quyết định 28/12/2026): form bản ghi số tra danh sách, chi tiết, thu hồi (khoảng 8 giây, không tải tệp),
  điền và khoá loại, chủ sở hữu, đơn vị đứng tên, ngày cấp, trạng thái. Chủ sở hữu chưa có trên ERP thì tạo Manufacturer lúc lưu, tên lấy từ
  kết quả máy chủ đang nhớ. Công tắc tắt, cổng bận quá lâu hoặc lỗi thì nhập tay. Việc khoá ô chỉ ở trình duyệt.
- **Số gán nhầm mặt hàng**: chủ sở hữu trên bản ghi số nay lấy từ VIMDA nên luôn trùng, không còn là dấu hiệu. `so_khop` so thêm hãng khai trên
  mặt hàng (`default_item_manufacturer`): khác cả chủ sở hữu lẫn cơ sở sản xuất của hồ sơ thì tối đa Khớp một phần, người duyệt quyết, mặt hàng
  vẫn tắt. Không khai hãng thì không có gì để so. Form Item báo đỏ khi số không khớp, không có, hoặc hết hiệu lực, kèm trường lệch.
- **Không sót giấy tờ** (`tep_ho_so.py`, quyết định 28/12/2026): lần tra tải và đọc tệp của mọi bản cập nhật, không chỉ bản hiện hành,
  ghi mỗi tệp một dòng vào TBYT VIMDA File. Tệp đã đọc thì lần sau không tải, không đọc lại (riêng tệp của bản hiện hành vẫn tải như trước).
  - Nhóm trên cổng nói rõ loại: thành chứng từ. Bản hiện hành trước, thiếu loại nào thì lấy ở bản trước gần nhất; tệp cũ hơn là "Bản cũ".
  - Nhóm chung ("Giấy tờ chứng minh sự thay đổi…", "Tài liệu khác"): máy đoán loại, hạn theo nội dung rồi tên tệp (`vimda/nhan_dang.py`).
    Đó chỉ là gợi ý, nằm ở "Chờ xác nhận" trên form số lưu hành tới khi có người bấm Kiểm tra và ghi nhận.
  - Nội dung trái với nhóm trên cổng: chỉ cảnh báo. Người dùng xác nhận loại khác thì chứng từ ghi theo nhóm cũ ngừng hiệu lực.
  - Hạn của giấy kèm theo chỉ để tham khảo (QĐ-06): ghi hạn CFS đã qua không làm mặt hàng bị tắt.
- **Đọc theo tầng** (quyết định 29/12/2026): mọi tệp đều tải và xem qua, nhưng chỉ OCR tới khi đủ. Bốn tầng, rẻ trước:
  1. Trùng mã băm với tệp đã đọc (của số này hay số khác): dùng lại chữ. Cổng thay nội dung mà giữ địa chỉ thì đọc lại và hỏi lại người dùng.
  2. Chữ có sẵn trong PDF: đã nhận ra loại giấy thì không OCR. Phụ lục, văn bản của chính hồ sơ chỉ lấy chữ có sẵn.
  3. OCR từng trang, có cả loại và hạn thì dừng, tối đa trong 10 trang đầu.
  4. `doc_them`: chỉ khi mặt hàng không có trong phụ lục, OCR tiếp 10 trang một lượt để tìm mã, thấy thì dừng; thêm tối đa 4 phút.
  - Trang để lại nằm ở `trang_chua_doc`, form số ghi "Máy mới đọc x/y trang". Tệp scan gộp nhiều giấy: giấy nằm sau trang dừng chưa được
    nhận ra, người xem phải để ý ghi chú này. Còn trang chưa đọc thì `so_khop` không ra Không khớp.
  - Đo ở 210001706/PCBA-HN (34 tệp): OCR 65 trang còn 44, CPU 47 giây còn 35, loại và ngày của cả 34 tệp y như đọc hết. Phải tìm mã thì
    thêm 10 trang, 6,5 giây. Chờ cổng 73 giây không đổi: thời gian tra chủ yếu do số tệp, không do OCR.
- **Đọc tệp scan** (`vimda/doc_chu.py`): chạy trên máy chủ, không gửi tệp đi đâu, không tốn token. Mỗi tệp một tiến trình riêng, một nhân CPU,
  tối đa 40 trang scan và 150 giây; mỗi hồ sơ tối đa 8 phút, phần chưa kịp để lần tra sau. Chỉ có dữ liệu tiếng Anh và tiếng Việt: giấy chỉ có
  chữ Trung Quốc thì thành "Chưa rõ". Chữ đọc từ bản scan có thể sai, nhất là mã và bảng. Máy chủ thiếu thư viện thì mọi việc khác vẫn chạy,
  TBYT Settings báo thiếu gì; cài xong thì lần tra sau đọc lại.
- **Trước khi ra Không khớp**: mặt hàng chưa có cả mã lẫn model, mã có trong một tệp bất kỳ của hồ sơ, hoặc còn tệp chưa đọc được, thì ra
  Khớp một phần để người duyệt xem, ghi chú nêu tên tệp. Chủ sở hữu khác hẳn vẫn là Không khớp.
- Các lần đo bên dưới có trước phần này: lần tra đầu của số có nhiều bản cập nhật nay lâu hơn và tốn chỗ hơn.
- Sửa chủ sở hữu trên bản ghi số thì mặt hàng Chờ tra, Chờ NCC dùng số đó được tra lại.
- Tra lại số đã dùng và số CBMB của NCC: từ 22:00 tới 06:00, theo ô "Số ngày tra lại VIMDA" (`so_ngay_tra_lai`) trong TBYT Settings:
  mặc định 30, tối thiểu 7. Cảnh báo quá hạn trên đơn, bộ lọc báo cáo và thư gộp đọc cùng ô này (`cai_dat.so_ngay_tra_lai`). Giảm số ngày
  thì nhiều mặt hàng quá hạn cùng lúc: đơn có cảnh báo cho tới khi lượt đêm tra xong. Mã cảnh báo vẫn tên `qua_30_ngay` vì đã lưu trong nhật ký.
  Các giờ này nằm trong `hooks.py`, phải `bench migrate` mới có hiệu lực.
- Mỗi yêu cầu cách nhau ít nhất 2 giây, mỗi lúc chỉ một lượt. Lượt khác còn giữ cổng đúng 22:00 thì đêm đó không tra lại.
- 3 số liên tiếp lỗi thì dừng lượt. Số lỗi chờ ngày làm việc sau; muốn tra ngay thì chạy
  `frappe.cache.delete_keys("tbyt_vimda_loi")` rồi chờ lượt kế.
- Cổng đổi cách ghi trạng thái có thể làm nhiều số cùng thành mất hiệu lực trong một đêm. Hiện chưa có ngưỡng tự dừng: thấy
  hàng loạt mặt hàng bị tạm ngưng sau một đêm thì tắt công tắc và kiểm vài số trên cổng trước.
- Hồ sơ mẫu dùng cho test là bản lưu từ cổng thật. Cổng đổi giao diện thì lưu lại mẫu rồi mới sửa code đọc: tải lại trang chi tiết và
  các tệp của số đó vào `tbyt/tests/vimda_mau/<tên>/`, sửa `mong_doi.json` theo hồ sơ mới, chạy `test_vimda_tra_so`, `test_vimda_phu_luc`.
- Đo ngày 25/12/2026 trên cổng thật: 12 số hết 646 giây (221 yêu cầu), trung bình 54 giây một số; số nhiều tệp nhất (59 tệp) hết 152 giây.
  Cửa sổ đêm 8 giờ đủ cho khoảng 530 số. Quá thì lượt dừng lúc 06:00, phần còn lại tra đêm sau.
- **Dung lượng:** lần tra đầu lưu mọi tệp của hồ sơ, 12 số hết 245 MB (khoảng 20 MB một số). 150 số cần chừng 3 GB, 450 số chừng 9 GB, và
  bản sao lưu kèm tệp tăng theo. Kiểm chỗ trống trên máy chủ trước khi bật.
- Tệp PDF có nội dung chạy được (JavaScript) bị Frappe từ chối lưu. Kết quả tra vẫn ghi, tệp đó không có trên ERP (`da_luu` sai trong `du_lieu`)
  và có một Error Log "không lưu được tệp VIMDA". Lần đo trên có 2 tệp hướng dẫn sử dụng như vậy.
- File kết quả đóng dấu số bằng lớp chữ riêng có thể bị coi là ảnh scan dù thật ra có chữ (gặp ở 2602598ĐKLH/HTTB-ĐKKD: cách đọc giữ cột
  của pypdf chỉ thấy số và ngày). Khi đó kết luận tối đa là "Khớp một phần" và người duyệt phải mở file gốc. Giữ vậy vì lệch về phía an toàn
  và đúng TC-14. Mẫu `c_bom_tiem_dien/ket_qua.txt` lưu chữ của cách đọc thường, nên bài test không thấy điều này.

## Email cảnh báo

- Công tắc `bat_email` trong TBYT Settings, mặc định tắt. Bật rồi thì thư được gửi **cả trước Ngày chạy**; khi đó thư
  ghi rõ mặt hàng vẫn còn mua, bán được.
- **Trước khi bật `bat_email`**: điền người nhận mặc định (`nguoi_nhan_mac_dinh`) và người phụ trách nhóm hàng.
- Tạm ngưng (T09) và về chờ NCC do tra lại (T12): gửi ngay, mỗi mặt hàng một thư, không có ngưỡng dừng. Cổng đổi cách ghi
  trạng thái thì mỗi mặt hàng bị tạm ngưng là một thư, có thể rất nhiều trong một đêm. Lỗi thư, kể cả chờ khoá quá giờ, thì
  mất thư (có Error Log) mà mặt hàng vẫn chuyển trạng thái.
- Thư T09, T12 được soạn trong lúc đang giữ khoá bản ghi số và mặt hàng, khoảng 0,1 giây một thư. Số dùng chung cho vài
  trăm mặt hàng mà bị tạm ngưng thì người đang lưu đúng số hoặc mặt hàng đó có thể phải chờ hàng chục giây.
- **Số sắp hết hạn** (còn từ 1 tới 30 ngày): tác vụ hằng ngày `update_document_status` báo, mỗi nhóm hàng một thư, chỉ cần
  `bat_email`, không cần `bat_tra_vimda`. Mỗi (số, ngày hết hạn) báo một lần, dấu là trường ẩn `da_bao_het_han` trên bản ghi
  số; sửa ngày hết hạn thì báo lại. Hôm trước không chạy thì hôm sau báo bù. Lần đầu bật `bat_email` là báo mọi số đang còn
  dưới 30 ngày. Dấu theo số, không theo nhóm: số dùng ở nhiều nhóm mà chỉ một số nhóm xếp được thư thì các nhóm còn lại
  không được báo bù, và mặt hàng gắn vào số sau khi đã báo cũng không có thư riêng.
  Thư chỉ liệt kê 200 dòng; số chưa liệt kê đủ mặt hàng thì hôm sau báo tiếp.
- Thư gộp gửi cuối lượt tra đêm, mỗi nhóm hàng một thư; tắt `bat_tra_vimda` thì không có. Chạy lại trong đêm chỉ gửi dòng
  mới và bản thư chưa xếp được. Dấu của đêm quá dài (khoảng 4.000 dòng một nhóm) thì lần chạy lại không gửi thêm cho nhóm đó.
- Mặt hàng quá số ngày tra lại mà chưa tra được: báo đêm đầu tiên, rồi mỗi thứ Hai. NCC có số CBMB hết hiệu lực: báo đêm phát hiện, rồi
  mỗi thứ Hai mọi NCC đang dùng còn ở trạng thái đó, kể cả đêm không tra được.
- Người nhận không có quyền đọc NCC hoặc khách hàng thì nhận bản không có tên đối tác. Dòng CBMB khi đó dặn nhờ người có
  quyền xem báo cáo Hồ sơ NCC. Chỉ xét quyền đọc DocType, **không xét User Permission**: người bị giới hạn theo từng NCC,
  khách hàng vẫn thấy tên mọi đối tác trong thư.
- Lượt tra đêm bị cắt trước khi gửi thư gộp và không chạy lại trong đêm thì người phụ trách mất các dòng cần duyệt lại của
  đêm đó; người duyệt vẫn thấy ở thư 08:00 và trang Hàng chờ duyệt.

## Chờ quyết định

- **Đơn bán hàng có Product Bundle** hiện chỉ xét mã của bộ, không xét từng thành phần. Thành phần chưa
  đủ điều kiện vẫn đi theo bộ được.

## Chưa làm

- **Tra số tồn (`chay_tra_so_ton`, Task 36b) chưa có trong code**, chờ người dùng đồng ý. Bản ghi số "Đang đăng ký" mà không còn mặt hàng nào chờ
  tra thì không tác vụ nào tra: trạng thái, loại, ngày cấp khai sai vẫn nằm đó, phải sửa tay. Số có mặt hàng chờ tra thì đi đường duyệt bình thường.
- Chưa có ngưỡng tự dừng khi cổng VIMDA đổi cách ghi trạng thái (xem mục Tra VIMDA và Email cảnh báo).
- Chưa thử trên trình duyệt và trên v15; chưa chạy lượt tra lại ban đêm trên cổng thật; chưa đo thời gian hiện chỉ báo trên đơn 50 dòng.
  Danh sách ở [bảng nghiệm thu](nghiem-thu-kiem-soat-so-luu-hanh.md).
