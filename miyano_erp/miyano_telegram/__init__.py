# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dữ liệu của bot Telegram Miyano: cấu hình, nhật ký hỏi đáp, tài liệu khách gửi qua nhóm.

Trước đây các DocType này tạo trên giao diện site `miyano` (module Integrations, custom).
Ở đây chúng thành DocType chuẩn của miyano_erp; tên DocType và tên field giữ nguyên nên
bảng và dữ liệu cũ dùng tiếp. Phần xử lý của bot không nằm trong ERP: bot chạy ngoài và
đọc/ghi các DocType này qua REST API.
"""
