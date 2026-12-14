## Tóm tắt


## Kiểm tra


## Checklist
<!-- Xoá dòng không áp dụng. Chi tiết: docs/QUY_TAC_CAI_DAT_VA_MIGRATE.md -->
- [ ] Sửa lỗi cài đặt hoặc migrate: có test dựng lại đúng trạng thái DB gây lỗi, không chỉ chạy trên site trắng
- [ ] Thêm, chuyển, đổi tên module hoặc đổi hook cài đặt: đã diễn tập trên bản sao production, chạy `bench --site <site> execute miyano_erp.module_defs.bao_cao` trước và sau
- [ ] Việc patch làm mà site cần ngay lúc `install-app` cũng có trong `before_install` / `after_install`
- [ ] PR revert: ghi lý do, và commit bị gỡ đang chặn lỗi gì
