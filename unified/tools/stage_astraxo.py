#!/usr/bin/env python3
"""Stage the GPL code-only Astra XO runtime as an isolated MAZEN module.

Usage: python stage_astraxo.py <astra-source-checkout> <garagemobile-package>
The source checkout is pinned; only Python/HTML/JS/CSS code is copied. Restricted
XENO lists, artwork, models, game data, and user state are deliberately omitted.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

EXPECTED = "01a2ed4b5da058c9742484ed80f3dc7085436176"
PREFIX = "garagemobile.astraxo_engine"
SOURCE = Path(sys.argv[1]).resolve()
PACKAGE = Path(sys.argv[2]).resolve()
DEST = PACKAGE / "astraxo_engine"

actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE, text=True).strip()
if actual != EXPECTED:
    raise SystemExit(f"Unexpected Astra source version: {actual}; expected {EXPECTED}")
if not (SOURCE / "LICENSE").is_file() or not (SOURCE / "NOTICE.md").is_file():
    raise SystemExit("Pinned Astra source is missing its license notices")

if DEST.exists():
    shutil.rmtree(DEST)
for tree in ("engine", "vendor", "ui"):
    (DEST / tree).mkdir(parents=True, exist_ok=True)
(PACKAGE / "__init__.py").touch(exist_ok=True)
(DEST / "__init__.py").write_text(
    "# Modified, unofficial MAZEN editor module; see LICENSE, NOTICE.md and SOURCE.md.\n",
    encoding="utf-8",
)

# Modules only. No test suites, code generators, downloaded game data, or cache files.
for tree in ("engine", "vendor"):
    source_tree = SOURCE / tree
    if not source_tree.is_dir():
        continue
    for src in source_tree.rglob("*.py"):
        rel = src.relative_to(source_tree)
        if "__pycache__" in rel.parts or any(p.lower().startswith("test") for p in rel.parts):
            continue
        if tree == "engine" and ("tools" in rel.parts or "testdata" in rel.parts):
            continue
        out = DEST / tree / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)

# The following UI originated from XENO Custom Build under permission, not GPL;
# omitting it also removes the ready-made XENO looks list and NPC/part-wear pages.
def excluded_ui(path: Path) -> bool:
    name = path.name.lower()
    return (
        name == "look-builder-data.js"
        or name == "part-wear.js"
        or name.startswith("npc-")
        or any(part.lower() == "fonts" for part in path.parts)
        or path.suffix.lower() not in {".html", ".js", ".css"}
    )

ui_source = SOURCE / "ui"
for src in ui_source.rglob("*"):
    if not src.is_file() or excluded_ui(src):
        continue
    rel = src.relative_to(ui_source)
    out = DEST / "ui" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out)

# Remove every UI entry-page reference to a file that was not copied. In
# particular this drops permission-only scripts/styles and all external assets.
index = DEST / "ui" / "index.html"
if index.exists():
    html = index.read_text(encoding="utf-8")
    ui_root = (DEST / "ui").resolve()

    def available_local_asset(value: str) -> bool:
        parsed = urlsplit(value.strip())
        if parsed.scheme or parsed.netloc or not parsed.path:
            return False
        candidate = (ui_root / unquote(parsed.path).lstrip("/")).resolve()
        return candidate.is_relative_to(ui_root) and candidate.is_file()

    def keep_asset_tag(match: re.Match[str]) -> str:
        tag = match.group(0)
        attr = re.search(r"\b(?:src|href)\s*=\s*([\"'])(.*?)\1", tag, flags=re.I | re.S)
        return tag if attr and available_local_asset(attr.group(2)) else ""

    html = re.sub(r"<script\b(?=[^>]*\bsrc\s*=)[^>]*>.*?</script\s*>", keep_asset_tag, html, flags=re.I | re.S)
    html = re.sub(r"<link\b(?=[^>]*\bhref\s*=)[^>]*>", keep_asset_tag, html, flags=re.I | re.S)
    html = re.sub(r"<title\b[^>]*>.*?</title\s*>", "<title>MAZEN · Save Editor</title>", html, flags=re.I | re.S)
    index.write_text(html, encoding="utf-8")

# CSS can reference images and fonts without appearing in index.html. Retain
# only same-bundle local assets; the approved integration excludes art/fonts.
ui_root = (DEST / "ui").resolve()
def css_asset_available(value: str, stylesheet: Path) -> bool:
    parsed = urlsplit(value.strip())
    if parsed.scheme in ("data",) or value.strip().startswith("#"):
        return True
    if parsed.scheme or parsed.netloc or not parsed.path:
        return False
    candidate = (stylesheet.parent / unquote(parsed.path)).resolve()
    return candidate.is_relative_to(ui_root) and candidate.is_file()

for stylesheet in (DEST / "ui").rglob("*.css"):
    css = stylesheet.read_text(encoding="utf-8")
    css = re.sub(
        r"url\(\s*([\"']?)(.*?)\1\s*\)",
        lambda m: m.group(0) if css_asset_available(m.group(2), stylesheet) else "none",
        css, flags=re.I | re.S,
    )
    # A bare @import can load a stylesheet without an HTML <link> tag.
    def keep_css_import(match: re.Match[str]) -> str:
        value = match.group(2) if match.group(2) is not None else match.group(3)
        return match.group(0) if css_asset_available(value, stylesheet) else ""
    css = re.sub(r"@import\s+(?:url\(\s*([\"']?)(.*?)\1\s*\)|([\"'])(.*?)\3)[^;]*;", lambda m: m.group(0) if css_asset_available(m.group(2) or m.group(4) or "", stylesheet) else "", css, flags=re.I | re.S)
    stylesheet.write_text(css, encoding="utf-8")

# Rewrite absolute imports that belong to Astra into this module namespace. Never
# insert Astra's engine directory into process-wide sys.path (Save Garage is live).
module_sets: dict[str, set[str]] = {}
for tree in ("engine", "vendor"):
    base = DEST / tree
    names: set[str] = set()
    for path in base.rglob("*.py"):
        rel = path.relative_to(base).with_suffix("")
        if path.name != "__init__.py":
            names.add(".".join(rel.parts))
    for path in base.rglob("*"):
        if path.is_dir() and path.relative_to(base).parts:
            names.add(".".join(path.relative_to(base).parts))
    module_sets[tree] = names


def namespace_of(name: str) -> str | None:
    if not name:
        return None
    for tree, names in module_sets.items():
        if name in names or name.split(".", 1)[0] in {item.split(".", 1)[0] for item in names}:
            return f"{PREFIX}.{tree}"
    return None


def node_span(node: ast.AST) -> tuple[int, int, int, int]:
    return (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset)


def rewrite(path: Path, tree: str) -> None:
    source = path.read_text(encoding="utf-8")
    parsed = ast.parse(source, filename=str(path))
    edits: list[tuple[int, int, int, int, str]] = []
    for node in ast.walk(parsed):
        if isinstance(node, ast.Import):
            rendered = []
            for alias in node.names:
                ns = namespace_of(alias.name)
                target = f"{ns}.{alias.name}" if ns else alias.name
                bind = alias.asname or (alias.name.split(".", 1)[0] if ns else None)
                rendered.append(f"import {target}" + (f" as {bind}" if bind else ""))
            if rendered:
                edits.append((*node_span(node), "; ".join(rendered)))
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            ns = namespace_of(node.module)
            if ns:
                names = ", ".join(a.name + (f" as {a.asname}" if a.asname else "") for a in node.names)
                edits.append((*node_span(node), f"from {ns}.{node.module} import {names}"))
        elif isinstance(node, ast.Call):
            target = None
            level = 0
            if isinstance(node.func, ast.Name) and node.func.id == "__import__" and node.args:
                target = node.args[0]
                if len(node.args) >= 5 and isinstance(node.args[4], ast.Constant):
                    level = node.args[4].value
            elif isinstance(node.func, ast.Attribute) and node.func.attr in ("import_module", "run_module") and node.args:
                target = node.args[0]
            if level == 0 and isinstance(target, ast.Constant) and isinstance(target.value, str):
                ns = namespace_of(target.value)
                if ns:
                    edits.append((*node_span(target), repr(f"{ns}.{target.value}")))
        elif (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Attribute)
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "sys"
            and node.value.attr == "modules"
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            ns = namespace_of(node.slice.value)
            if ns:
                edits.append((*node_span(node.slice), repr(f"{ns}.{node.slice.value}")))

    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    replacements = [(offsets[sl - 1] + sc, offsets[el - 1] + ec, text) for sl, sc, el, ec, text in edits]
    for start, end, text in sorted(replacements, reverse=True):
        source = source[:start] + text + source[end:]
    if path.name == "app.py":
        source = re.sub(r"^sys\.path\.insert\(0, os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)\s*\n", "", source, flags=re.M)
        original = "DATA = (APP_SUPPORT / 'GTA6SaveEditor' if MAC else Path.home() / 'GTA6SaveEditor') if FROZEN else ROOT / 'data'"
        isolated = "DATA = Path(os.environ['MAZEN_XENO_DATA']).resolve() if os.environ.get('MAZEN_XENO_DATA') else ((APP_SUPPORT / 'GTA6SaveEditor' if MAC else Path.home() / 'GTA6SaveEditor') if FROZEN else ROOT / 'data')"
        if source.count(original) != 1:
            raise SystemExit("Astra DATA path anchor changed; refusing to stage into the bundle")
        source = source.replace(original, isolated, 1)
    path.write_text(source, encoding="utf-8")
    ast.parse(source, filename=str(path))

for tree in ("engine", "vendor"):
    for path in (DEST / tree).rglob("*.py"):
        rewrite(path, tree)
    base = DEST / tree
    for directory in [base, *(p for p in base.rglob("*") if p.is_dir())]:
        init = directory / "__init__.py"
        if not init.exists():
            init.write_text("# isolated namespace package\n", encoding="utf-8")

for name in ("LICENSE", "NOTICE.md", "NOTICE-SaveGarage", "SOURCE.md"):
    shutil.copy2(SOURCE / name, DEST / name)

# Keep exact source attribution and identify this as a modified, unofficial build.
source_note = SOURCE / "SOURCE.md"
if source_note.is_file():
    note = source_note.read_text(encoding="utf-8")
else:
    note = ""
(DEST / "MAZEN-MODIFIED.md").write_text(
    "# MAZEN modified editor source\n\n"
    "This is a modified, unofficial MAZEN integration. It is not the Astra XO or XENO product, "
    "does not use their branding, and omits permission-only assets and data.\n\n"
    "Original attribution (preserved):\n\n"
    "Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN\n\n"
    f"Pinned source commit: `{EXPECTED}`.\n\n{note}",
    encoding="utf-8",
)

for forbidden in ("assets", "engine/neon", "engine/others", "engine/rims", "engine/standouts"):
    if (DEST / forbidden).exists():
        raise SystemExit(f"Restricted content was copied: {forbidden}")
for path in (DEST / "ui").rglob("*"):
    if path.is_file() and (path.name == "look-builder-data.js" or path.name == "part-wear.js" or path.name.startswith("npc-")):
        raise SystemExit(f"Permissioned UI was copied: {path.relative_to(DEST)}")
for name in ("LICENSE", "NOTICE.md", "NOTICE-SaveGarage", "SOURCE.md", "MAZEN-MODIFIED.md"):
    if not (DEST / name).is_file():
        raise SystemExit(f"Required notice missing: {name}")
manifest = {
    "source": "https://github.com/jazzbuzz/astraxo-gta6-save-editor",
    "commit": EXPECTED,
    "module": PREFIX,
    "modified_unofficial": True,
    "restricted_content_included": False,
    "ui_exclusions": ["ui/look-builder-data.js", "ui/npc-*", "ui/part-wear.js", "images/fonts/models/data"],
    "files": {str(p.relative_to(DEST)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DEST.rglob("*")) if p.is_file()},
}
(DEST / "BUNDLE-MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"Staged isolated MAZEN editor from Astra XO {EXPECTED}: {DEST}")
