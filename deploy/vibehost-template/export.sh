#!/usr/bin/env bash
# Xuất bản TEMPLATE Vibe Host của GenSeo AI thành một thư mục sạch (Phase 7).
#
#   deploy/vibehost-template/export.sh <thư-mục-đích> [ref=HEAD]
#
# - Chỉ lấy tệp ĐÃ COMMIT (git archive) theo DANH SÁCH CHO PHÉP — không bao giờ kéo theo
#   lịch sử git, .env, CSDL, khoá, script nội bộ, tài liệu nội bộ.
# - Đặt Dockerfile/.env.example/template.json vào gốc như Vibe Host đọc.
# - Quét bí mật trên kết quả; thấy là DỪNG (exit 2), không để lại thư mục lỗi.
# Sau đó người dùng tự `git init && git add -A && git commit && git push` lên repo template
# (agent không push ra GitHub).
set -euo pipefail

OUT="${1:?Cách dùng: export.sh <thư-mục-đích> [ref]}"
REF="${2:-HEAD}"
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

if [ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then
  echo "Thư mục đích $OUT đã có nội dung — chọn thư mục trống" >&2; exit 1
fi
mkdir -p "$OUT"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Danh sách CHO PHÉP (đường dẫn trong repo)
ALLOW=(
  backend/app
  backend/templates
  backend/requirements.txt
  backend/constraints.txt
  frontend/src
  frontend/public
  frontend/package.json
  frontend/package-lock.json
  frontend/next.config.ts
  frontend/tsconfig.json
  frontend/postcss.config.mjs
  frontend/eslint.config.mjs
  frontend/.gitignore
  deploy/vibehost-template/start.sh
)
git archive --format=tar "$REF" -- "${ALLOW[@]}" | tar -x -C "$TMP"

# Tệp đặt ở gốc theo cách Vibe Host đọc
git show "$REF:deploy/vibehost-template/Dockerfile"      > "$TMP/Dockerfile"
git show "$REF:deploy/vibehost-template/env.example"     > "$TMP/.env.example"
git show "$REF:deploy/vibehost-template/template.json"   > "$TMP/template.json"
mkdir -p "$TMP/docs"
git show "$REF:docs/TEMPLATE-CAI-DAT.md"                 > "$TMP/docs/TEMPLATE-CAI-DAT.md"
git show "$REF:docs/TEMPLATE-CAI-DAT.md"                 > "$TMP/README.md"
cat > "$TMP/.gitignore" <<'GI'
.env
*.db
*.sqlite*
keys/
backend/data/
node_modules/
.next/
__pycache__/
*.pyc
GI
cat > "$TMP/.dockerignore" <<'DI'
**/node_modules
**/.next
**/__pycache__
**/*.pyc
.git
DI

# Quét bí mật trên đúng nội dung sẽ xuất
PATTERNS='AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"private_key"[[:space:]]*:|ghp_[A-Za-z0-9]{30,}|glpat-[A-Za-z0-9_-]{15,}|xox[bp]-[A-Za-z0-9-]{20,}|postgres(ql)?://[^:@/[:space:]]+:[^@/[:space:]$]{6,}@'
# Bỏ các ví dụ giữ chỗ trong chú thích/tài liệu (user:password@, ${VAR}, <...>)
PLACEHOLDER=':(password|pass|PASSWORD|secret|xxx+|\$\{[A-Z_]+\}|<[^>]+>)@'
if /bin/grep -rIEn "$PATTERNS" "$TMP" --exclude-dir=node_modules 2>/dev/null \
     | /bin/grep -vE "$PLACEHOLDER" > "$TMP.secrets"; then
  echo "DỪNG: phát hiện chuỗi giống bí mật trong bản xuất:" >&2
  cut -c1-200 "$TMP.secrets" >&2
  rm -f "$TMP.secrets"
  exit 2
fi
rm -f "$TMP.secrets"
for bad in .env backend/.env frontend/.env.local; do
  if [ -e "$TMP/$bad" ]; then echo "DỪNG: có $bad trong bản xuất" >&2; exit 2; fi
done
if find "$TMP" \( -name '*.db' -o -name '*.sqlite*' -o -name '*.pem' -o -name '*.key' -o -name '*.bak*' -o -name '*.pptx' \) | grep -q .; then
  echo "DỪNG: có tệp CSDL/khoá/backup/pptx trong bản xuất" >&2; exit 2
fi

cp -a "$TMP/." "$OUT/"
SHA="$(git rev-parse --short "$REF")"
echo "Đã xuất template GenSeo AI từ $SHA vào $OUT ($(find "$OUT" -type f | wc -l) tệp)."
echo "Bước tiếp (người dùng tự chạy):"
echo "  cd $OUT && git init -b main && git add -A && git commit -m \"GenSeo AI template $SHA\""
echo "  git remote add origin <repo template> && git push -u origin main"
