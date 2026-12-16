#!/usr/bin/env bash
# Синхронизировать свежий экспорт Obsidian в репозиторий сайта и задеплоить.
set -euo pipefail

SRC="${HOME}/Documents/intensiv-export"
DST="${HOME}/Documents/intensiv"

if [ ! -f "${SRC}/index.html" ]; then
  echo "Нет свежего экспорта: ${SRC}/index.html не найден." >&2
  echo "Сначала в Obsidian: Ctrl+P → «Webpage HTML Export: Export using previous settings»." >&2
  exit 1
fi

rsync -a --delete \
  --exclude='.git/' \
  --exclude='.gitignore' \
  --exclude='README.md' \
  --exclude='publish.sh' \
  "${SRC}/" "${DST}/"

cd "${DST}"
git add -A
if git diff --cached --quiet; then
  echo "Изменений нет — деплой не нужен."
  exit 0
fi
git commit -m "publish: $(date '+%Y-%m-%d %H:%M')"
git push origin main
echo "Готово: https://murcklack.github.io/intensiv/"
