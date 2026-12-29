# Kiểm soát số lưu hành thiết bị y tế – Đặc tả yêu cầu phần mềm (SRS)

| | |
|---|---|
| Mã tài liệu | `FEAT-KiemSoatLuuHanh-TBYT-SRS` [GIẢ ĐỊNH: theo tên thư mục tính năng, như BRD; mã chính thức dạng `ERP-<MOD>-<NNN>-SRS` chưa được cấp] |
| Phiên bản, ngày | V0.1, 21/12/2026; khớp với tên file |
| Ứng dụng / Module | SupplyCore (ERP-MVL, Frappe/ERPNext, erp.miyano.com.vn): Mặt hàng, Nhà cung cấp, Đơn mua hàng, Đơn bán hàng, Phiếu nhập hàng, Phiếu giao hàng, Hóa đơn bán hàng |
| Người soạn | Claude, dựng từ BRD V0.1 và tài liệu "Tổng hợp điểm thiếu và cần quyết định" (QĐ-01 đến QĐ-12 do chị Anh chốt; C-01 đến C-12 do BA chốt), ngày 21/12/2026. Chưa qua người nghiệp vụ soát |
| Người yêu cầu nghiệp vụ | Chị Anh, COO, Ban điều hành Miyano |
| Trạng thái | Nháp |
| Xác nhận | Chưa có |
| Tài liệu liên quan | `FEAT-KiemSoatLuuHanh-TBYT-BRD_20261218_V0.1` (31 quy tắc BR); tài liệu "Kiểm soát số lưu hành TBYT – Tổng hợp điểm thiếu và cần quyết định" (21/12/2026); `00` đến `04` của bộ tài liệu ngày 17/12/2026; `Hồ sơ TBYT theo phân loại A, B, C, D.xlsx`. Chưa có `…-UAT`, `…-MAN` |

## 1. Giới thiệu

### 1.1. Mục đích

Tài liệu đặc tả những gì SupplyCore phải làm để kiểm soát số lưu hành TBYT, đủ chi tiết để dev xây và QA nghiệm thu. Quy tắc nghiệp vụ lấy từ BRD V0.1 (mã BR-xx) và các quyết định QĐ-01 đến QĐ-12, C-01 đến C-12; mỗi yêu cầu ghi nguồn. Khi SRS và BRD khác nhau, SRS theo quyết định mới hơn và ghi rõ ở mục 13.

### 1.2. Phạm vi

**Trong phạm vi:**

- Phân loại mặt hàng (TBYT hay không): người tạo chọn khi tạo mặt hàng; người duyệt xác nhận khi chọn "Không" và quyết định khi chọn "Chưa rõ".
- Ghi nhận số lưu hành, tra VIMDA, đối chiếu, lưu bằng chứng và bộ hồ sơ.
- 6 trạng thái kiểm soát và cờ mua, bán ở cấp mặt hàng (Is Purchase Item, Is Sales Item).
- Tra lại VIMDA 30 ngày một lần; Tạm ngưng khi số bị thu hồi hoặc hết hiệu lực.
- Hiển thị trạng thái và cảnh báo trên Đơn mua hàng (PO), Đơn bán hàng (SO); nhật ký cảnh báo.
- Kiểm tra chứng từ trên Phiếu nhập hàng (Purchase Receipt) theo hai nhóm.
- Hồ sơ NCC (bản cam kết, số công bố đủ điều kiện mua bán) và hồ sơ của Miyano.
- Yêu cầu NCC bổ sung, email cảnh báo, xuất hồ sơ truy vết, cờ RUO.
- Chuyển đổi dữ liệu hiện có trước ngày chạy.

**Ngoài phạm vi:**

- Chặn lưu hoặc submit PO, SO (trừ trường hợp ở FR-15); phiếu ngoại lệ 2 cấp.
- Kiểm tra ở Yêu cầu vật tư (MR), Báo giá (Quotation), Phiếu giao hàng (Delivery Note), trừ dòng in RUO (FR-20) và nhãn trạng thái trên Báo giá (FR-15).
- Tính trạng thái hay cảnh báo theo hạn của ISO 13485, CE, FDA, CFS, giấy ủy quyền.
- Dùng Claude để phân loại mặt hàng; script tự kích hoạt mặt hàng; hệ thống tự gửi thư cho NCC.
- Thay ý kiến pháp chế.
- Thiết kế vật lý (tên DocType, tên trường kỹ thuật): thuộc Việc 1 của tài liệu 04. Mục 5 chỉ đặc tả dữ liệu ở mức nghiệp vụ.

### 1.3. Thuật ngữ

| Thuật ngữ | Nghĩa trong tài liệu này |
|---|---|
| TBYT | Thiết bị y tế theo Điều 2 Nghị định 98/2021/NĐ-CP |
| Số lưu hành | Gọi chung số công bố tiêu chuẩn áp dụng (loại A, B) và số đăng ký lưu hành (loại C, D) |
| VIMDA | Cổng thông tin điện tử về quản lý TBYT của Bộ Y tế (vimda.moh.gov.vn): trang Kết quả dịch vụ công và trang Văn bản thu hồi |
| Mặt hàng | Item trên SupplyCore |
| Cờ mua, cờ bán | Trường Is Purchase Item, Is Sales Item của mặt hàng. Cờ tắt thì mặt hàng không chọn được vào PO, SO |
| Cờ tay | Cờ mua hoặc cờ bán do người duyệt bật riêng cho trường hợp đặc biệt, có ngày hết hạn (FR-13) |
| Cờ cần duyệt lại | Đánh dấu trên mặt hàng Đủ điều kiện khi thông tin trên VIMDA thay đổi nhưng chưa phải tắt mua bán (FR-11, QĐ-08) |
| Ngày tra gần nhất | Ngày lần tra VIMDA thành công gần nhất của số lưu hành gắn với mặt hàng |
| Cảnh báo vàng | Cảnh báo không chặn, hiển thị khi ngày tra gần nhất cách hôm nay hơn 30 ngày lịch, hoặc mặt hàng có cờ cần duyệt lại |
| CBMB | Số công bố đủ điều kiện mua bán TBYT (Điều 40, 41 Nghị định 98) |
| Ngày chạy | Ngày bật kiểm soát trên production (C-12) |
| Mã chứng từ | PL, CBTC, SLH, GPNK, NHAN, HDSD, KTBD, UQCSH, XNBH, CFS, CSDT, HCHQ, IVD, UQNK, BH, ISO13485, CBMB, NYG, KKG, CO, CQ, KD, HSPP (sheet "Ma trận chứng từ") |

### 1.4. Tài liệu tham chiếu

- Nghị định 98/2021/NĐ-CP và các văn bản sửa đổi (07/2023, 96/2023, 85/2024, 04/2025, 342/2025); tra theo Văn bản hợp nhất 08/VBHN-BYT; Thông tư 44/2025/TT-BYT. Điều 38, 40 đến 42, 48, 76 chờ pháp chế đối chiếu nguyên văn.
- Tài liệu 04, mục "Quy trình kiểm tra chi tiết số lưu hành" và Phụ lục 12 hồ sơ VIMDA.
- Tài liệu 02, cây quyết định 6 câu và bảng 20 mặt hàng mẫu.
- Tài liệu 03, mẫu bản cam kết và Phụ lục danh mục TBYT.

## 2. Tổng quan hệ thống

### 2.1. Thành phần

```mermaid
flowchart LR
  subgraph NGOAI[Bên ngoài]
    V[(VIMDA: Kết quả dịch vụ công, Văn bản thu hồi)]
    NCC[NCC: bản cam kết, Phụ lục danh mục TBYT]
  end
  subgraph SC[SupplyCore]
    IT[Mặt hàng: trạng thái kiểm soát, cờ mua bán, hồ sơ TBYT]
    SLH[Số lưu hành và chứng từ]
    PL[Kết quả phân loại]
    KQ[Kết quả tra VIMDA]
    YC[Yêu cầu NCC bổ sung]
    HD[Hàng chờ duyệt]
    TD[Tác vụ định kỳ]
    GD[PO, SO, Phiếu nhập, Phiếu giao, Hóa đơn]
    NK[Nhật ký cảnh báo]
    EM[Email]
  end
  NCC --> SLH
  TD -- "tra số, tải hồ sơ" --> V
  IT -- "người tạo chọn Có / Không / Chưa rõ" --> PL
  PL -- "Không, Chưa rõ" --> HD
  TD --> KQ --> HD
  HD -- "người duyệt" --> IT
  IT --> GD --> NK
  TD --> EM
  HD --> YC
```

Mọi trạng thái nằm trên SupplyCore. Script chỉ ghi kết quả tra và kết luận đối chiếu; chỉ người duyệt đổi trạng thái sang Đủ điều kiện hoặc Không phải TBYT (BR-03, BR-19).

### 2.2. Vai trò và phân quyền

Nguồn: C-01; BR-03, BR-31; tài liệu 01 (bảng Vai trò).

| Thao tác | Người quản lý sản phẩm | Người duyệt | Mua hàng, Bán hàng | Người phụ trách giao nhận | Tài khoản hệ thống |
|---|---|---|---|---|---|
| Tạo, sửa mặt hàng | Có | Có | Không | Không | Không |
| Nhập, sửa số lưu hành, đính hồ sơ | Có | Có | Không | Không | Ghi kết quả tra, tệp tải về |
| Ghi kết luận đối chiếu | Không | Không | Không | Không | Có |
| Chọn "Là thiết bị y tế?" (Có / Không / Chưa rõ) khi tạo mặt hàng | Có | Có | Không | Không | Không |
| Xác nhận Không phải TBYT, phân loại mặt hàng Chưa phân loại, duyệt kết luận đối chiếu | Không | Có | Không | Không | Không |
| Bật, tắt cờ tay; gỡ cờ cần duyệt lại | Không | Có | Không | Không | Không |
| Tạo, gửi Yêu cầu NCC bổ sung | Có | Có | Không | Không | Tạo nháp |
| Xem trạng thái, ngày tra, bằng chứng | Có | Có | Có | Có | – |
| Ghi kết quả kiểm tra chứng từ trên Phiếu nhập | Không | Không | Không | Có | Không |
| Xuất hồ sơ truy vết | Không | Có | Có (Bán hàng) | Không | Không |
| Sửa bảng Người phụ trách theo nhóm hàng | Không | Có (Xuân) | Không | Không | Không |
| Sửa hoặc xóa kết luận, bằng chứng, nhật ký | Không ai, kể cả quản trị hệ thống | | | | |

Quy tắc bổ sung:

- Không tạo vai trò (role) mới; dùng vai trò có sẵn trên ERP (quyết định ngày 23/12/2026):

| Vai trò trong SRS | Vai trò có sẵn trên ERP |
|---|---|
| Người quản lý sản phẩm | MVL Item Creator, Item Manager |
| Người duyệt | Item Manager **và** có tên trong ô "Người duyệt TBYT" ở cài đặt TBYT |
| Mua hàng, Bán hàng | Purchase User, Purchase Manager; Sales User, Sales Manager |
| Người phụ trách giao nhận | Stock User, Stock Manager |

- Item Manager không có tên trong ô "Người duyệt TBYT" thì không duyệt được. Vai trò thiếu quyền nào (ví dụ Stock User xem số lưu hành) thì thêm quyền đó cho vai trò có sẵn.
- Một người giữ nhiều vai trò thì có quyền của tất cả vai trò đó.
- Ô "Người duyệt TBYT" do quản trị hệ thống (System Manager) sửa, có lưu lịch sử thay đổi [GIẢ ĐỊNH].
- Người duyệt là Xuân, chị Thư, chị Anh. Một người duyệt là đủ cho mỗi lần duyệt.
- Người duyệt không được duyệt kết luận đối chiếu của bản ghi số lưu hành do chính mình nhập.
- Hai người cùng duyệt một mặt hàng: lần ghi đến trước có hiệu lực; người sau nhận thông báo trạng thái đã đổi và phải mở lại.

### 2.3. Giả định và ràng buộc

- SupplyCore chạy Frappe/ERPNext; code phải chạy được cả v15 và v16; tác vụ định kỳ dùng scheduler của Frappe, chạy trên máy chủ SupplyCore [GIẢ ĐỊNH, C-08; Hiếu xác nhận].
- VIMDA không có API. Tra bằng trang web: GET với tham số portlet (tthcId, keyword, tenTTBYT, delta, cur) kèm session cookie; cần nối chứng chỉ trung gian GlobalSign GCC R46 OV TLS CA 2025 vào CA bundle (tài liệu 04, mục Rủi ro).
- Số lưu hành không có thời hạn (Điều 21 khoản 3 Nghị định 98), trừ ba loại số ở FR-12.
- Mỗi mặt hàng gắn đúng một số lưu hành (QĐ-07).
- Hành vi ERPNext khi tắt cờ mua, bán trên mặt hàng đang có trong đơn nháp phải được Hiếu thử trên site `miyano` của máy dev trước khi làm FR-15 (QĐ-09).

## 3. Mô hình trạng thái

### 3.1. Sáu trạng thái kiểm soát

| Trạng thái | Ý nghĩa | Cờ mua, cờ bán | Chọn vào PO, SO |
|---|---|---|---|
| Chưa phân loại | Mặt hàng mới được chọn "Không" (chờ xác nhận) hoặc "Chưa rõ"; mặt hàng Không phải TBYT bị sửa thông tin then chốt; mặt hàng có từ trước chưa được phân loại | Tắt | Không chọn được |
| Không phải TBYT | Người duyệt đã xác nhận không phải TBYT | Bật | Được, không cảnh báo (trừ RUO, FR-20) |
| TBYT, chờ tra VIMDA | Đã có số; chưa tra, hoặc đã có kết luận đang chờ duyệt; hoặc mặt hàng đã duyệt bị sửa thông tin then chốt | Tắt | Không chọn được |
| TBYT, chờ NCC bổ sung | Chưa có số; Không tìm thấy; Không khớp; người duyệt không đồng ý; số dạng cũ trên mặt hàng chưa từng Đủ điều kiện | Tắt | Không chọn được |
| Đủ điều kiện | Số còn hiệu lực trên VIMDA, khớp mặt hàng, đã duyệt | Bật (trừ cờ tay tắt riêng) | Được, có hiển thị trạng thái |
| Tạm ngưng | Mặt hàng đã từng Đủ điều kiện, nay số bị thu hồi, hết hiệu lực, hoặc số có thời hạn đã đến hạn | Tắt (trừ cờ tay, FR-13) | Không chọn được (trừ cờ tay) |

Ngoài trạng thái, mặt hàng có thể mang: cờ cần duyệt lại (chỉ khi Đủ điều kiện), cờ tay (kèm ngày hết hạn), cờ RUO, cờ "Mua bán như hàng hóa thông thường", trường "Nhóm kiểm tra nhập hàng".

### 3.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
  [*] --> ChuaPhanLoai: T01 tạo, chọn Không hoặc Chưa rõ
  [*] --> ChoTra: T03 tạo, chọn Có, đã có số
  [*] --> ChoNCC: T04 tạo, chọn Có, chưa có số
  ChuaPhanLoai --> KhongPhaiTBYT: T02 người duyệt xác nhận Không phải TBYT
  ChuaPhanLoai --> ChoTra: T03 phân loại TBYT, đã có số
  ChuaPhanLoai --> ChoNCC: T04 phân loại TBYT, chưa có số
  ChuaPhanLoai --> ChuaPhanLoai: T05 Cần thêm thông tin
  ChoTra --> DuDieuKien: T06 khớp, còn hiệu lực, duyệt
  ChoTra --> ChoNCC: T07 không đạt
  ChoNCC --> ChoTra: T08 NCC cung cấp số, hồ sơ mới
  DuDieuKien --> TamNgung: T09 thu hồi, hết hiệu lực, đến hạn
  DuDieuKien --> ChoTra: T10 sửa thông tin then chốt
  DuDieuKien --> DuDieuKien: T11 VIMDA thay đổi, gắn cờ cần duyệt lại
  DuDieuKien --> ChoNCC: T12 mã, model không còn trong phụ lục
  TamNgung --> ChoTra: T13 NCC cung cấp số mới
  KhongPhaiTBYT --> ChuaPhanLoai: T14 sửa thông tin then chốt
  DuDieuKien --> ChoNCC: T15 cờ cần duyệt lại, Không đạt
  KhongPhaiTBYT --> ChuaPhanLoai: T16 mở lại phân loại
  ChoTra --> ChuaPhanLoai: T16
  ChoNCC --> ChuaPhanLoai: T16
  DuDieuKien --> ChuaPhanLoai: T16
  TamNgung --> ChuaPhanLoai: T16
  TamNgung --> ChoTra: T17 tra lại số cũ
  state "Chưa phân loại" as ChuaPhanLoai
  state "Không phải TBYT" as KhongPhaiTBYT
  state "TBYT, chờ tra VIMDA" as ChoTra
  state "TBYT, chờ NCC bổ sung" as ChoNCC
  state "Đủ điều kiện" as DuDieuKien
  state "Tạm ngưng" as TamNgung
```

### 3.3. Bảng chuyển trạng thái

| Mã | Từ | Sự kiện, điều kiện | Đến | Tác động | Ai thực hiện | Nguồn |
|---|---|---|---|---|---|---|
| T01 | (mới) | Tạo mặt hàng, chọn "Không" hoặc "Chưa rõ" | Chưa phân loại | Tắt cờ mua, bán; đưa vào Hàng chờ duyệt TBYT | Hệ thống | BR-01 |
| T02 | Chưa phân loại | Người duyệt xác nhận lựa chọn "Không", hoặc phân loại Không phải TBYT | Không phải TBYT | Bật cờ mua, bán theo giá trị đã khai của mặt hàng; ô "Là TBYT" = không | Người duyệt | BR-07 |
| T03 | (mới); Chưa phân loại | Chọn "Có" khi tạo, hoặc được phân loại TBYT; mặt hàng đã có số | TBYT, chờ tra VIMDA | Cờ mua, bán tắt; xếp vào hàng đợi tra VIMDA | Người quản lý sản phẩm, người duyệt | BR-04, tài liệu 02 |
| T04 | (mới); Chưa phân loại | Chọn "Có" khi tạo, hoặc được phân loại TBYT; chưa có số | TBYT, chờ NCC bổ sung | Cờ mua, bán tắt; tạo nháp Yêu cầu NCC bổ sung | Người quản lý sản phẩm, người duyệt | BR-20 |
| T05 | Chưa phân loại | Người duyệt chọn Cần thêm thông tin | Chưa phân loại | Tạo nháp Yêu cầu NCC bổ sung kèm câu hỏi | Người duyệt | BR-04 |
| T06 | TBYT, chờ tra VIMDA | Số còn hiệu lực, không thu hồi; kết luận Khớp, hoặc Khớp một phần được chấp nhận; người duyệt đồng ý. Khớp đủ, không trường lệch, đã có nhóm thiết bị thì hệ thống tự duyệt (quyết định 28/12/2026) | Đủ điều kiện | Bật cờ mua, bán theo giá trị đã khai của mặt hàng; ghi ngày duyệt | Người duyệt; hệ thống khi khớp đủ | BR-19 |
| T07 | TBYT, chờ tra VIMDA | Không khớp; Không tìm thấy; người duyệt không đồng ý; số hết hiệu lực hoặc thu hồi khi mặt hàng chưa từng Đủ điều kiện (gồm số dạng cũ) | TBYT, chờ NCC bổ sung | Tạo nháp Yêu cầu NCC bổ sung nêu trường không khớp | Người duyệt; hệ thống khi Không tìm thấy | BR-15, BR-16, BR-20, QĐ-02 |
| T08 | TBYT, chờ NCC bổ sung | Nhập số mới hoặc cập nhật hồ sơ | TBYT, chờ tra VIMDA | Tra lại từ đầu; Yêu cầu NCC chuyển Đã phản hồi | Người quản lý sản phẩm | BR-20 |
| T09 | Đủ điều kiện | Tra lại: mã hồ sơ có trong Văn bản thu hồi, hoặc VIMDA ghi hết hiệu lực; hoặc số có thời hạn đến ngày hết hạn | Tạm ngưng | Tắt cờ mua, bán; tắt cả cờ tay nếu lý do là thu hồi; email ngay kèm PO, SO nháp hoặc đang mở; nháp Yêu cầu NCC | Hệ thống | BR-16, BR-21, QĐ-04, QĐ-11 |
| T10 | Đủ điều kiện | Sửa tên, mã hãng, model, NCC mặc định, nhóm hàng hoặc số lưu hành | TBYT, chờ tra VIMDA | Tắt cờ mua, bán; gỡ cờ cần duyệt lại | Hệ thống (khi lưu mặt hàng) | BR-08 |
| T11 | Đủ điều kiện | Tra lại: thông tin trên VIMDA khác lần tra trước (chủ sở hữu số, chủ sở hữu thiết bị, cơ sở sản xuất, tên, phụ lục) nhưng mã, model của mặt hàng vẫn còn trong phụ lục | Đủ điều kiện | Gắn cờ cần duyệt lại; email; cờ mua, bán giữ nguyên | Hệ thống | QĐ-08 |
| T12 | Đủ điều kiện | Tra lại: dòng phụ lục đã được duyệt cho mặt hàng không còn trong phụ lục | TBYT, chờ NCC bổ sung | Tắt cờ mua, bán; email; nháp Yêu cầu NCC | Hệ thống | QĐ-08 |
| T13 | Tạm ngưng | Nhập số mới | TBYT, chờ tra VIMDA | Tra lại từ đầu | Người quản lý sản phẩm | BR-21 |
| T14 | Không phải TBYT | Sửa tên, mã hãng hoặc nhóm hàng | Chưa phân loại | Tắt cờ mua, bán; đưa vào Hàng chờ duyệt TBYT | Hệ thống | BR-08 |
| T15 | Đủ điều kiện, có cờ cần duyệt lại | Người duyệt chọn "Không đạt" | TBYT, chờ NCC bổ sung | Tắt cờ mua, bán; gỡ cờ cần duyệt lại; nháp Yêu cầu NCC | Người duyệt | Quyết định 23/12/2026 |
| T16 | Không phải TBYT; TBYT, chờ tra VIMDA; TBYT, chờ NCC bổ sung; Đủ điều kiện; Tạm ngưng | Người duyệt mở lại phân loại, có lý do | Chưa phân loại | Tắt cờ mua, bán; hủy kết luận đối chiếu đang chờ; đưa vào Hàng chờ duyệt TBYT | Người duyệt | Quyết định 23/12/2026 |
| T17 | Tạm ngưng | Người duyệt yêu cầu tra lại số cũ, có lý do | TBYT, chờ tra VIMDA | Tra lại từ đầu; đạt thì vẫn phải duyệt (T06) | Người duyệt | Quyết định 23/12/2026 |

**Giá trị đã khai:** mỗi mặt hàng khai riêng có dùng để mua, có dùng để bán hay không. Khi trạng thái cho phép, cờ mua, cờ bán trở về đúng giá trị này; ví dụ văn phòng phẩm chỉ mua để dùng thì không thành hàng bán được. Tại ngày chạy, giá trị đã khai lấy từ cờ hiện có.

Không có chuyển trạng thái khi VIMDA lỗi: giữ trạng thái và kết quả gần nhất (BR-22). Sửa các trường khác (giá, mô tả, kho mặc định) không đổi trạng thái.

## 4. Yêu cầu chức năng

Mỗi yêu cầu có mã FR-xx, mức ưu tiên (Must: bắt buộc cho ngày chạy; Should: nên có ở ngày chạy, chậm được tối đa một đợt), nguồn và ca kiểm thử ở mục 11.

### 4.1. Phân loại mặt hàng

#### FR-01. Trạng thái ban đầu của mặt hàng (Must)

1. Khi tạo mặt hàng, ô "Là thiết bị y tế?" là bắt buộc, có ba lựa chọn, không chọn sẵn. Chưa chọn thì không lưu được. Trạng thái ban đầu theo lựa chọn; cờ mua, cờ bán đều tắt:

    | Người tạo chọn | Trạng thái ban đầu | Việc tiếp theo |
    |---|---|---|
    | Có | TBYT, chờ tra VIMDA nếu đã có số (T03); TBYT, chờ NCC bổ sung nếu chưa có số (T04) | Không cần người duyệt xác nhận phân loại; người duyệt xem lại khi duyệt kết luận đối chiếu (FR-08) |
    | Không | Chưa phân loại (T01) | Vào Hàng chờ duyệt TBYT, chờ người duyệt xác nhận; xác nhận xong mới bật mua bán (T02) |
    | Chưa rõ | Chưa phân loại (T01) | Vào Hàng chờ duyệt TBYT để người duyệt phân loại (FR-03) |

2. Người tạo cũng là người duyệt và chọn "Không": có hiệu lực ngay (T02), vẫn bắt buộc ghi lý do.
3. Khi mặt hàng còn Chưa phân loại, người quản lý sản phẩm đổi được lựa chọn; đổi sang "Có" thì chuyển theo T03, T04 [GIẢ ĐỊNH]. Sau khi đã phân loại, ô này chỉ đọc (QĐ-06). Ô không còn tự lấy theo nhóm hàng.
4. Mặt hàng tạo bằng nhập file hoặc API mà thiếu ô này, và mặt hàng có từ trước chưa được phân loại, nhận giá trị "Chưa rõ".
5. Người dùng không tự bật được cờ mua, cờ bán trên mặt hàng; chỉ hệ thống (theo chuyển trạng thái) và người duyệt (cờ tay, FR-13) đổi được.
6. Từ ngày chạy, mọi mặt hàng chưa được phân loại ở trạng thái Chưa phân loại.

Nguồn: BR-01, QĐ-06; quyết định ngày 23/12/2026. Kiểm thử: TC-01, TC-02, TC-62, TC-63.

#### FR-02. Đề xuất phân loại (Đã bỏ)

Bỏ theo quyết định ngày 23/12/2026: Claude không đề xuất phân loại; người tạo chọn theo FR-01 và người duyệt phân loại theo FR-03. Giữ mã FR-02 để không đổi số các yêu cầu khác. Các ca TC-03, TC-04, TC-06, TC-60 bỏ theo.

#### FR-03. Phân loại mặt hàng (Must)

1. Người duyệt mở mặt hàng Chưa phân loại trên Hàng chờ duyệt TBYT (mục 6.1) gồm mặt hàng người tạo chọn "Không" hoặc "Chưa rõ", xem lựa chọn đó, rồi kết luận một trong ba: Không phải TBYT; TBYT; Cần thêm thông tin (kèm câu hỏi cho NCC). Kết luận của người duyệt có thể khác lựa chọn của người tạo. Chỉ người duyệt kết luận được Không phải TBYT.
2. Người duyệt căn cứ cây quyết định 6 câu dưới đây, dừng ở câu đầu tiên có câu trả lời chắc chắn. Người tạo cũng dùng cây này khi chọn. Đây là hướng dẫn nghiệp vụ; hệ thống không tự kết luận.
    1. Có số công bố, số lưu hành hoặc bản phân loại trên VIMDA khớp mặt hàng (đúng cả hậu tố số, tên, chủng loại hoặc mã sản phẩm trong phụ lục) → TBYT, loại theo bản phân loại.
    2. Phụ kiện, linh kiện, vật tư đi kèm một máy là TBYT → TBYT, nhóm "Phụ kiện theo máy chủ", ghi mã máy chủ.
    3. Thuốc thử, chất hiệu chuẩn, vật liệu kiểm soát, dụng cụ chứa mẫu dùng cho xét nghiệm mẫu người với mục đích chẩn đoán → TBYT nhóm IVD; ghi RUO → Không phải TBYT, nhóm RUO.
    4. Sản phẩm khử khuẩn, tiệt khuẩn TBYT → TBYT; sát khuẩn tay, bề mặt, gia dụng → Không phải TBYT.
    5. Nhãn, HDSD hoặc catalogue ghi mục đích y tế theo Điều 2 và tác động chính không phải dược lý → TBYT; tác động dược lý → ngoài phạm vi (thuốc).
    6. Hóa chất phòng thí nghiệm chung, dung môi, văn phòng phẩm, đồ không có mục đích y tế → Không phải TBYT. Không rõ → Cần thêm thông tin.
3. Không đủ thông tin thì chọn Cần thêm thông tin, không đoán.
4. Khi phân loại, người duyệt nhập: nhóm (TBYT thường, IVD, Phụ kiện theo máy chủ, RUO); loại A/B/C/D dự kiến nếu là TBYT; máy chủ nếu là phụ kiện; lý do và căn cứ (điều khoản, link VIMDA nếu có). Lý do là bắt buộc. Mặt hàng người tạo chọn "Có": người tạo điền nhóm, loại, máy chủ nếu biết; người duyệt bổ sung các ô còn thiếu, kể cả ở điểm 5, khi duyệt kết luận đối chiếu.
5. Người duyệt đặt thêm: cờ RUO (nhóm RUO), cờ "Mua bán như hàng hóa thông thường" (TBYT loại B, C, D thuộc danh mục Điều 42), "Nhóm kiểm tra nhập hàng" (mặc định theo nhóm hàng, sửa được).
6. Mỗi lần phân loại, hệ thống lưu một bản ghi Kết quả phân loại mới (không ghi đè), kèm người thực hiện và thời điểm; lựa chọn của người tạo cũng là một bản ghi. Mặt hàng chuyển trạng thái theo T02 đến T05.
7. Cho phân loại nhiều mặt hàng cùng lúc khi chung kết luận, nhóm, loại và lý do; mỗi mặt hàng có bản ghi riêng [GIẢ ĐỊNH, thay cho duyệt theo lô các đề xuất độ tin cậy Cao].
8. Người duyệt mở lại được phân loại đã duyệt nhầm, kể cả khi người tạo chọn nhầm "Có"; bắt buộc ghi lý do (T16).

Nguồn: BR-03 đến BR-07; tài liệu 02; QĐ-10; C-07; quyết định ngày 23/12/2026. Kiểm thử: TC-05, TC-07, TC-08, TC-62, TC-64.

### 4.2. Số lưu hành, tra VIMDA, đối chiếu

#### FR-04. Ghi nhận số lưu hành (Must)

1. Mỗi mặt hàng TBYT gắn đúng một bản ghi Số lưu hành (QĐ-07). Phụ kiện theo máy chủ gắn số của máy chủ; phụ kiện có số riêng thì gắn số riêng.
2. Nhiều NCC cùng cung cấp một số lưu hành: gắn ở mặt hàng. NCC cung cấp số khác: tạo mặt hàng riêng.
3. Bản ghi Số lưu hành gồm: số, phân loại A/B/C/D, chủ sở hữu số, "Miyano là chủ sở hữu số", hàng nhập khẩu, trạng thái (Đang đăng ký, Còn hiệu lực, Hết hiệu lực, Bị thu hồi), vô thời hạn (mặc định có), ngày cấp, ngày hết hạn (chỉ cho ba loại số ở FR-12), NCC cung cấp.
4. Kiểm tra khi lưu:
    1. Bỏ khoảng trắng thừa; giữ chữ Đ có dấu; báo lỗi nếu số chứa "DKLH" không dấu.
    2. Nhận diện loại số theo hậu tố: …/PCBA-[tỉnh] là loại A; …/PCBB-[tỉnh] hoặc /PCBB-BYT là loại B; …ĐKLH/… là loại C hoặc D. Báo lỗi nếu số có dạng …GPNK/… (giấy phép nhập khẩu, không phải số lưu hành).
    3. Số khác hậu tố tỉnh là số khác (260002566/PCBB-HCM khác 260002566/PCBB-HN).
5. Số ở trạng thái "Đang đăng ký" không dùng để kích hoạt mặt hàng.

Nguồn: BR-09, BR-10, BR-06; QĐ-06, QĐ-07; tài liệu 04 bước 1. Kiểm thử: TC-09, TC-10, TC-11.

#### FR-05. Tra VIMDA (Must)

1. Tra trên trang Kết quả dịch vụ công theo phần chữ số: 9 chữ số đầu với loại A, B; 7 chữ số đầu với loại C, D. Chọn dòng có đúng hậu tố.
2. Không thấy: chuẩn hóa số rồi tra lại một lần; vẫn không thấy thì tra theo ô Tên thiết bị y tế và tên doanh nghiệp để gợi ý cho người duyệt; kết luận Không tìm thấy.
3. Đọc cột Trạng thái. Hồ sơ "Đã cập nhật lần n": lấy thông tin hiện hành từ bản mới nhất, tải cả các bản trước.
4. Tra mã hồ sơ trên trang Văn bản thu hồi.
5. Mở chi tiết hồ sơ lấy: tên TBYT, chủng loại, mã sản phẩm, quy cách, cơ sở sản xuất và nước, chủ sở hữu, loại TBYT (loại C hay D chỉ có ở trang chi tiết).
6. Tìm phụ lục ở bốn chỗ: văn bản đề nghị; bảng kê trong file kết quả; file riêng nhãn "Theo phụ lục"; file kết quả là ảnh scan. Ảnh scan: lấy thông tin từ văn bản đề nghị và đánh dấu "Cần đọc file gốc" cho người duyệt.
7. Lưu bản ghi Kết quả tra VIMDA mới: ngày giờ tra, URL nguồn, trạng thái trên VIMDA, có trong Văn bản thu hồi hay không, các trường đọc được, ảnh chụp hoặc bản tải trang chi tiết.
8. VIMDA lỗi hoặc trả trang thiếu bảng kết quả: thử lại theo mục 8; không đổi trạng thái mặt hàng.

Nguồn: BR-11, BR-15, BR-22; tài liệu 04 bước 2 đến 4. Kiểm thử: TC-12 đến TC-16, TC-61.

#### FR-06. Đối chiếu mặt hàng (Must)

1. So mặt hàng với từng dòng phụ lục theo thứ tự ưu tiên: mã sản phẩm (REF) > chủng loại hoặc model > chủ sở hữu > cơ sở sản xuất và nước > tên > quy cách. Tên chỉ để tham khảo.
2. Phụ lục có nhiều cơ sở sản xuất: so cơ sở sản xuất theo đúng dòng phụ lục chứa mã của mặt hàng.
3. Bộ, kit, nhiều cỡ: so đúng mã của mặt hàng trong phụ lục, không chỉ mã chính.
4. Kết luận một trong 5 mức:
    - **Khớp:** mã hoặc model có trong phụ lục, chủ sở hữu đúng, cơ sở sản xuất đúng.
    - **Khớp một phần:** lệch nhỏ cách viết mã (tiền tố, hậu tố, dấu gạch, ví dụ Mindray "A0" và "-00", Abbott "9-"), hoặc tên tiếng Việt khác tên thương mại; hoặc hồ sơ không ghi mã nhưng tên và chủng loại trùng [GIẢ ĐỊNH theo quyết định 08/12/2026]; hoặc đúng mã, đúng chủ sở hữu nhưng khác cơ sở sản xuất (TC-19); hoặc phụ kiện dùng số của máy chủ mà mã phụ kiện không có trong phụ lục.
    - **Không khớp:** model, mã không có trong phụ lục (trừ phụ kiện dùng số của máy chủ); hoặc chủ sở hữu khác; hoặc hồ sơ có ghi mã nhưng khác mã mặt hàng.
    - **Không tìm thấy:** không có số trên VIMDA.
    - **Hết hiệu lực hoặc Đã thu hồi.**
5. Kết luận ghi vào Kết quả tra VIMDA kèm danh sách trường lệch (giá trị trên ERP, giá trị trên VIMDA). Sai lệch phân loại A/B/C/D giữa ERP và VIMDA: ghi trường lệch, lấy theo VIMDA khi duyệt.

Nguồn: BR-12, BR-13, BR-14; tài liệu 04 bước 5, 6. Kiểm thử: TC-17 đến TC-21.

#### FR-07. Lưu bằng chứng và bộ hồ sơ (Must)

1. Tải từ VIMDA văn bản công bố hoặc quyết định cấp số, phụ lục, bản phân loại, nhãn, HDSD và các chứng từ có trên hồ sơ; đặt tên theo mã chứng từ; gắn vào bản ghi Số lưu hành; lưu URL nguồn và mã băm SHA-256; giữ nguyên tệp gốc.
2. Báo đủ, thiếu theo sheet "Ma trận chứng từ" (23 chứng từ, mức theo loại A/B/C/D), với điều chỉnh: CO, CQ hạ xuống "Bổ sung" và chỉ xét ở Phiếu nhập hàng (QĐ-05). Ba chứng từ "BB có điều kiện" xét theo "Miyano là chủ sở hữu số" và "Hàng nhập khẩu"; GPNK, UQNK chỉ xét khi Hàng nhập khẩu; IVD chỉ xét khi mặt hàng nhóm IVD.
3. Đủ, thiếu là một chỉ báo riêng trên mặt hàng; không phải điều kiện kích hoạt.
4. Ngày hết hạn của giấy tờ đi kèm (ISO 13485, CFS, giấy ủy quyền...) được lưu để tham khảo; không tính trạng thái, không cảnh báo (QĐ-06, BR-30).

Nguồn: BR-18, BR-30; QĐ-05, QĐ-06; YC-06. Kiểm thử: TC-22, TC-23.

#### FR-08. Duyệt kết luận đối chiếu và kích hoạt (Must)

1. Người duyệt xem kết luận trên Hàng chờ duyệt (mục 6.1): mặt hàng và VIMDA đặt cạnh nhau, trường lệch tô màu, link, tệp phụ lục.
2. Chỉ chuyển Đủ điều kiện (T06) khi cùng lúc: số còn hiệu lực trên VIMDA và không có trong Văn bản thu hồi; kết luận Khớp, hoặc Khớp một phần được người duyệt chấp nhận từng trường hợp; người duyệt bấm Đồng ý. Từ 28/12/2026: kết luận Khớp, không trường lệch, không cần đọc file gốc, đã có nhóm thiết bị thì hệ thống tự duyệt.
3. Không đồng ý, Không khớp, Không tìm thấy, hoặc số hết hiệu lực trên mặt hàng chưa từng Đủ điều kiện: chuyển TBYT, chờ NCC bổ sung (T07) và tạo nháp Yêu cầu NCC bổ sung. Không khớp, Không tìm thấy, hết hiệu lực thì hệ thống tự chuyển (28/12/2026).
4. Khi duyệt, trạng thái bản ghi Số lưu hành cập nhật theo VIMDA (ví dụ "Đang đăng ký" thành "Còn hiệu lực").
5. Bản cam kết của NCC không phải điều kiện kích hoạt (QĐ-03).

Nguồn: BR-14, BR-17, BR-19, BR-20; QĐ-02, QĐ-03. Kiểm thử: TC-24, TC-25, TC-26.

#### FR-09. Yêu cầu NCC bổ sung (Must)

1. Chứng từ "Yêu cầu NCC bổ sung" gồm: NCC, mặt hàng, số lưu hành NCC khai, kết luận, danh sách trường không khớp (giá trị ERP, giá trị VIMDA), link bằng chứng, việc NCC cần làm, hạn phản hồi, người phụ trách.
2. Hệ thống tạo nháp với nội dung theo bảng "Nguyên nhân thường gặp" của tài liệu 04 (gõ sai định dạng, sai hậu tố tỉnh, khai nhầm loại giấy, số cũ trước 2022, model mới chưa có trong số, sai cơ sở sản xuất).
3. Trạng thái: Nháp → Đã gửi → Đã phản hồi → Đóng; hoặc Hủy.
4. Người quản lý sản phẩm xem rồi bấm Gửi; email đi từ hộp thư công ty tới người liên hệ của NCC (ghi trên NCC theo bản cam kết). Hệ thống không tự gửi.
5. Hạn phản hồi = ngày gửi + 5 ngày làm việc (thứ Hai đến thứ Sáu, trừ ngày nghỉ lễ). Quá hạn: email nhắc người quản lý sản phẩm.
6. Nhập số mới hoặc hồ sơ mới cho mặt hàng liên quan: yêu cầu tự chuyển Đã phản hồi; mặt hàng chuyển TBYT, chờ tra VIMDA (T08, T13).

Nguồn: BR-20, BR-21; C-02; tài liệu 03 mục 6. Kiểm thử: TC-27.

#### FR-10. Sửa thông tin then chốt (Must)

1. Mặt hàng Đủ điều kiện (hoặc TBYT, chờ NCC bổ sung, Tạm ngưng) bị sửa tên, mã hãng, model, NCC mặc định, nhóm hàng hoặc số lưu hành: khi lưu, hệ thống chuyển TBYT, chờ tra VIMDA, tắt cờ mua, bán, gỡ cờ cần duyệt lại (T10).
2. Mặt hàng Không phải TBYT bị sửa tên, mã hãng hoặc nhóm hàng: chuyển Chưa phân loại, tắt cờ mua, bán, đưa vào Hàng chờ duyệt TBYT (T14).
3. Mặt hàng TBYT, chờ tra VIMDA bị sửa các trường ở điểm 1: hủy kết luận đối chiếu đang chờ duyệt, tra và đối chiếu lại.
4. Mặt hàng TBYT, chờ NCC bổ sung chưa có số: giữ nguyên trạng thái, vì chưa có số để tra. Thêm NCC phụ không tính là sửa NCC.
5. Trước khi lưu, hệ thống hỏi xác nhận: "Sửa trường này sẽ tắt mua bán mặt hàng đến khi duyệt lại. Tiếp tục?".
6. Sửa trường khác không đổi trạng thái.

Nguồn: BR-08; quyết định ngày 23/12/2026. Kiểm thử: TC-28, TC-29, TC-65.

### 4.3. Tra lại định kỳ và số có thời hạn

#### FR-11. Tra lại VIMDA 30 ngày một lần (Must)

1. Mỗi đêm, tác vụ tra lại các số lưu hành gắn với mặt hàng Đủ điều kiện có ngày tra gần nhất + 30 ngày ≤ hôm nay; cùng lượt tra lại số CBMB của NCC đến hạn (FR-17).
2. Kết quả:
    1. Còn hiệu lực, không thu hồi, thông tin không đổi: cập nhật ngày tra gần nhất.
    2. Mã hồ sơ có trong Văn bản thu hồi, hoặc VIMDA ghi hết hiệu lực: T09 (Tạm ngưng).
    3. Thông tin đổi (chủ sở hữu số, chủ sở hữu thiết bị, cơ sở sản xuất, tên, phụ lục) nhưng mã, model của mặt hàng vẫn còn trong phụ lục: T11 (gắn cờ cần duyệt lại, giữ mua bán).
    4. Dòng phụ lục đã được duyệt cho mặt hàng không còn: T12 (TBYT, chờ NCC bổ sung). So với dòng đã duyệt, không so lại mã trên ERP, để mặt hàng "Khớp một phần" không bị tắt lại ở mỗi lượt tra.
    5. VIMDA lỗi: giữ trạng thái và kết quả cũ; thử lại theo mục 8; ngày tra gần nhất không đổi, nên sau 30 ngày dòng đơn hiện cảnh báo vàng.
3. Hệ thống không tự hủy PO, SO.
4. Người duyệt gỡ cờ cần duyệt lại sau khi xem thay đổi: chọn "Vẫn đạt" (giữ Đủ điều kiện, ghi người, thời điểm) hoặc "Không đạt" (chuyển TBYT, chờ NCC bổ sung, T15).

Nguồn: BR-21, BR-22; QĐ-08; YC-10. Kiểm thử: TC-30 đến TC-34, TC-66.

#### FR-12. Số có ghi thời hạn (Must)

1. Ba loại số có thời hạn: số cấp khẩn cấp (phòng chống dịch, thiên tai, thảm họa); giấy chứng nhận đăng ký lưu hành TBYT sản xuất trong nước (cũ); số đăng ký lưu hành IVD cấp từ 2020. Với ba loại này, bỏ tích "Vô thời hạn" và bắt buộc ngày hết hạn.
2. Trước ngày hết hạn 30 ngày: email người phụ trách nhóm hàng (QĐ-04).
3. Đến ngày hết hạn: T09 (Tạm ngưng).
4. Số giấy phép nhập khẩu cấp 2018 đến 2021, số IVD cấp 2014 đến 2019 và số dạng …NK/BYT-TB-CT không dùng để kích hoạt; khi tra cho kết luận Không tìm thấy hoặc Hết hiệu lực (T07 với mặt hàng chưa từng Đủ điều kiện; T09 với mặt hàng đang Đủ điều kiện).
5. Số cấp theo Nghị định 36/2016 hợp lệ nếu VIMDA còn hiệu lực.

Nguồn: BR-16, BR-17; QĐ-02, QĐ-04; YC-09. Kiểm thử: TC-35, TC-36.

### 4.4. Cờ tay cho trường hợp đặc biệt

#### FR-13. Cờ mua, cờ bán bật tay (Must)

1. Người duyệt bật hoặc tắt riêng cờ mua hoặc cờ bán của một mặt hàng, bắt buộc nhập: lý do, trường hợp (danh sách dưới), chứng từ đính kèm, ngày hết hạn.
2. Ngày hết hạn: hàng tồn theo Điều 76 khoản 1 thì bằng hạn dùng của lô tồn; trường hợp khác tối đa 12 tháng kể từ ngày bật, gia hạn được [GIẢ ĐỊNH, C-01].
3. Trong hạn, cờ tay thắng tác vụ tự động, trừ khi số bị thu hồi: khi đó T09 tắt luôn cờ tay. Hết hạn: cờ mua, bán trở về theo trạng thái.
4. Bất kỳ người duyệt nào cũng được tắt cờ tay trước hạn, có ghi lý do.
5. Mỗi lần bật, tắt, gia hạn ghi một dòng nhật ký không sửa được.
6. Trường hợp và cách xử lý (pháp chế xác nhận):

| Trường hợp | Căn cứ | Cờ mua | Cờ bán | Ghi chú |
|---|---|---|---|---|
| Nghiên cứu, thử nghiệm, đào tạo, sửa chữa | Điều 24 | Bật | Tắt | Mặt hàng riêng; đính giấy phép nhập khẩu nếu thuộc diện Điều 48 |
| Viện trợ, nhân đạo, hội chợ, triển lãm, quà tặng | Điều 24 | Bật | Tắt | Mặt hàng riêng; người phụ trách xử lý phiếu xuất |
| Cấp bách phòng chống dịch, thiên tai | Điều 24 | Bật | Bật | Theo văn bản Bộ Y tế; ngày hết hạn ghi trên văn bản |
| Sản xuất để xuất khẩu, triển lãm ở nước ngoài | Điều 24 | Theo nhu cầu | Bật | Mặt hàng xuất khẩu riêng |
| Hàng nhập, sản xuất trước 01/01/2022 | Điều 76 khoản 1 | Tắt | Bật | Đến hết hạn dùng; người phụ trách xác nhận lô tồn |

Nguồn: BR-23, BR-24; QĐ-11; C-01. Kiểm thử: TC-37, TC-38.

### 4.5. Đơn mua, đơn bán

#### FR-14. Hiển thị và cảnh báo trên PO, SO (Must)

1. Khi chọn mặt hàng TBYT vào dòng PO hoặc SO, dòng hiển thị: trạng thái kiểm soát, ngày tra gần nhất, link bằng chứng.
2. Cảnh báo vàng, không chặn, khi:
    1. Hôm nay − ngày tra gần nhất > 30 ngày lịch [GIẢ ĐỊNH: ngày lịch, "quá 30" nghĩa là lớn hơn 30].
    2. Mặt hàng có cờ cần duyệt lại.
    3. Trên PO: NCC chưa có bản cam kết đã ký (QĐ-03).
    4. Trên PO: mặt hàng TBYT loại B, C, D không có cờ "Mua bán như hàng hóa thông thường" và số CBMB của NCC không còn hiệu lực hoặc chưa có (FR-17).
    5. Trên SO: mặt hàng có cờ RUO (FR-20).
3. Mặt hàng Không phải TBYT không có RUO: không hiển thị gì thêm.
4. Ghi Nhật ký cảnh báo khi lưu và khi submit đơn, chỉ cho dòng có cảnh báo (mục 5).
5. Không chặn lưu hay submit vì các cảnh báo trên.
6. Hiển thị chỉ đọc dữ liệu đã lưu, không gọi VIMDA.

Nguồn: BR-25; QĐ-03, QĐ-08, QĐ-12; C-05, C-07. Kiểm thử: TC-39 đến TC-43.

#### FR-15. Mặt hàng không chọn được và đơn có mặt hàng vừa bị tắt (Must)

1. Mặt hàng có cờ mua (hoặc cờ bán) tắt không chọn được vào dòng PO (hoặc SO) mới. Khi người dùng gõ mã hoặc tên mặt hàng TBYT bị tắt, hệ thống hiện: "Mặt hàng <mã> đang ở trạng thái <trạng thái>; đang chờ <người duyệt hoặc NCC bổ sung: nội dung>".
2. PO, SO tạo **trước ngày chạy**: các dòng đã có được giữ và submit được dù mặt hàng chưa kích hoạt; không thêm được dòng mới với mặt hàng đó. Ngoại lệ: mặt hàng Tạm ngưng vì số bị thu hồi thì không submit được dòng đó (QĐ-09).
3. PO, SO tạo **từ ngày chạy** có mặt hàng sau đó bị tắt: không submit được dòng đó; người phụ trách bỏ dòng hoặc chờ mặt hàng được duyệt lại. Email ở T09, T12 liệt kê các đơn này.
4. Ngày chạy: gửi người phụ trách danh sách PO, SO đang mở có mặt hàng chưa duyệt để ưu tiên duyệt.
5. Báo giá: chọn được mặt hàng chưa duyệt, dòng có nhãn trạng thái. Chuyển báo giá thành SO thì theo điểm 1.
6. Phiếu giao, phiếu nhập, hóa đơn, báo giá NCC và phiếu trả hàng không bị chặn khi cờ tắt do kiểm soát TBYT. Mặt hàng khai "không dùng để mua" hoặc "không dùng để bán" vẫn bị ERPNext chặn như hiện nay.
7. Thêm dòng bằng nút "Update Items" trên PO, SO đã duyệt cũng theo điểm 1.
8. Trước khi lưu Ngày chạy, hệ thống báo số mặt hàng và số PO, SO đang mở sẽ bị ảnh hưởng.
9. Điều kiện làm: Hiếu thử hành vi ERPNext trên site `miyano` của máy dev và xác nhận cách tùy biến được điểm 2 trước khi phát triển.

Nguồn: BR-01, BR-21; QĐ-09; C-09. Kiểm thử: TC-44, TC-45, TC-46, TC-67, TC-68.

### 4.6. Nhập hàng

#### FR-16. Kiểm tra chứng từ trên Phiếu nhập hàng (Must)

1. Mỗi mặt hàng TBYT có trường "Nhóm kiểm tra nhập hàng": Thiết bị hoặc Vật tư tiêu hao. Mặc định lấy theo nhóm hàng; người duyệt sửa được. Không dùng cờ tài sản cố định của ERPNext, vì Miyano kinh doanh thiết bị (máy siêu âm, hệ thống nội soi, máy tiệt trùng hơi nước, máy rửa khử khuẩn...) như hàng có tồn kho (QĐ-10).
2. **Thiết bị:** bắt buộc số serial (mặt hàng bật "Có số serial"). Model và mã nhà sản xuất trên phiếu nhập phải trùng model, mã của mặt hàng. CO, CQ đính theo số serial.
3. **Vật tư tiêu hao:** bắt buộc số lô và hạn dùng. Mã sản phẩm trên phiếu nhập phải trùng mã của mặt hàng. CO, CQ/COA đính theo lô khi danh sách chứng từ yêu cầu.
4. Danh sách chứng từ cần có chọn trên PO (theo hợp đồng hoặc hồ sơ thầu), tự chuyển sang Phiếu nhập; người phụ trách giao nhận sửa được trên Phiếu nhập.
5. Khi submit Phiếu nhập, hệ thống so danh sách chứng từ với tệp đã đính và các trường trên; thiếu hoặc lệch thì cảnh báo.
6. Trường "Kết quả kiểm tra chứng từ": Đủ; Thiếu – chấp nhận; Lệch – chấp nhận. Khác "Đủ" thì bắt buộc ghi lý do. Phiếu vẫn submit được (QĐ-01).
7. Mặt hàng đã có giao dịch thì ERPNext không cho bật thêm quản lý lô hoặc serial. Trước ngày chạy, hệ thống lập danh sách các mặt hàng này để quyết cách xử lý.

Nguồn: BR-26, BR-27; QĐ-01, QĐ-05, QĐ-10; C-04. Kiểm thử: TC-47 đến TC-50.

### 4.7. Hồ sơ NCC, hồ sơ Miyano

#### FR-17. Hồ sơ NCC và hồ sơ Miyano (Must)

1. Trên NCC lưu: bản cam kết (tệp, ngày ký, người ký, phiên bản mẫu), số CBMB và ngày công bố, người liên hệ và nhận thông báo (theo bản cam kết), kết quả tra số CBMB gần nhất.
2. Nhận Phụ lục danh mục TBYT của bản cam kết bằng file Excel theo mẫu tài liệu 03 (10 cột: tên TBYT, chủng loại hoặc model, mã sản phẩm, quy cách, chủ sở hữu thiết bị, cơ sở sản xuất và nước, loại, số lưu hành, chủ sở hữu số). Mỗi dòng ghép với mặt hàng (khớp theo mã sản phẩm) và trở thành đầu vào của FR-04, FR-05; dòng không ghép được đưa vào danh sách để người quản lý sản phẩm xử lý.
3. Số CBMB của NCC tra khi nhận và tra lại 30 ngày một lần (FR-11). Không còn hiệu lực: email người phụ trách, không tắt mặt hàng.
4. Trên Công ty lưu số CBMB của Miyano để xuất kèm hồ sơ cho khách hàng (FR-21).
5. NCC không phải chủ sở hữu số cung cấp tài liệu chứng minh chuỗi phân phối khi được yêu cầu; tài liệu đính trên NCC.

Nguồn: BR-28, BR-29; QĐ-03; C-07; YC-12, YC-13. Kiểm thử: TC-51, TC-52.

### 4.8. Email, xuất hồ sơ, RUO, báo cáo

#### FR-18. Bảng người phụ trách theo nhóm hàng (Must)

1. Bảng trên ERP: nhóm hàng, người nhận chính, người dự phòng. Xuân lập và giữ bảng.
2. Nhóm chưa có người: gửi Xuân.
3. Người dự phòng nhận bản sao mọi email của nhóm.

Nguồn: C-03. Kiểm thử: TC-53.

#### FR-19. Email cảnh báo (Must)

Gửi theo bảng FR-18, nội dung theo mục 7:

| Sự kiện | Khi nào gửi | Người nhận |
|---|---|---|
| Mặt hàng chuyển Tạm ngưng (T09) | Ngay, một email mỗi mặt hàng | Người phụ trách nhóm hàng |
| Mặt hàng chuyển TBYT, chờ NCC bổ sung do tra lại (T12) | Ngay, một email mỗi mặt hàng | Người phụ trách nhóm hàng |
| Cờ cần duyệt lại (T11) | Gộp theo lượt tra | Người phụ trách nhóm hàng và ba người duyệt |
| Quá 30 ngày chưa tra được, số CBMB của NCC hết hiệu lực | Gộp theo lượt tra | Người phụ trách nhóm hàng |
| Số có thời hạn còn 30 ngày (FR-12) | Gộp theo lượt tra | Người phụ trách nhóm hàng |
| Có mặt hàng chờ phân loại hoặc kết luận đối chiếu chờ duyệt | Gộp mỗi ngày lúc 08:00 | Người duyệt |
| Mặt hàng chờ phân loại hoặc kết luận đối chiếu chờ duyệt quá 2 ngày làm việc | Gộp mỗi ngày lúc 08:00 | Người duyệt |
| Yêu cầu NCC bổ sung quá hạn phản hồi | Gộp mỗi ngày lúc 08:00 | Người quản lý sản phẩm |

Nguồn: BR-21, BR-29; QĐ-04, QĐ-08; C-03, C-08. Kiểm thử: TC-54, TC-55.

#### FR-20. Cờ RUO (Should)

1. Mặt hàng có cờ RUO: cảnh báo trên dòng SO "Chỉ dùng cho nghiên cứu (RUO), không bán cho mục đích chẩn đoán".
2. In dòng "Chỉ dùng cho nghiên cứu (RUO)" dưới tên mặt hàng trên mẫu in Phiếu giao hàng và Hóa đơn bán hàng.

Nguồn: BR-05; QĐ-12. Kiểm thử: TC-56.

#### FR-21. Xuất hồ sơ truy vết (Must)

1. **Theo mặt hàng:** một file ZIP gồm một PDF tóm tắt (thông tin mặt hàng, số lưu hành, lịch sử phân loại, lịch sử tra VIMDA, người duyệt, thời điểm, cờ tay) và các tệp gốc đã lưu, kèm danh sách mã băm SHA-256.
2. **Theo đơn bán:** một file ZIP gộp hồ sơ các mặt hàng TBYT trong đơn, cộng số CBMB của Miyano.
3. Người duyệt và Bán hàng được xuất.

Nguồn: BR-31; YC-11; C-06. Kiểm thử: TC-57.

#### FR-22. Báo cáo (Should)

1. Đủ, thiếu hồ sơ theo loại A, B, C, D (FR-07).
2. Danh sách Yêu cầu NCC bổ sung theo trạng thái, NCC, quá hạn.
3. Mặt hàng theo trạng thái kiểm soát, nhóm hàng, ngày tra gần nhất (lọc quá 30 ngày), cờ cần duyệt lại, cờ tay sắp hết hạn.
4. NCC chưa có bản cam kết; NCC có số CBMB không còn hiệu lực.

Nguồn: BRD mục 7. Kiểm thử: TC-58.

### 4.9. Truy vết

#### FR-23. Nhật ký không sửa được (Must)

1. Kết quả phân loại, Kết quả tra VIMDA, quyết định duyệt, cờ tay, Nhật ký cảnh báo, kết quả kiểm tra chứng từ: chỉ thêm, không sửa, không xóa, kể cả quản trị hệ thống qua giao diện. Riêng phần duyệt (người duyệt, thời điểm, quyết định) ghi được đúng một lần rồi khóa.
2. Mỗi bản ghi lưu người, thời điểm, bằng chứng (link, tệp).
3. Mỗi lần đổi trạng thái kiểm soát của mặt hàng ghi lịch sử: trạng thái cũ, mới, mã chuyển (T01 đến T17), người hoặc tác vụ, thời điểm.

Nguồn: BR-24, BR-31; YC-11. Kiểm thử: TC-59.

## 5. Dữ liệu

Đặc tả ở mức nghiệp vụ. Tên DocType, tên trường kỹ thuật và việc dùng lại DocType hiện có do Hiếu đề xuất ở Việc 1 (tài liệu 04), theo các ràng buộc dưới đây.

### 5.1. Thay đổi trên dữ liệu đang có (QĐ-06)

| Đối tượng | Trường hiện có (sheet "Trường dữ liệu") | Thay đổi |
|---|---|---|
| Mặt hàng, tab Hồ sơ TBYT | Tình trạng hồ sơ (6 trạng thái cũ: Số lưu hành hết hiệu lực, Chưa có số lưu hành, Có chứng từ hết hạn, Thiếu chứng từ bắt buộc, Sắp hết hạn, Đủ hồ sơ mặt hàng) | Bỏ; thay bằng Trạng thái kiểm soát (6 trạng thái ở mục 3.1) và chỉ báo Đủ, thiếu chứng từ riêng |
| Mặt hàng, tab Hồ sơ TBYT | Là thiết bị / vật tư y tế (tự lấy theo nhóm hàng, sửa tay được) | Thành ô bắt buộc "Là thiết bị y tế?" (Có / Không / Chưa rõ), không tự lấy theo nhóm hàng; chỉ đọc sau khi đã phân loại (FR-01) |
| Mặt hàng, tab Hồ sơ TBYT | Số lưu hành (liên kết, chọn được số Đang đăng ký) | Giữ một liên kết (QĐ-07); số Đang đăng ký không dùng để kích hoạt |
| Bản ghi Số lưu hành | Vô thời hạn; Ngày hết hạn bắt buộc khi không tích Vô thời hạn | Mặc định tích Vô thời hạn; chỉ bỏ tích cho ba loại số ở FR-12 |
| Bản ghi Số lưu hành | Chủ sở hữu (một ô) | Là chủ sở hữu thiết bị; thêm ô "Chủ sở hữu số" |
| Chứng từ | Trạng thái Còn hiệu lực / Sắp hết hạn / Hết hạn / Đã thay thế theo ngày hết hạn | Với ISO 13485, CE, FDA, CFS, giấy ủy quyền: lưu ngày hết hạn, không tính trạng thái, không cảnh báo |
| Sheet "Ma trận chứng từ" | CO, CQ "Bắt buộc"; GPNK, IVD, UQNK chưa có điều kiện | CO, CQ thành "Bổ sung", xét ở Phiếu nhập; thêm điều kiện "Hàng nhập khẩu" cho GPNK, UQNK và "Là IVD" cho IVD |

### 5.2. Dữ liệu thêm mới

| Đối tượng | Trường nghiệp vụ | Ghi chú |
|---|---|---|
| Mặt hàng (thêm trường) | Trạng thái kiểm soát; cờ cần duyệt lại; cờ RUO; cờ "Mua bán như hàng hóa thông thường"; Nhóm kiểm tra nhập hàng (Thiết bị / Vật tư tiêu hao); ngày tra gần nhất (lấy từ Kết quả tra VIMDA); chỉ báo đủ, thiếu chứng từ; máy chủ (nếu là phụ kiện); model; cơ sở sản xuất và nước; dùng để mua, dùng để bán (giá trị đã khai) | Trạng thái và cờ chỉ hệ thống, người duyệt đổi |
| Kết quả phân loại (mới, nhiều dòng mỗi mặt hàng) | Mặt hàng; lựa chọn của người tạo (Có / Không / Chưa rõ); kết luận (Không phải TBYT / TBYT / Cần thêm thông tin); nhóm; loại A/B/C/D; máy chủ; lý do, căn cứ; câu hỏi cho NCC (nếu cần thêm thông tin); người thực hiện, thời điểm | Chỉ thêm (FR-23) |
| Kết quả tra VIMDA (mới, nhiều dòng mỗi số) | Số lưu hành; thời điểm tra; URL; trạng thái trên VIMDA; có trong Văn bản thu hồi; mã hồ sơ; các trường đọc được; vị trí phụ lục; cờ "Cần đọc file gốc"; kết luận đối chiếu (5 mức); danh sách trường lệch; người duyệt, thời điểm, quyết định; tệp ảnh chụp hoặc bản tải | Chỉ thêm |
| Cờ tay (mới) | Mặt hàng; cờ (mua / bán); bật hay tắt; trường hợp; lý do; chứng từ; ngày hết hạn; người, thời điểm | Chỉ thêm; giá trị hiện hành là dòng mới nhất còn hạn |
| Lịch sử trạng thái (mới) | Mặt hàng; trạng thái cũ, mới; mã chuyển; người hoặc tác vụ; thời điểm | Chỉ thêm |
| Yêu cầu NCC bổ sung (mới) | Như FR-09 | Có trạng thái |
| Người phụ trách theo nhóm hàng (mới) | Nhóm hàng; người nhận chính; người dự phòng | Xuân sửa |
| Nhật ký cảnh báo (mới) | Loại chứng từ (PO, SO); số chứng từ; dòng; mặt hàng; trạng thái kiểm soát lúc đó; ngày tra gần nhất; loại cảnh báo; sự kiện (lưu / submit); người dùng; thời điểm | Chỉ thêm |
| NCC (thêm trường) | Bản cam kết (tệp, ngày ký, người ký, phiên bản mẫu); số CBMB, ngày công bố, kết quả tra gần nhất; người liên hệ nhận thông báo | |
| Công ty (thêm trường) | Số CBMB của Miyano, ngày công bố, tệp | |
| Cài đặt TBYT (mới) | Người duyệt TBYT (danh sách người dùng); Ngày chạy | Mục 2.2; có lưu lịch sử thay đổi |
| PO (thêm) | Danh sách chứng từ cần có khi giao hàng (theo mã chứng từ) | Chuyển sang Phiếu nhập |
| Phiếu nhập hàng (thêm) | Danh sách chứng từ cần có; Kết quả kiểm tra chứng từ (Đủ / Thiếu – chấp nhận / Lệch – chấp nhận); lý do; model trên dòng hàng | |

## 6. Màn hình

### 6.1. Hàng chờ duyệt TBYT

- Danh sách mặt hàng cần người duyệt: chờ xác nhận "Không"; chờ phân loại ("Chưa rõ"); có kết luận đối chiếu; có cờ cần duyệt lại.
- Cột: mặt hàng, nhóm hàng, NCC, loại việc, lựa chọn của người tạo, kết luận đối chiếu (nếu có), ngày vào hàng chờ, số ngày chờ.
- Lọc: nhóm hàng, NCC, loại việc, quá hạn 2 ngày làm việc.
- Mở một dòng: hai cột cạnh nhau (thông tin mặt hàng trên ERP | thông tin trên VIMDA), trường lệch tô màu; link VIMDA; tệp phụ lục; cờ "Cần đọc file gốc". Với việc phân loại: thông tin mặt hàng, ảnh nhãn hoặc catalogue nếu có, và các ô nhập ở FR-03.
- Nút: Không phải TBYT, TBYT, Cần thêm thông tin (phân loại); Đồng ý, Không đồng ý (đối chiếu); Vẫn đạt, Không đạt (cờ cần duyệt lại). Chọn nhiều dòng chờ phân loại để phân loại cùng lúc (FR-03 điểm 7).

### 6.2. Tab Hồ sơ TBYT trên mặt hàng

Trạng thái kiểm soát; cờ cần duyệt lại; cờ tay và ngày hết hạn; cờ RUO; cờ "Mua bán như hàng hóa thông thường"; Nhóm kiểm tra nhập hàng; số lưu hành và kết quả tra gần nhất; chỉ báo đủ, thiếu chứng từ và bảng chứng từ; lịch sử phân loại, tra cứu, trạng thái; nút Xuất hồ sơ truy vết.

### 6.3. Dòng PO, SO

Một chỉ báo nhỏ trên dòng: xanh (Đủ điều kiện, không cảnh báo) hoặc vàng (có cảnh báo ở FR-14); di chuột hoặc bấm vào thấy trạng thái, ngày tra gần nhất, link bằng chứng, nội dung cảnh báo.

### 6.4. Thông báo khi không chọn được mặt hàng

Theo FR-15 điểm 1. Ví dụ: "Mặt hàng VT-00123 đang ở trạng thái TBYT, chờ NCC bổ sung; đang chờ NCC Vietmed cung cấp số lưu hành có phụ lục chứa mã sản phẩm (Yêu cầu YC-NCC-0045, hạn 28/12/2026)."

### 6.5. Phiếu nhập hàng

Bảng chứng từ cần có (mã, đã đính hay chưa); cảnh báo thiếu, lệch theo từng dòng mặt hàng; trường Kết quả kiểm tra chứng từ và lý do.

## 7. Mẫu email

Tiêu đề chung: `[SLH-TBYT] <Sự kiện> – <Mã mặt hàng> – <Số lưu hành>`; email gộp: `[SLH-TBYT] Tổng hợp lượt tra ngày <dd/mm/yyyy> – <Nhóm hàng>`.

Nội dung bắt buộc (email một mặt hàng):

1. Mặt hàng (mã, tên, nhóm hàng), số lưu hành, NCC.
2. Trạng thái cũ → mới, mã chuyển, thời điểm.
3. Lý do (ví dụ: "Mã hồ sơ … có trong Văn bản thu hồi ngày …"), link bằng chứng.
4. PO, SO nháp hoặc đang mở có mặt hàng (số, khách hàng hoặc NCC, ngày, trạng thái).
5. Việc cần làm và người làm (ví dụ: "Gửi Yêu cầu NCC bổ sung YC-NCC-… cho NCC …; xử lý hàng tồn theo quyết định thu hồi").

Email gộp: một bảng, mỗi dòng một mặt hàng với các cột trên.

## 8. Tác vụ tự động

| Tác vụ | Lịch | Việc làm | Khi lỗi |
|---|---|---|---|
| Tra VIMDA cho mặt hàng mới duyệt TBYT | Ngay khi lưu, mọi giờ (quyết định 28/12/2026); tra bù mỗi giờ, 08:00–17:30 thứ Hai đến thứ Sáu | Hàng đợi TBYT, chờ tra VIMDA chưa có kết quả (FR-05 đến FR-07) | Như tra lại |
| Tra lại định kỳ | Hằng đêm, từ 22:00, xong trước 06:00 | Số đến hạn 30 ngày; số CBMB của NCC đến hạn (FR-11, FR-17) | Mỗi số thử lại 3 lần, cách nhau tăng dần từ 1 giây; vẫn lỗi thì để đêm sau; không đổi trạng thái |
| Số có thời hạn, cờ tay hết hạn | Hằng đêm | Email trước 30 ngày; đến hạn thì Tạm ngưng (FR-12); cờ tay hết hạn thì trả cờ theo trạng thái (FR-13) | – |
| Email tổng hợp người duyệt, nhắc quá hạn | 08:00 ngày làm việc | FR-19 | – |

Các tác vụ dùng tài khoản hệ thống riêng; không chạy chồng lượt (lượt trước chưa xong thì lượt sau bỏ qua). Ngày làm việc: thứ Hai đến thứ Sáu, trừ ngày nghỉ lễ trong lịch nghỉ của công ty trên ERP.

## 9. Yêu cầu phi chức năng

| Mã | Hạng mục | Yêu cầu | Nguồn |
|---|---|---|---|
| NFR-01 | Khối lượng | Khoảng 600 mặt hàng, hơn 150 số lưu hành; thiết kế chịu được gấp 3 lần | BRD mục 7 |
| NFR-02 | Tải lên VIMDA | Tuần tự, tối đa 1 yêu cầu mỗi 2 giây; tra định kỳ chạy ngoài giờ làm việc | C-10 [GIẢ ĐỊNH] |
| NFR-03 | Thời gian tra lại | Toàn bộ số đến hạn trong đêm xong trước 06:00 | C-10 [GIẢ ĐỊNH] |
| NFR-04 | Chịu lỗi VIMDA | Không đổi trạng thái mặt hàng chỉ vì cổng lỗi; giữ kết quả gần nhất | BR-22 |
| NFR-05 | Hiển thị trên đơn | Chỉ báo trạng thái trên dòng PO, SO hiện dưới 1 giây; không gọi VIMDA | C-10 |
| NFR-06 | Lưu trữ | Không xóa hồ sơ, nhật ký trong thời gian còn kinh doanh mặt hàng và tối thiểu 10 năm sau | C-10 [GIẢ ĐỊNH; pháp chế xác nhận] |
| NFR-07 | Toàn vẹn tệp | SHA-256 cho mọi tệp tải về; tệp giữ nguyên bản gốc; lưu dạng riêng tư | YC-06 |
| NFR-08 | Nhật ký | Các bản ghi ở FR-23 chỉ thêm, không sửa, không xóa | BR-31 |
| NFR-09 | Bảo mật | Không lưu mật khẩu NCC | Yêu cầu phi chức năng của 01 |
| NFR-10 | Sao lưu | Theo lịch sao lưu hiện có của SupplyCore, gồm cả tệp riêng tư | C-10 |
| NFR-11 | Môi trường | Phát triển và kiểm thử trên site `miyano` của máy dev, không thử trên production | Tài liệu 04 |

## 10. Chuyển đổi dữ liệu

1. **Sửa dữ liệu hiện có:** 97 bản ghi số lưu hành "Đang đăng ký" chuyển theo trạng thái trên VIMDA; sửa 9 bản ghi sai phân loại hoặc loại hình; điền trường chủ sở hữu.
2. **Phân loại sẵn:** người duyệt phân loại toàn bộ mặt hàng đang hoạt động theo ba nhóm ưu tiên: (a) có PO, SO đang mở; (b) phát sinh trong 6 tháng gần nhất; (c) còn lại. Đợt chạy thử 08/12/2026 (219 mặt hàng, 113 số) được dùng lại sau khi người duyệt điền quyết định trong Master list.
3. **Phân loại theo lô:** người duyệt ghi quyết định trên bảng tính, mục tiêu 50 mặt hàng mỗi ngày làm việc [GIẢ ĐỊNH; khoảng 12 ngày làm việc cho 600 mặt hàng]. Kết quả nhập vào ERP bằng công cụ nhập có ghi người duyệt và ngày duyệt.
4. **Tra VIMDA theo lô** cho mặt hàng TBYT đã duyệt; 38 dòng cần NCC làm rõ (Vietmed 24, Á Châu 8, MPV 3, Thiên An 3) gửi bằng Yêu cầu NCC bổ sung.
5. **Ngày chạy:** khi nhóm (a) và (b) đã duyệt xong 100%; chị Anh ấn định ngày cụ thể. Nhóm (c) chưa duyệt thì ở Chưa phân loại.
6. **Tại ngày chạy:** gửi danh sách PO, SO đang mở có mặt hàng chưa duyệt (FR-15); bật kiểm soát.
7. **Ba mặt hàng còn mở** ở tài liệu 02 (giấy in nhiệt máy điện tim, đầu côn pipet, NaCl 0,9%) và các ca phán đoán cũ (MPV Lithium Heparin, AFP, CA72-4) đi qua hàng chờ duyệt như mặt hàng khác.

## 11. Tiêu chí nghiệm thu

Mỗi ca viết dạng Cho trước / Khi / Thì. Dữ liệu dùng 12 hồ sơ VIMDA ở phụ lục tài liệu 04 và 20 mặt hàng mẫu ở tài liệu 02. SRS đạt khi 100% ca đạt trên site `miyano` của máy dev. BA soạn chi tiết từng bước trong `…-UAT`; chị Anh duyệt.

| Mã | FR | Nguồn | Cho trước | Khi | Thì |
|---|---|---|---|---|---|
| TC-01 | FR-01 | BR-01 | Người quản lý sản phẩm tạo mặt hàng "Bơm tiêm 5ml G23", chưa có số | Lưu khi chưa chọn "Là thiết bị y tế?"; rồi chọn "Có" và lưu | Chưa chọn: không lưu được. Chọn "Có": TBYT, chờ NCC bổ sung; cờ mua, bán tắt; có nháp Yêu cầu NCC; không có việc phân loại trong Hàng chờ duyệt |
| TC-02 | FR-01 | QĐ-06 | Mặt hàng Chưa phân loại; mặt hàng đã phân loại | Người quản lý sản phẩm bật Is Purchase Item ở mặt hàng thứ nhất; sửa ô "Là thiết bị y tế?" ở mặt hàng thứ hai | Hệ thống không cho, báo lỗi |
| TC-03 | FR-02 | — | — | — | Đã bỏ cùng FR-02 (23/12/2026) |
| TC-04 | FR-02 | — | — | — | Đã bỏ cùng FR-02 (23/12/2026) |
| TC-05 | FR-03 | BR-05, BR-06 | "Kháng thể đơn dòng ghi RUO", "Cảm biến SpO2 cho monitor Mindray", đều Chưa phân loại, chưa có số | Người duyệt phân loại: mặt hàng thứ nhất Không phải TBYT, nhóm RUO; mặt hàng thứ hai TBYT, nhóm Phụ kiện theo máy chủ, có chọn máy chủ | Mặt hàng thứ nhất: Không phải TBYT, cờ RUO bật. Mặt hàng thứ hai: TBYT, chờ NCC bổ sung, có lưu máy chủ. Mỗi mặt hàng có một bản ghi Kết quả phân loại mới |
| TC-06 | FR-02 | — | — | — | Đã bỏ cùng FR-02 (23/12/2026) |
| TC-07 | FR-03 | BR-03, BR-07 | "Cồn tuyệt đối PA" Chưa phân loại; 5 mặt hàng khác Chưa phân loại, cùng nhóm hàng | Người duyệt chọn Không phải TBYT không ghi lý do; rồi ghi lý do; phân loại cùng lúc 5 mặt hàng còn lại | Thiếu lý do: không lưu được. Có lý do: Không phải TBYT, cờ bật, ghi người duyệt và thời điểm. 5 mặt hàng chuyển trạng thái theo kết luận, mỗi mặt hàng một bản ghi |
| TC-08 | FR-03 | BR-03, BR-04 | "Khẩu trang y tế 4 lớp" người tạo chọn "Không"; "Đầu côn pipet 200µl" người tạo chọn "Chưa rõ" | Người duyệt kết luận TBYT cho mặt hàng thứ nhất; chọn Cần thêm thông tin cho mặt hàng thứ hai | Mặt hàng thứ nhất: TBYT, chờ NCC bổ sung, cờ tắt; lựa chọn "Không" của người tạo vẫn lưu trong lịch sử. Mặt hàng thứ hai: giữ Chưa phân loại, có nháp Yêu cầu NCC kèm câu hỏi |
| TC-09 | FR-04 | BR-09 | — | Nhập "2602598DKLH/HTTB-ĐKKD"; nhập " 260002566/PCBB-HCM " | Báo lỗi thiếu dấu; bỏ khoảng trắng đầu cuối |
| TC-10 | FR-04 | BR-09 | — | Nhập số dạng "…GPNK/…"; nhập "220000596/PCBA-HCM" | Báo lỗi không phải số lưu hành; tự nhận loại A |
| TC-11 | FR-04 | BR-10, QĐ-07 | Mặt hàng đã gắn một số | Gắn thêm số thứ hai | Không cho |
| TC-12 | FR-05 | BR-09, BR-11 | Mặt hàng hàm tháo lắp gắn 260002566/PCBB-HN | Tra VIMDA | Chọn hồ sơ -HN (hàm tháo lắp in 3D), không lấy hồ sơ -HCM (banh vết mổ) |
| TC-13 | FR-05 | BR-11 | Số 2402699ĐKLH/BYT-HTTB (cập nhật lần 2) | Tra VIMDA | Thông tin lấy từ bản mới nhất; tải cả bản trước; loại D lấy từ trang chi tiết |
| TC-14 | FR-05 | BR-12 | Số 2602598ĐKLH/HTTB-ĐKKD (file kết quả là ảnh scan) | Tra VIMDA | Thông tin lấy từ văn bản đề nghị; cờ "Cần đọc file gốc" bật |
| TC-15 | FR-05 | BR-15 | Số dạng …NK/BYT-TB-CT | Tra VIMDA | Chuẩn hóa và tra lại một lần; kết luận Không tìm thấy |
| TC-16 | FR-05 | BR-22 | VIMDA trả trang thiếu bảng kết quả 3 lần liên tiếp | Tra VIMDA | Không có kết luận mới; trạng thái mặt hàng giữ nguyên; số vào lượt đêm sau |
| TC-17 | FR-06 | BR-13 | Mặt hàng bơm tiêm điện model SP-8800, chủ sở hữu AMPALL, số 2602598ĐKLH/HTTB-ĐKKD | Đối chiếu | Khớp |
| TC-18 | FR-06 | BR-14 | Mặt hàng mã ITV05F180, số 2402699ĐKLH/BYT-HTTB (phụ lục ghi 9-ITV05F180/60) | Đối chiếu | Khớp một phần; trường lệch: mã sản phẩm |
| TC-19 | FR-06 | BR-12 | Mặt hàng mã ML-0051, số 260002566/PCBB-HCM, cơ sở sản xuất trên ERP ghi TeDan | Đối chiếu | Trường lệch: cơ sở sản xuất (dòng 17 phụ lục ghi Sunoptic); kết luận không phải Khớp, chờ người duyệt |
| TC-20 | FR-06 | BR-12, BR-13 | Mặt hàng mã 07P6001; mặt hàng mã 07P6099; cùng số 2503740ĐKLH/HTTB-ĐKKD | Đối chiếu | 07P6001: Khớp (có trong phụ lục bộ IVD); 07P6099: Không khớp |
| TC-21 | FR-06 | BR-14 [GIẢ ĐỊNH] | Mặt hàng giấy điện tim khổ 3 cần, số 220000596/PCBA-HCM (hồ sơ không ghi mã) | Đối chiếu | Khớp một phần (tên và chủng loại trùng) |
| TC-22 | FR-07 | BR-18, QĐ-05 | Số loại C 2501300ĐKLH/BYT-HTTB | Lưu hồ sơ | Tệp đặt tên theo mã chứng từ, có SHA-256 và URL; chỉ báo đủ, thiếu theo ma trận loại C; CO, CQ không tính vào chỉ báo |
| TC-23 | FR-07 | BR-30, QĐ-06 | Chứng từ ISO 13485 có ngày hết hạn đã qua | Mở mặt hàng, tra lại | Không cảnh báo; trạng thái mặt hàng không đổi |
| TC-24 | FR-08 | BR-17, BR-19 | Kết luận Khớp ở TC-17; bản ghi số đang "Đang đăng ký" | Người duyệt Đồng ý | Đủ điều kiện; cờ bật; bản ghi số chuyển "Còn hiệu lực" |
| TC-25 | FR-08 | BR-14, BR-19, BR-20 | Kết luận Khớp một phần ở TC-18 | Người duyệt Đồng ý; ở lần thử khác chọn Không đồng ý | Đồng ý: Đủ điều kiện. Không đồng ý: TBYT, chờ NCC bổ sung, có nháp Yêu cầu NCC nêu trường mã sản phẩm |
| TC-26 | FR-08 | C-01 | Xuân nhập số lưu hành; Xuân và chị Thư cùng mở một kết luận | Xuân bấm Đồng ý; chị Thư bấm Đồng ý sau Xuân | Xuân không được duyệt bản ghi mình nhập; chị Thư duyệt, lần bấm sau báo trạng thái đã đổi |
| TC-27 | FR-09 | BR-20, C-02 | Nháp Yêu cầu NCC bổ sung | Gửi thứ Hai 21/12/2026; quá hạn; NCC gửi số mới | Đã gửi, hạn thứ Hai 28/12/2026; 08:00 ngày 29/12 email nhắc; nhập số mới thì yêu cầu Đã phản hồi, mặt hàng TBYT, chờ tra VIMDA |
| TC-28 | FR-10 | BR-08 | Mặt hàng Đủ điều kiện | Sửa mã hãng; sửa giá | Mã hãng: hỏi xác nhận, sau khi lưu chuyển TBYT, chờ tra VIMDA, cờ tắt. Giá: trạng thái không đổi |
| TC-29 | FR-10 | BR-08 | Mặt hàng Không phải TBYT | Sửa nhóm hàng | Chưa phân loại; cờ tắt; vào Hàng chờ duyệt TBYT |
| TC-30 | FR-11 | BR-21 | Số Đủ điều kiện, ngày tra gần nhất 01/11/2026 | Lượt đêm 01/12/2026, VIMDA còn hiệu lực | Số được tra lại; ngày tra gần nhất thành 01/12/2026 |
| TC-31 | FR-11 | BR-21 | Như TC-30; có 1 PO nháp và 1 SO đang mở chứa mặt hàng | Mã hồ sơ có trong Văn bản thu hồi | Tạm ngưng; cờ tắt; email ngay liệt kê PO và SO; có nháp Yêu cầu NCC; PO, SO không bị hủy |
| TC-32 | FR-11 | QĐ-08 | Như TC-30 | Chủ sở hữu số trên VIMDA đổi, mã mặt hàng vẫn trong phụ lục; người duyệt chọn "Vẫn đạt" | Giữ Đủ điều kiện, cờ bật, gắn cờ cần duyệt lại, email gộp; sau "Vẫn đạt" cờ cần duyệt lại gỡ, ghi người duyệt |
| TC-33 | FR-11 | QĐ-08 | Như TC-30 | Mã mặt hàng không còn trong phụ lục | TBYT, chờ NCC bổ sung; cờ tắt; email ngay |
| TC-34 | FR-11, FR-14 | BR-22 | VIMDA lỗi mọi đêm từ 01/12/2026 | Lập PO ngày 01/01/2027 | Trạng thái vẫn Đủ điều kiện; dòng PO hiện cảnh báo vàng (ngày tra gần nhất 01/12/2026, 31 ngày) |
| TC-35 | FR-12 | BR-16, QĐ-04 | Số IVD cấp năm 2021, ngày hết hạn 30/01/2027 | Lượt đêm 31/12/2026; lượt đêm 30/01/2027 | 31/12/2026: email báo còn 30 ngày; 30/01/2027: Tạm ngưng |
| TC-36 | FR-12 | BR-16, BR-17, QĐ-02 | Mặt hàng chưa từng Đủ điều kiện gắn số giấy phép nhập khẩu cũ; mặt hàng khác gắn 2100277ĐKLH/BYT-TB-CT | Tra và duyệt | Mặt hàng thứ nhất: TBYT, chờ NCC bổ sung (không Tạm ngưng). Mặt hàng thứ hai: số theo Nghị định 36/2016 còn hiệu lực, kích hoạt được |
| TC-37 | FR-13 | BR-23, BR-24 | Mặt hàng Tạm ngưng vì hết hiệu lực; lô tồn nhập trước 01/01/2022, hạn dùng 30/06/2027 | Người duyệt bật cờ bán không nhập ngày hết hạn; rồi nhập hạn 30/06/2027 | Không nhập hạn: không lưu được. Có hạn: chọn được vào SO; ngày 01/07/2027 cờ bán tắt |
| TC-38 | FR-13 | QĐ-11 | Mặt hàng Đủ điều kiện có cờ tay bán trong hạn | Tra lại phát hiện thu hồi; ở mặt hàng khác người duyệt tắt cờ tay trước hạn | Tạm ngưng, cờ tay tắt luôn. Tắt trước hạn bắt buộc ghi lý do; có dòng nhật ký |
| TC-39 | FR-14 | BR-25 | Mặt hàng Đủ điều kiện, ngày tra gần nhất 01/11/2026 | Lập PO ngày 01/12/2026; lập PO ngày 02/12/2026 | 01/12: không cảnh báo (30 ngày). 02/12: cảnh báo vàng (31 ngày); submit được |
| TC-40 | FR-14 | QĐ-08, C-05 | Mặt hàng có cờ cần duyệt lại | Lưu rồi submit SO | Cảnh báo vàng; 2 dòng Nhật ký cảnh báo (lưu, submit) |
| TC-41 | FR-14 | QĐ-03 | NCC chưa có bản cam kết | Lập và submit PO có mặt hàng TBYT | Cảnh báo "NCC chưa có bản cam kết"; submit được |
| TC-42 | FR-14, FR-17 | BR-29, C-07 | Mặt hàng loại C không có cờ "Mua bán như hàng hóa thông thường"; mặt hàng loại B có cờ đó; NCC có số CBMB hết hiệu lực | Lập PO cho cả hai | Mặt hàng loại C: cảnh báo CBMB. Mặt hàng loại B: không cảnh báo CBMB |
| TC-43 | FR-14 | BR-25 | Mặt hàng Không phải TBYT, không RUO | Lập SO | Không hiển thị chỉ báo; không ghi nhật ký |
| TC-44 | FR-15 | BR-01, C-09 | Mặt hàng TBYT, chờ NCC bổ sung có Yêu cầu NCC đang mở | Gõ mã vào dòng PO mới | Không thêm được; thông báo theo mục 6.4 có trạng thái, NCC, số yêu cầu, hạn |
| TC-45 | FR-15 | QĐ-09 | PO nháp tạo trước ngày chạy có mặt hàng Chưa phân loại; PO nháp khác tạo trước ngày chạy có mặt hàng Tạm ngưng vì thu hồi | Submit; thêm dòng mới cùng mặt hàng | PO thứ nhất submit được, không thêm được dòng mới. PO thứ hai không submit được dòng mặt hàng thu hồi |
| TC-46 | FR-15 | BR-21 | SO tạo sau ngày chạy; sau đó mặt hàng chuyển Tạm ngưng | Submit SO | Không submit được dòng đó; email T09 có liệt kê SO |
| TC-47 | FR-16 | BR-26 | Mặt hàng "Máy tiệt trùng hơi nước", nhóm Thiết bị | Submit phiếu nhập thiếu số serial | Không submit được |
| TC-48 | FR-16 | BR-27, QĐ-01 | Như TC-47, có serial; model trên phiếu khác model mặt hàng | Chọn "Lệch – chấp nhận" không ghi lý do; rồi ghi lý do | Cảnh báo lệch model; thiếu lý do không submit được; có lý do submit được |
| TC-49 | FR-16 | BR-26, BR-27 | Mặt hàng "Kim luồn tĩnh mạch 22G", nhóm Vật tư tiêu hao; PO yêu cầu CO | Submit phiếu nhập thiếu số lô; rồi đủ lô, hạn dùng nhưng chưa đính CO | Thiếu lô: không submit được. Thiếu CO: cảnh báo, chọn "Thiếu – chấp nhận" kèm lý do thì submit được |
| TC-50 | FR-16 | QĐ-10 | Nhóm hàng thiết bị có mặc định Thiết bị | Tạo mặt hàng trong nhóm | Nhóm kiểm tra nhập hàng = Thiết bị; cờ tài sản cố định không bật; mặt hàng vẫn quản lý tồn kho |
| TC-51 | FR-17 | BR-28 | File Phụ lục Excel 10 cột của NCC, 1 dòng có mã không có trên ERP | Nhập file | Các dòng ghép theo mã sản phẩm; dòng thiếu mã vào danh sách chờ xử lý |
| TC-52 | FR-17 | BR-29 | NCC có số CBMB | Tra lại: số không còn hiệu lực | Email người phụ trách; mặt hàng của NCC không đổi trạng thái |
| TC-53 | FR-18 | C-03 | Nhóm hàng chưa có người phụ trách; nhóm khác có người dự phòng | Mặt hàng mỗi nhóm chuyển Tạm ngưng | Email nhóm thứ nhất gửi Xuân; nhóm thứ hai gửi người chính, người dự phòng nhận bản sao |
| TC-54 | FR-19 | C-03 | Trong một lượt tra, cùng nhóm hàng: 1 mặt hàng Tạm ngưng, 3 mặt hàng gắn cờ cần duyệt lại | Lượt tra xong | 1 email ngay cho mặt hàng Tạm ngưng; 1 email gộp cho 3 mặt hàng |
| TC-55 | FR-19 | C-08 | Mặt hàng chờ phân loại quá 2 ngày làm việc | 08:00 ngày làm việc kế tiếp | Email nhắc người duyệt |
| TC-56 | FR-20 | BR-05, QĐ-12 | Mặt hàng có cờ RUO | Lập SO, in Phiếu giao hàng và Hóa đơn | SO có cảnh báo RUO; hai mẫu in có dòng "Chỉ dùng cho nghiên cứu (RUO)" |
| TC-57 | FR-21 | BR-31, C-06 | Mặt hàng Đủ điều kiện có 2 lần tra; SO có 3 mặt hàng TBYT | Xuất theo mặt hàng; xuất theo SO | ZIP có PDF tóm tắt và tệp gốc, mã băm tính lại khớp danh sách; ZIP theo SO gộp 3 hồ sơ và số CBMB của Miyano |
| TC-58 | FR-22 | BRD mục 7 | Có mặt hàng ngày tra gần nhất 31 ngày và 30 ngày | Mở báo cáo, lọc quá 30 ngày | Chỉ có mặt hàng 31 ngày |
| TC-59 | FR-23 | BR-31 | Tài khoản quản trị hệ thống | Sửa hoặc xóa một Kết quả tra VIMDA qua giao diện; đổi trạng thái một mặt hàng | Không sửa, không xóa được; lịch sử trạng thái có dòng mới với mã chuyển |
| TC-60 | FR-02 | — | — | — | Đã bỏ cùng FR-02 (23/12/2026) |
| TC-61 | FR-05 | Tài liệu 04 | 12 hồ sơ VIMDA ở phụ lục tài liệu 04 | Tra lần lượt | Cả 12: Còn hiệu lực, không có trong Văn bản thu hồi; vị trí phụ lục và loại A/B/C/D đúng như bảng phụ lục |
| TC-62 | FR-01, FR-03 | BR-03; quyết định 23/12/2026 | "Giấy in A4" do người quản lý sản phẩm tạo, chọn "Không"; một Item Manager không có tên trong ô "Người duyệt TBYT" | Lưu; Item Manager đó thử xác nhận; người duyệt xác nhận; ở mặt hàng khác, người duyệt tự tạo và chọn "Không" có ghi lý do | Sau khi lưu: Chưa phân loại, cờ tắt, có trong Hàng chờ duyệt. Item Manager không có tên: không xác nhận được. Người duyệt xác nhận: Không phải TBYT, cờ bật. Mặt hàng người duyệt tự tạo: Không phải TBYT ngay |
| TC-63 | FR-01 | Quyết định 23/12/2026 | File nhập mặt hàng thiếu ô "Là thiết bị y tế?" | Nhập file; sau đó người quản lý sản phẩm đổi sang "Có", mặt hàng đã có số | Sau khi nhập: "Chưa rõ", Chưa phân loại, cờ tắt. Sau khi đổi: TBYT, chờ tra VIMDA |
| TC-64 | FR-03 | Quyết định 23/12/2026 | Mặt hàng người tạo chọn nhầm "Có", đang TBYT, chờ NCC bổ sung | Người duyệt mở lại phân loại không ghi lý do; rồi ghi lý do; kết luận Không phải TBYT | Thiếu lý do: không cho. Có lý do: Chưa phân loại (T16), rồi Không phải TBYT |
| TC-65 | FR-10 | Quyết định 23/12/2026 | Mặt hàng TBYT, chờ tra VIMDA có kết luận chờ duyệt; mặt hàng TBYT, chờ NCC bổ sung chưa có số | Sửa tên cả hai; người duyệt mở kết luận cũ của mặt hàng thứ nhất | Kết luận cũ đã hủy, không duyệt được. Mặt hàng thứ hai giữ TBYT, chờ NCC bổ sung |
| TC-66 | FR-11, FR-08 | Quyết định 23/12/2026 | Mặt hàng Đủ điều kiện có cờ cần duyệt lại; mặt hàng Tạm ngưng | Người duyệt chọn "Không đạt"; người duyệt yêu cầu tra lại số cũ | Thứ nhất: TBYT, chờ NCC bổ sung (T15), cờ tắt. Thứ hai: TBYT, chờ tra VIMDA (T17), cờ vẫn tắt |
| TC-67 | FR-15 | Quyết định 23/12/2026 | Mặt hàng chưa duyệt; PO đã duyệt trước đó cho mặt hàng này; mặt hàng khai "không dùng để bán" | Lập báo giá; nhập kho theo PO; lập phiếu giao cho mặt hàng thứ hai | Báo giá lưu được, có nhãn trạng thái. Phiếu nhập duyệt được. Phiếu giao mặt hàng thứ hai bị ERPNext chặn |
| TC-68 | FR-15 | Quyết định 23/12/2026 | PO tạo từ ngày chạy, đã duyệt | Dùng "Update Items" thêm mặt hàng đang tắt | Không thêm được, thông báo theo mục 6.4 |
| TC-69 | T02 | Quyết định 23/12/2026 | Văn phòng phẩm khai chỉ mua, người tạo chọn "Không" | Người duyệt xác nhận | Cờ mua bật, cờ bán vẫn tắt |

## 12. Ma trận truy vết

| Nguồn | FR | Ca kiểm thử |
|---|---|---|
| BR-01 | FR-01, FR-15 | TC-01, TC-44, TC-45, TC-62, TC-63 |
| BR-02 | Không còn áp dụng (bỏ FR-02, xem mục 13) | — |
| BR-03 | FR-03, mục 2.2 | TC-07, TC-08, TC-26, TC-62 |
| BR-04 | FR-03 | TC-08 |
| BR-05 | FR-03, FR-20 | TC-05, TC-56 |
| BR-06 | FR-03, FR-04 | TC-05 |
| BR-07 | FR-03 | TC-07 |
| BR-08 | FR-10 | TC-28, TC-29 |
| BR-09 | FR-04 | TC-09, TC-10, TC-12 |
| BR-10 | FR-04 | TC-11 |
| BR-11 | FR-05 | TC-12, TC-13, TC-61 |
| BR-12 | FR-05, FR-06 | TC-14, TC-19, TC-20 |
| BR-13 | FR-06 | TC-17, TC-20 |
| BR-14 | FR-06, FR-08 | TC-18, TC-21, TC-25 |
| BR-15 | FR-05 | TC-15 |
| BR-16 | FR-12 | TC-35, TC-36 |
| BR-17 | FR-08, FR-12 | TC-24, TC-36 |
| BR-18 | FR-07 | TC-22 |
| BR-19 | FR-08 | TC-24, TC-25 |
| BR-20 | FR-08, FR-09 | TC-25, TC-27 |
| BR-21 | FR-11, FR-15 | TC-30, TC-31, TC-46 |
| BR-22 | FR-05, FR-11 | TC-16, TC-34 |
| BR-23 | FR-13 | TC-37 |
| BR-24 | FR-13, FR-23 | TC-37, TC-38 |
| BR-25 | FR-14 | TC-39 đến TC-43 |
| BR-26 | FR-16 | TC-47, TC-49, TC-50 |
| BR-27 | FR-16 | TC-48, TC-49 |
| BR-28 | FR-17 | TC-51 |
| BR-29 | FR-17 | TC-42, TC-52 |
| BR-30 | FR-07 | TC-23 |
| BR-31 | FR-21, FR-23 | TC-57, TC-59 |
| QĐ-01 | FR-16 | TC-48 |
| QĐ-02 | FR-08, FR-12 | TC-36 |
| QĐ-03 | FR-08, FR-14 | TC-41 |
| QĐ-04 | FR-12 | TC-35 |
| QĐ-05 | FR-07 | TC-22 |
| QĐ-06 | FR-01, FR-07, mục 5.1 | TC-02, TC-23 |
| QĐ-07 | FR-04 | TC-11 |
| QĐ-08 | FR-11 | TC-32, TC-33, TC-40 |
| QĐ-09 | FR-15 | TC-45 |
| QĐ-10 | FR-16 | TC-50 |
| QĐ-11 | FR-13 | TC-38 |
| QĐ-12 | FR-20 | TC-56 |

## 13. Khác biệt so với BRD V0.1 và tài liệu gốc

BRD V0.1 và tài liệu 01, 02, 04, file Excel cần cập nhật theo các điểm dưới đây.

| Chỗ | Trước | Trong SRS này | Theo |
|---|---|---|---|
| BR-10, YC-02 | Một mặt hàng gắn một hoặc nhiều số | Đúng một số | QĐ-07 |
| BR-16, bảng trạng thái tài liệu 04 | Số dạng cũ: Chờ NCC bổ sung hoặc Tạm ngưng | Chưa từng Đủ điều kiện: Chờ NCC bổ sung; đang Đủ điều kiện: Tạm ngưng | QĐ-02 |
| Lớp 1 tài liệu 01 | Bản cam kết là một phần điều kiện đạt | Không là điều kiện kích hoạt; cảnh báo trên PO | QĐ-03 |
| YC-09, Việc 5 tài liệu 04 | Danh sách số có thời hạn và email trước hạn khác nhau | Ba loại số; email trước 30 ngày | QĐ-04 |
| BR-18, Ma trận chứng từ | CO, CQ bắt buộc | CO, CQ "Bổ sung", xét ở Phiếu nhập | QĐ-05 |
| Sheet "Trường dữ liệu" | Tình trạng hồ sơ 6 trạng thái cũ; ô Là TBYT sửa tay | Theo mục 5.1 | QĐ-06 |
| BR-21, Việc 5 | Thông tin VIMDA thay đổi thì về chờ tra, tắt mua bán | Cờ cần duyệt lại, giữ mua bán; chỉ tắt khi mã, model không còn trong phụ lục | QĐ-08 |
| BR-25, YC-07 | Không chặn lưu hay submit PO, SO | Như cũ cho cảnh báo; riêng đơn có mặt hàng bị tắt theo FR-15 | QĐ-09 |
| BR-26, tài liệu 02, 04 | Nhóm "TBYT là tài sản cố định", theo cờ tài sản cố định | Nhóm "Thiết bị" theo trường Nhóm kiểm tra nhập hàng | QĐ-10 |
| BR-23, BR-24 | Cờ tay không có hạn, chưa có quy tắc ưu tiên | Có hạn; thắng tác vụ tự động trừ khi thu hồi | QĐ-11, C-01 |
| BR-05 | Cờ RUO chưa có tác dụng | Cảnh báo SO, in trên Phiếu giao hàng, Hóa đơn | QĐ-12 |
| BR-27, tài liệu 04 bước 7 | "Chờ duyệt" hoặc "người phụ trách quyết định" | Trường Kết quả kiểm tra chứng từ, bắt buộc lý do | QĐ-01 |
| BR-02, tài liệu 02, C-08 | Claude đề xuất phân loại, người duyệt duyệt đề xuất | Người tạo chọn Có / Không / Chưa rõ khi tạo; người duyệt xác nhận "Không", phân loại "Chưa rõ"; bỏ FR-02; hệ thống không gọi Claude API | Quyết định ngày 23/12/2026 |
| BR-01 | Mọi mặt hàng mới ở Chưa phân loại | Chọn "Có" thì vào thẳng nhánh TBYT; "Không", "Chưa rõ" ở Chưa phân loại | Quyết định ngày 23/12/2026 |
| C-01, mục 2.2 | Chưa nêu vai trò trên ERP | Dùng vai trò có sẵn, không tạo mới; người duyệt là Item Manager có tên trong cài đặt | Quyết định ngày 23/12/2026 |
| BR-08, BR-21, FR-06, FR-15 | Chưa rõ hoặc mâu thuẫn ở 14 điểm và 3 câu nghiệp vụ | Theo báo cáo phương án ngày 23/12/2026, mục 5 và 6 | Quyết định ngày 23/12/2026 |
| Mới | — | Cờ "Mua bán như hàng hóa thông thường" trên mặt hàng | C-07 |

## 14. Giả định và việc còn mở

| # | Nội dung | Loại | Người xử lý |
|---|---|---|---|
| 1 | Hiếu thử trên site `miyano` của máy dev hành vi ERPNext khi tắt cờ mua, bán của mặt hàng đang có trong đơn nháp, và cách tùy biến FR-15 điểm 2. Chưa xác nhận thì chưa làm FR-15 | Việc mở | Hiếu |
| 2 | Pháp chế xác nhận Điều 38, 40 đến 42, 48, 76, bảng trường hợp ở FR-13 và mẫu bản cam kết | Việc mở | Pháp chế |
| 3 | Script chạy trên máy chủ SupplyCore | Giả định | Hiếu |
| 4 | "Quá 30 ngày" là lớn hơn 30 ngày lịch | Giả định | Chị Anh |
| 5 | Khớp một phần khi hồ sơ không ghi mã nhưng tên và chủng loại trùng (quyết định 08/12/2026) | Giả định | Chị Anh |
| 6 | Cờ tay tối đa 12 tháng, gia hạn được | Giả định | Chị Anh |
| 7 | Thời hạn duyệt 2 ngày làm việc; hạn phản hồi NCC 5 ngày làm việc | Giả định | Chị Anh |
| 8 | Tải VIMDA tối đa 1 yêu cầu mỗi 2 giây; tra lại xong trước 06:00 | Giả định | Hiếu |
| 9 | Lưu trữ tối thiểu 10 năm | Giả định | Pháp chế |
| 10 | Phân loại, duyệt chuyển đổi 50 mặt hàng mỗi ngày làm việc. Con số này ước khi còn có đề xuất sẵn của Claude, cần xác nhận lại | Giả định | Xuân |
| 11 | Cho phân loại nhiều mặt hàng cùng lúc (FR-03 điểm 7) | Giả định | Chị Anh |
| 12 | Mã tài liệu chính thức `ERP-<MOD>-<NNN>-SRS` | Việc mở | Xuân |
| 13 | Người tạo đổi được lựa chọn khi mặt hàng còn Chưa phân loại (FR-01 điểm 3); System Manager sửa ô "Người duyệt TBYT" (mục 2.2) | Giả định | Chị Anh |
| 14 | Kiểm tra ba người duyệt đã có vai trò Item Manager trên production | Việc mở | Hiếu |

## 15. Lịch sử thay đổi

| Ngày | Phiên bản | Thay đổi | Người xác nhận |
|---|---|---|---|
| 21/12/2026 | V0.1 | Bản nháp đầu, dựng từ BRD V0.1, QĐ-01 đến QĐ-12, C-01 đến C-12 | |
| 23/12/2026 | V0.1 (sửa) | Người duyệt tự phân loại mặt hàng, Claude không đề xuất: bỏ FR-02, TC-03, TC-04, TC-06, TC-60; viết lại FR-03, TC-05, TC-07, TC-08; sửa theo ở mục 1.2, 2, 3, FR-01, FR-10, FR-19, 5, 6.1, 8, 9, 10, 12 đến 14 | |
| 23/12/2026 | V0.1 (sửa lần 2) | Ô bắt buộc "Là thiết bị y tế?" khi tạo mặt hàng; dùng vai trò có sẵn: sửa mục 1.2, 2.1, 2.2, 3, FR-01, FR-03, 5, 6.1, TC-01, TC-02, TC-08, mục 12 đến 14; thêm TC-62, TC-63 | |
| 23/12/2026 | V0.1 (sửa lần 3) | Đưa vào 3 câu nghiệp vụ và 14 điểm đã duyệt: thêm T15 đến T17, giá trị đã khai của cờ mua bán; sửa FR-03, 06, 10, 11, 15, 16, 23, mục 5; thêm TC-64 đến TC-69; đổi site thử sang `miyano` | |
