# Kiểm soát số lưu hành TBYT: báo cáo phương án triển khai

|                 |                                                                                                                                  |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Ngày           | 23/12/2026                                                                                                                       |
| Trạng thái | **Đã duyệt ngày 23/12/2026** (duyệt trong phiên làm việc). Các điểm đã đưa vào SRS. Chưa viết dòng code nào |
| Tài liệu gốc | `FEAT-KiemSoatLuuHanh-TBYT-BRD_20261218_V0.1.md` (nội dung là SRS V0.1, gọi tắt là "SRS"). Báo cáo này không thay SRS |
| Nhánh code     | `feat/tbyt-circulation-number-control`                                                                                         |

Mã FR, T, TC, QĐ trong báo cáo là mã của SRS. Chỗ nào không có trong SRS thì ghi rõ **[đề xuất]**.

**Bạn chốt ngày 23/12/2026, SRS đã sửa theo:**

- Người tạo mặt hàng bắt buộc chọn "Là thiết bị y tế?": Có, Không hoặc Chưa rõ. Chọn "Không" thì chờ người duyệt xác nhận mới mua bán được; "Chưa rõ" thì người duyệt phân loại.
- Claude không tham gia phân loại. Bỏ FR-02, TC-03, TC-04, TC-06, TC-60. Tính năng không còn phần nào gọi Claude API.
- Không tạo vai trò mới. Người duyệt là Item Manager có tên trong ô "Người duyệt TBYT" ở cài đặt.

## 1. Tóm tắt

**Mục tiêu.** Miyano chỉ mua, bán một mặt hàng thiết bị y tế khi số lưu hành của nó đã được tra trên VIMDA, còn hiệu lực, khớp với mặt hàng và có người duyệt. Sau đó hệ thống tra lại 30 ngày một lần và tự tắt mua bán khi số bị thu hồi hoặc hết hiệu lực.

**Cách làm.** Phát triển tiếp module TBYT đang có, chia 4 đợt. Mọi kiểm soát chỉ có hiệu lực từ **Ngày chạy** ghi trong cài đặt. Khi ô này còn trống, việc mua bán vẫn như hiện nay.

**Cần bạn duyệt:**

1. Ba câu nghiệp vụ ở mục 5.
2. Cách xử lý các chỗ SRS mâu thuẫn hoặc thiếu ở mục 6.
3. Thứ tự 4 đợt ở mục 7.

## 2. Hiện có gì, còn thiếu gì

| Phần                                                             | Module TBYT hiện nay                                      | Theo SRS                                                                             |
| ----------------------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Biết mặt hàng là TBYT                                         | Ô tích, gợi ý theo nhóm hàng, người dùng tự sửa | Ô bắt buộc Có / Không / Chưa rõ khi tạo; chỉ đọc sau khi đã phân loại |
| Số lưu hành                                                    | Có bản ghi riêng, nhập tay                             | Thêm kiểm tra định dạng, kết quả tra VIMDA, lịch sử                         |
| Hàng TBYT chưa có số                                          | Không lưu được                                        | Lưu được, ở trạng thái "TBYT, chờ NCC bổ sung"                              |
| Bộ chứng từ                                                    | 23 loại, tính đủ/thiếu theo loại A, B, C, D          | Giữ lại, chỉnh mức CO, CQ và điều kiện GPNK, UQNK, IVD                       |
| Tình trạng trên mặt hàng                                     | 6 tình trạng về giấy tờ                               | 6 trạng thái kiểm soát mua bán; đủ/thiếu giấy tờ thành chỉ báo riêng   |
| Cảnh báo giấy tờ sắp hết hạn                               | Có, trước 90 ngày                                      | Bỏ với ISO, CE, FDA, CFS, giấy ủy quyền                                         |
| Duyệt, tắt mua bán, tra VIMDA, email, yêu cầu NCC, nhật ký | Chưa có                                                  | Làm mới                                                                            |

## 3. Tính năng sẽ chạy như thế nào

### 3.1. Đường đi của một mặt hàng

```mermaid
flowchart TD
  A{Tạo mặt hàng<br/>Là thiết bị y tế?} -- Không, Chưa rõ --> B[Chưa phân loại<br/>TẮT mua bán]
  A -- Có, chưa có số --> F
  A -- Có, đã có số --> G
  B --> D{Người duyệt xác nhận<br/>hoặc phân loại}
  D -- Không phải TBYT --> E[Không phải TBYT<br/>BẬT]
  D -- Cần thêm thông tin --> B
  D -- TBYT, chưa có số --> F[Chờ NCC bổ sung<br/>TẮT]
  D -- TBYT, đã có số --> G[Chờ tra VIMDA<br/>TẮT]
  F -- NCC gửi số mới --> G
  G --> H[Hệ thống tra VIMDA, đối chiếu]
  H --> I{Kết quả và người duyệt}
  I -- Không đạt --> F
  I -- Đạt, đồng ý --> K[Đủ điều kiện<br/>BẬT]
  K --> L{Tra lại sau 30 ngày}
  L -- Không đổi --> K
  L -- Thông tin đổi, mã vẫn còn --> M[Đủ điều kiện + cờ cần duyệt lại<br/>vẫn BẬT]
  L -- Mã không còn trong phụ lục --> F
  L -- Thu hồi, hết hiệu lực --> N[Tạm ngưng<br/>TẮT]
  N -- NCC gửi số mới --> G
```

Hai nguyên tắc xuyên suốt:

- **Chỉ người duyệt mới bật được mua bán.** Tác vụ tự động chỉ tra cứu, đối chiếu hoặc tắt.
- **VIMDA lỗi thì không đổi trạng thái.** Hệ thống giữ kết quả cũ và thử lại. Quá 30 ngày chưa tra được thì hiện cảnh báo vàng trên đơn.

### 3.2. Ví dụ từ đầu đến cuối

Mặt hàng "Bơm tiêm điện SP-8800", hãng AMPALL, số 2602598ĐKLH/HTTB-ĐKKD.

1. Người quản lý sản phẩm tạo mặt hàng, chọn "Là thiết bị y tế?" là **Có**, nhập số rồi lưu. Mặt hàng vào thẳng **Chờ tra VIMDA**, chưa chọn được vào PO, SO.
2. Hệ thống tra số trên VIMDA, kiểm tra danh sách thu hồi, tải hồ sơ và so model. Kết luận: **Khớp**. File kết quả của số này là ảnh scan, nên có thêm cờ "Cần đọc file gốc".
3. Người duyệt xem hai cột ERP và VIMDA đặt cạnh nhau, bấm Đồng ý. Mặt hàng thành **Đủ điều kiện**, mua bán được.
4. Sau 30 ngày, hệ thống tra lại vào ban đêm. Không có gì đổi thì chỉ cập nhật ngày tra.
5. Nếu một lần tra thấy số bị thu hồi, mặt hàng sang **Tạm ngưng** và tắt mua bán. Email gửi ngay cho người phụ trách, kèm danh sách PO, SO còn dở. Hệ thống không tự hủy đơn nào.

Nếu người tạo chọn **Không** (ví dụ giấy in A4), mặt hàng vào Hàng chờ duyệt; người duyệt xác nhận một lần là mua bán được. Chọn **Chưa rõ** thì người duyệt phân loại.

### 3.3. Mỗi người sẽ thấy gì

| Người dùng                | Việc trên hệ thống                                                                                                                                                                    |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Người quản lý sản phẩm | Tạo mặt hàng, chọn Có / Không / Chưa rõ, nhập số lưu hành, gửi Yêu cầu NCC bổ sung (hệ thống soạn nháp, không tự gửi)                                              |
| Người duyệt               | Xác nhận "Không", phân loại "Chưa rõ", duyệt kết quả đối chiếu, gỡ cờ cần duyệt lại, bật/tắt cờ tay. Không duyệt được kết luận của số do chính mình nhập |
| Mua hàng, bán hàng        | Chỉ chọn được mặt hàng đang bật. Dòng đơn có chấm xanh hoặc vàng; cảnh báo vàng không chặn đơn                                                                     |
| Giao nhận                   | Kiểm tra serial, lô, hạn dùng, chứng từ trên Phiếu nhập; thiếu hoặc lệch thì ghi lý do rồi vẫn duyệt được phiếu                                                      |

Khi gõ một mặt hàng đang tắt vào PO, SO, người dùng thấy lý do cụ thể:

> Mặt hàng VT-00123 đang ở trạng thái TBYT, chờ NCC bổ sung; đang chờ NCC Vietmed cung cấp số lưu hành có phụ lục chứa mã sản phẩm (Yêu cầu YC-NCC-0045, hạn 28/12/2026).

### 3.4. Phác thảo màn hình duyệt

```text
HÀNG CHỜ DUYỆT TBYT        Lọc: Nhóm hàng | NCC | Loại việc | Quá hạn
------------------------------------------------------------------------------------
[ ] ITV05F180   Đối chiếu    Khớp một phần    chờ 1 ngày
[ ] Giấy in A4  Xác nhận     Người tạo chọn: Không   chờ 0 ngày
[ ] Đầu côn pipet 200µl   Phân loại   Người tạo chọn: Chưa rõ   chờ 0 ngày
------------------------------------------------------------------------------------
ITV05F180                ERP                    VIMDA
  Mã sản phẩm            ITV05F180              9-ITV05F180/60       << LỆCH
  Chủ sở hữu             Abbott Medical         Abbott Medical
  Loại                   D                      D
  Số lưu hành            2402699ĐKLH/BYT-HTTB   Còn hiệu lực, không bị thu hồi
  Bằng chứng: [Mở VIMDA] [Tệp phụ lục]

                                        [ Đồng ý ]  [ Không đồng ý ]
```

### 3.5. Từ Ngày chạy, đơn và phiếu bị ảnh hưởng ra sao

| Chứng từ                                        | Mặt hàng đang tắt                                                                                      |
| ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| PO, SO tạo **trước** Ngày chạy         | Dòng cũ vẫn duyệt được, trừ số bị thu hồi. Không thêm được dòng mới                      |
| PO, SO tạo **từ** Ngày chạy             | Không chọn được. Đơn nháp có hàng vừa bị tắt thì phải bỏ dòng đó hoặc chờ duyệt lại |
| Phiếu giao, phiếu nhập, hóa đơn, trả hàng | Vẫn làm được (xem mục 6, dòng 1)                                                                    |
| Báo giá                                         | Theo câu 3 ở mục 5                                                                                      |

**Cờ tay** dành cho trường hợp đặc biệt như hàng tồn nhập trước 01/01/2022, viện trợ, nghiên cứu. Người duyệt bật riêng cờ mua hoặc bán, bắt buộc có lý do, chứng từ và ngày hết hạn. Số bị thu hồi thì cờ tay cũng tắt theo.

## 4. Cách xây dựng

Đã xem xét ba cách tắt mua bán:

| Cách                                                                                             | Được                                                  | Mất                                                                                      |
| ------------------------------------------------------------------------------------------------- | -------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| **A. Tắt cờ mua/bán của ERPNext, app nới kiểm tra ở phiếu ngoài phạm vi (chọn)** | Đúng SRS; ô chọn hàng tự ẩn mặt hàng đang tắt | Phải can thiệp vào chỗ ERPNext kiểm cờ                                              |
| B. Tắt cờ, không nới gì                                                                      | Ít việc nhất                                          | Hàng đang về không nhập kho được, hàng đã giao không xuất hóa đơn được |
| C. Không dùng cờ, app tự kiểm trên PO, SO                                                   | Không đụng ERPNext                                    | Khác SRS                                                                                 |

Các nguyên tắc kỹ thuật:

- Mọi thứ nằm trong module TBYT của `miyano_erp`. Không sửa `erpnext`, `frappe`, `hrms`.
- Bản ghi mới cho: kết quả phân loại, kết quả tra VIMDA, cờ tay, lịch sử trạng thái, yêu cầu NCC, người phụ trách theo nhóm hàng, nhật ký cảnh báo, cài đặt.
- DocType mới được khai trong ma trận phân quyền của app. Không tạo vai trò mới, chỉ thêm quyền còn thiếu cho vai trò có sẵn. Quyền duyệt kiểm ở máy chủ, không chỉ ẩn nút.
- Giới hạn của "không ai sửa được": áp dụng qua giao diện và API, đúng như FR-23. Người có quyền vào thẳng cơ sở dữ liệu trên máy chủ vẫn sửa được.

## 5. Ba câu nghiệp vụ cần bạn chốt

| # | Câu hỏi                                                                                                                    | Đề xuất                                                    | Nếu không theo đề xuất                                                           |
| - | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| 1 | Phụ kiện dùng số của máy chủ (FR-04), nhưng mã phụ kiện không có trong phụ lục của máy thì kết luận gì? | "Khớp một phần", người duyệt quyết từng trường hợp | Theo đúng chữ FR-06 là "Không khớp", phụ kiện đó không kích hoạt được |
| 2 | "Sửa NCC" ở FR-10 là sửa NCC nào? Một mặt hàng có thể có nhiều NCC                                               | Chỉ khi đổi NCC mặc định                                | Thêm một NCC phụ cũng làm mặt hàng ngừng bán đến khi duyệt lại           |
| 3 | Mặt hàng chưa duyệt có đưa vào báo giá được không?                                                             | Được, kèm nhãn trạng thái                              | Phải duyệt xong mới báo giá được, chậm chào hàng mới                      |

## 6. Chỗ SRS mâu thuẫn hoặc thiếu và cách xử lý

| #  | Chỗ trong SRS   | Vấn đề                                                                                                                                      | Cách xử lý [đề xuất]                                                                              |
| -- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 1  | Mục 1.2, FR-15  | SRS không kiểm tra phiếu giao, nhưng khi cờ tắt ERPNext chặn cả báo giá, phiếu giao, phiếu nhập, hóa đơn và phiếu trả hàng | Bỏ kiểm cờ ở các phiếu này khi cờ tắt do kiểm soát TBYT. Riêng báo giá theo câu 3 mục 5 |
| 2  | T02, T06         | "Bật cờ mua, bán" làm văn phòng phẩm mua dùng nội bộ thành hàng bán được                                                       | Trả cờ về giá trị đã khai cho mặt hàng, không bật cả hai                                    |
| 3  | FR-06 và TC-19  | Đúng mã, đúng chủ sở hữu nhưng sai cơ sở sản xuất: FR-06 ra "Khớp", TC-19 nói không phải "Khớp"                              | Theo TC-19: "Khớp một phần"                                                                          |
| 4  | T12              | Mặt hàng được duyệt ở mức "Khớp một phần" có thể bị tắt lại ở mỗi lần tra vì mã không trùng hẳn                        | So với dòng phụ lục đã được duyệt                                                             |
| 5  | FR-10            | Sửa mặt hàng khi đang chờ duyệt thì kết luận cũ vẫn duyệt được                                                                  | Hủy kết luận cũ, tra và đối chiếu lại                                                          |
| 6  | FR-10            | Mặt hàng chưa có số mà sửa tên thì sang "chờ tra VIMDA", trong khi không có số để tra                                           | Giữ "chờ NCC bổ sung"                                                                                |
| 7  | Mục 3.3         | Không có đường sửa một phân loại đã duyệt nhầm (cả TBYT lẫn Không phải TBYT)                                                  | Người duyệt được mở lại phân loại, có lý do                                                 |
| 8  | Mục 3.3         | Mặt hàng Tạm ngưng chỉ ra được khi có số mới, kể cả khi VIMDA đã khôi phục số cũ                                            | Người duyệt được yêu cầu tra lại số cũ; đạt thì vẫn phải duyệt                         |
| 9  | FR-11 điểm 4   | "Không đạt" khi xem cờ cần duyệt lại chưa có mã chuyển                                                                              | Thêm mã T15; dòng 7 là T16, dòng 8 là T17                                                         |
| 10 | FR-03, FR-23     | Bản ghi "chỉ thêm" nhưng phải ghi kết quả duyệt vào                                                                                   | Phần duyệt ghi được đúng một lần rồi khóa                                                    |
| 11 | Mục 5.2         | Mặt hàng chưa có ô model và cơ sở sản xuất để đối chiếu; dòng phiếu nhập chưa có ô model                                  | Thêm các ô này                                                                                      |
| 12 | Mục 5.1         | Số lưu hành chỉ có một ô chủ sở hữu, SRS theo dõi hai                                                                               | Ô hiện có là chủ sở hữu thiết bị; thêm ô chủ sở hữu số                                   |
| 13 | FR-16            | Mặt hàng đã có giao dịch thì ERPNext không cho bật thêm quản lý lô hoặc serial                                                   | Lập danh sách các mã này trước Ngày chạy để bạn quyết cách xử lý                        |
| 14 | Mục 2.3, NFR-11 | Ghi v15 và site `miyano2`; `miyano2` đã xóa                                                                                            | Thử trên site `miyano` của máy dev. Code chạy được cả v15 và v16                            |

## 7. Bốn đợt triển khai

| Đợt                      | Nội dung                                                                                                               | Yêu cầu                             | Xong đợt này thì có                                                |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | ----------------------------------------------------------------------- |
| 1. Nền kiểm soát        | Trạng thái, lịch sử, ô phân loại bắt buộc khi tạo, duyệt, cờ tay, kiểm soát PO/SO, cài đặt Ngày chạy | FR-01, 03, 04, 08, 10, 13, 14, 15, 23 | Luồng phân loại, duyệt và tắt/bật chạy đủ với dữ liệu mẫu |
| 2. VIMDA                   | Tra số, đối chiếu, tải hồ sơ, tra lại 30 ngày, số có thời hạn                                              | FR-05, 06, 07, 11, 12                 | Kết quả tra thật; chạy lại 12 hồ sơ mẫu                         |
| 3. NCC và email           | Yêu cầu NCC, bản cam kết, số CBMB, người phụ trách, email                                                      | FR-09, 17, 18, 19                     | Cảnh báo NCC trên PO và email hoạt động                          |
| 4. Nhập hàng và hồ sơ | Kiểm tra Phiếu nhập, xuất hồ sơ, RUO, báo cáo, công cụ chuyển dữ liệu                                      | FR-16, 20, 21, 22; mục 10            | Đủ điều kiện chuẩn bị Ngày chạy                                |

- Cảnh báo và nháp cần dữ liệu NCC (một phần FR-08, FR-14) hoàn tất ở đợt 3.
- Mỗi đợt có thiết kế riêng để bạn duyệt trước khi code, có test tự động và một PR vào `develop`.
- Đợt 2 bắt đầu bằng một bản thử nhỏ với VIMDA. Đây là phần khó chắc chắn nhất vì cổng không có API.

**Ngày chạy** chỉ đặt sau cả 4 đợt, khi 100% mặt hàng thuộc nhóm (a) có đơn đang mở và nhóm (b) phát sinh trong 6 tháng đã được duyệt (SRS mục 10). FR-20 và FR-22 là mức "Should", chậm được một đợt.

**Phân loại hàng đang có.** Người duyệt phân loại toàn bộ mặt hàng đang hoạt động (SRS mục 10). Để đỡ công: nhập các quyết định đã điền trong Master list, và cho phân loại nhiều mặt hàng cùng lúc trên hàng chờ duyệt (FR-03 điểm 7, đang ghi là giả định). Mức 50 mặt hàng mỗi ngày trong SRS ước khi còn có đề xuất sẵn, cần Xuân xác nhận lại.

## 8. Rủi ro

| Rủi ro                                                                                                            | Cách giảm                                                                                                                           |
| ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Đặt Ngày chạy khi chưa duyệt đủ mặt hàng, việc mua bán bị dừng                                       | Báo số mặt hàng và đơn đang mở bị ảnh hưởng trước khi cho lưu Ngày chạy [đề xuất]                                |
| VIMDA đổi giao diện, tra không được                                                                         | Giữ trạng thái cũ, cảnh báo vàng sau 30 ngày; có bộ hồ sơ mẫu để phát hiện sớm                                      |
| VIMDA lỗi chứng chỉ bảo mật (đã gặp khi thử từ máy dev hôm nay)                                        | Bổ sung chứng chỉ trung gian như tài liệu 04; không tắt kiểm tra chứng chỉ                                                 |
| Người phân loại chọn nhầm hàng TBYT thành "Không phải TBYT", hàng được mua bán mà không tra VIMDA | Chọn "Không" phải có người duyệt xác nhận, bắt buộc ghi lý do, có lịch sử; người duyệt mở lại phân loại được |
| Người duyệt phải phân loại tay toàn bộ hàng đang có trước Ngày chạy, có thể chậm                 | Làm theo thứ tự ưu tiên (a), (b), (c) của SRS; dùng lại Master list; phân loại nhiều dòng cùng lúc                      |
| Đọc sai phụ lục là ảnh scan                                                                                  | Gắn cờ "Cần đọc file gốc", người duyệt xem tệp                                                                              |

## 9. Cần chuẩn bị từ phía Miyano

| Việc                                                                                                                                                | Người    | Cần trước               |
| ---------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | -------------------------- |
| Danh sách tài khoản của người duyệt (kiểm tra đã có vai trò Item Manager trên production) và người quản lý sản phẩm              | Bạn       | Đợt 1                    |
| Tài liệu "Tổng hợp điểm thiếu và cần quyết định" và BRD V0.1 gốc (chưa có trong thư mục; file mang tên BRD có nội dung là SRS) | Bạn       | Đợt 1, để đối chiếu |
| Công cụ tra VIMDA của phiên trước, nếu còn                                                                                                   | Hiếu      | Đợt 2                    |
| Bảng người phụ trách theo nhóm hàng                                                                                                           | Xuân      | Đợt 3                    |
| Master list có quyết định của người duyệt                                                                                                    | Xuân      | Chuyển dữ liệu          |
| Pháp chế xác nhận các điều luật, bảng cờ tay, mẫu bản cam kết                                                                           | Pháp chế | Ngày chạy                |

## 10. Không làm

Theo mục 1.2 của SRS: không chặn PO, SO ngoài trường hợp ở FR-15; không làm phiếu ngoại lệ hai cấp; không theo dõi hạn ISO, CE, FDA, CFS, giấy ủy quyền; không tự gửi thư cho NCC; không dùng Claude để phân loại; hệ thống không tự kích hoạt mặt hàng.

## 11. Phần duyệt

| Nội dung                                                          | Đồng ý / Sửa thành |
| ------------------------------------------------------------------ | ----------------------- |
| Mục 5, câu 1: phụ kiện ngoài phụ lục là "Khớp một phần" | Đồng ý |
| Mục 5, câu 2: chỉ tính khi đổi NCC mặc định               | Đồng ý |
| Mục 5, câu 3: hàng chưa duyệt vẫn báo giá được          | Đồng ý |
| Mục 6: cách xử lý 14 điểm                                    | Đồng ý |
| Mục 7: thứ tự 4 đợt                                           | Đồng ý |
| Người duyệt, ngày                                              |                         |

Bước tiếp theo: `KE_HOACH_THUC_HIEN_4_DOT_2026-12-24.md`.
