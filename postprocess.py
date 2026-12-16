#!/usr/bin/env python3
"""Привести экспорт Webpage HTML Export в вид, пригодный для GitHub Pages.

Что делает:
1. Находит главную страницу (MOC в корне экспорта) и переименовывает её в index.html,
   попутно переписывая все ссылки и служебные json.
2. Делает тёмную тему темой по умолчанию.
3. Добавляет небольшие правки оформления (скрыть дублирующий inline-заголовок,
   аккуратно показать светлые картинки на тёмном фоне).

Скрипт идемпотентен: повторный запуск на уже обработанном экспорте ничего не ломает.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
META = ROOT / "site-lib" / "metadata.json"

LIGHT_THEME_RE = re.compile(
    r'localStorage\.getItem\("theme"\)\s*\|\|\s*\(?\s*window\.matchMedia\("\(prefers-color-scheme: dark\)"\)\.matches\s*\?\s*"dark"\s*:\s*"light"\s*\)?'
)

LANDING_HINTS = ("интенсива", "index", "readme", "главн", "moc", "оглавлен")


def fail(msg: str) -> None:
    print(f"postprocess: {msg}", file=sys.stderr)
    sys.exit(1)


def load_meta() -> dict:
    if not META.exists():
        fail(f"не найден {META} — сначала выполните экспорт из Obsidian")
    return json.loads(META.read_text(encoding="utf-8"))


def find_landing(meta: dict) -> str:
    """HTML в корне экспорта, который должен стать index.html."""
    root = (meta.get("exportRoot") or "").strip("/")
    targets = meta.get("sourceToTarget") or {}
    candidates: list[tuple[str, str]] = []

    for source, target in targets.items():
        if not isinstance(target, str) or not target.endswith(".html"):
            continue
        if root and not source.startswith(root + "/"):
            continue
        rest = source[len(root) + 1 :] if root else source
        if "/" in rest:
            continue
        candidates.append((source, target))

    if not candidates:
        fail("в корне экспорта не найдено ни одной заметки для главной страницы")

    def score(item: tuple[str, str]) -> tuple[int, int]:
        source, _ = item
        stem = Path(source).stem.lower()
        hint = 1 if any(word in stem for word in LANDING_HINTS) else 0
        return (hint, len(stem))

    candidates.sort(key=score, reverse=True)
    return candidates[0][1]


def rewrite_references(old: str, new: str) -> int:
    changed = 0
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in (".html", ".json"):
            continue
        text = path.read_text(encoding="utf-8")
        if old not in text:
            continue
        path.write_text(text.replace(old, new), encoding="utf-8")
        changed += 1
    return changed


def make_landing_index() -> None:
    meta = load_meta()
    landing = find_landing(meta)
    index = ROOT / "index.html"

    if landing == "index.html":
        print("postprocess: главная уже index.html")
        return

    source = ROOT / landing
    if not source.exists():
        fail(f"главная страница {landing} не найдена в экспорте")

    index.write_bytes(source.read_bytes())
    source.unlink()
    touched = rewrite_references(landing, "index.html")
    print(f"postprocess: {landing} → index.html, ссылки обновлены в {touched} файлах")


def force_dark_theme() -> None:
    touched = 0
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        new_text, count = LIGHT_THEME_RE.subn(
            'localStorage.getItem("theme")||"dark"', text
        )
        if count:
            path.write_text(new_text, encoding="utf-8")
            touched += 1
    print(f"postprocess: тёмная тема по умолчанию на {touched} страницах")


SITE_TWEAKS_MARKER = 'id="site-tweaks"'
SITE_TWEAKS = """<style id="site-tweaks">
/* В заметках уже есть свой H1 — имя файла сверху не нужно. */
.inline-title { display: none !important; }
/* Скриншоты и блок-схемы светлые: на тёмной теме даём им аккуратную подложку. */
body.theme-dark .markdown-preview-view img,
body.theme-dark .internal-embed img { background: #fff; border-radius: 8px; padding: 6px; }
body img { border-radius: 6px; }
</style></head>"""


def inject_site_tweaks() -> None:
    touched = 0
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        if SITE_TWEAKS_MARKER in text:
            continue
        if "</head>" not in text:
            continue
        path.write_text(text.replace("</head>", SITE_TWEAKS, 1), encoding="utf-8")
        touched += 1
    print(f"postprocess: правки оформления добавлены в {touched} файлов")


LINK_PREFIX_RE = re.compile(
    r'(<a [^>]*data-href="\d+ Лекция[^"]*"[^>]*>)\d+ Лекция - +'
)

DANGLING_INCLUDE_RE = re.compile(
    r'<div class="parsed-feature-container" style="display: contents;">\s*'
    r'<link itemprop="include" href="site-lib/html/[^"]+">\s*</div>'
)


def strip_dangling_includes() -> None:
    """Убрать ссылки на служебные include-файлы, которых нет в экспорте."""
    touched = 0
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        new_text, count = DANGLING_INCLUDE_RE.subn("", text)
        if count:
            path.write_text(new_text, encoding="utf-8")
            touched += 1
    print(f"postprocess: удалено пустых include-ссылок в {touched} файлах")


def tidy_index_links() -> None:
    """В оглавлении показывать название лекции без служебного «N Лекция - »."""
    index = ROOT / "index.html"
    if not index.exists():
        return
    text = index.read_text(encoding="utf-8")
    new_text, count = LINK_PREFIX_RE.subn(r"\1", text)
    if count:
        index.write_text(new_text, encoding="utf-8")
    print(f"postprocess: очищено подписей ссылок в оглавлении: {count}")


def main() -> None:
    make_landing_index()
    force_dark_theme()
    inject_site_tweaks()
    tidy_index_links()
    strip_dangling_includes()


if __name__ == "__main__":
    main()
