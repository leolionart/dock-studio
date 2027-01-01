#!/bin/bash
# In mục của một phiên bản trong CHANGELOG.md, kèm hướng dẫn cài lần đầu. Báo lỗi nếu chưa có mục đó.
set -euo pipefail
cd "$(dirname "$0")/.."

notes="$(awk -v t="## $1" '/^## / {on = ($0 == t || index($0, t " ") == 1); next} on' CHANGELOG.md | sed '/./,$!d')"
[[ -n "$notes" ]] || { echo "CHANGELOG.md chưa có mục ## $1" >&2; exit 1; }
cat <<TEXT
$notes

## Cài đặt

Đang dùng bản cũ thì app tự báo hoặc tự cập nhật. Cài lần đầu:

1. Tải \`Dock-Studio-$1.zip\`, mở ra, kéo **Dock Studio** vào Applications.
2. Mở app. macOS sẽ chặn vì app chưa được Apple xác nhận.
3. Vào **System Settings > Privacy & Security**, bấm **Open Anyway**.

Mac chip Apple từ macOS 14, chip Intel từ macOS 12.3.
TEXT
