#!/usr/bin/env bash
# Cập nhật miyano_erp trên máy chủ: lấy code, cài thư viện còn thiếu, migrate, build, khởi động lại.
#
#   cd ~/frappe-bench && bash apps/miyano_erp/scripts/cap_nhat.sh [site]
#
# `git pull` rồi `bench migrate` KHÔNG cài gói Python mới của app; tệp này có bước đó. Bước nào hỏng thì
# dừng ngay và nói rõ bước nào. Chạy lại từ đầu được. Không dùng `bench update`.
set -Eeuo pipefail

APP=miyano_erp
SITE=${1:-miyano}

# Cả khối nằm trong ngoặc: bash đọc hết tệp trước khi chạy, nên `git pull` thay tệp này giữa chừng không sao.
{
	BUOC="chuẩn bị"
	trap 'echo "✗ DỪNG ở bước: $BUOC. Các bước sau chưa chạy." >&2' ERR
	buoc() {
		BUOC=$1
		echo
		echo "== $BUOC"
	}

	BENCH=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)
	cd "$BENCH"
	if [ ! -d "sites/$SITE" ] || [ ! -d "apps/$APP/.git" ]; then
		echo "✗ Không thấy sites/$SITE hoặc apps/$APP trong $BENCH" >&2
		exit 1
	fi
	if [ -n "$(git -C "apps/$APP" status --porcelain --untracked-files=no)" ]; then
		echo "✗ apps/$APP có tệp sửa dở, chưa commit. Xử lý xong rồi chạy lại." >&2
		exit 1
	fi

	buoc "Sao lưu DB của site $SITE"
	bench --site "$SITE" backup

	buoc "Lấy code mới của $APP"
	git -C "apps/$APP" pull --ff-only
	git -C "apps/$APP" log -1 --format='%h %s'

	buoc "Cài thư viện Python của $APP"
	bench setup requirements --python "$APP"

	buoc "Kiểm tra thư viện đọc tệp scan"
	env/bin/python -c "import pypdfium2, tesserocr; print('Đủ thư viện')"

	buoc "Migrate site $SITE"
	bench --site "$SITE" migrate

	buoc "Build giao diện"
	bench build --app "$APP"
	bench --site "$SITE" clear-cache

	buoc "Khởi động lại web và worker (có thể hỏi mật khẩu sudo)"
	sudo supervisorctl restart all

	echo
	echo "✓ Cập nhật xong."
	exit 0
}
