from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path

SAVE_EXTENSIONS = {".sav", ".save", ".dat", ".json", ".ini", ".cfg", ".xml", ".txt"}
TEXT_EXTENSIONS = {".json", ".ini", ".cfg", ".xml", ".txt"}


def candidate_save_roots() -> list[Path]:
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
    roaming = Path(os.environ.get("APPDATA", home / "AppData/Roaming"))
    documents = home / "Documents"
    roots = [local, roaming, documents / "My Games", home / "Saved Games", documents]
    steam = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Steam/userdata"
    roots.append(steam)
    return list(dict.fromkeys(p for p in roots if p.exists() and p.is_dir()))


def discover_saves(max_depth: int = 3) -> list[Path]:
    """Search common user save roots without traversing the entire drive."""
    found: set[Path] = set()
    ignored = {"temp", "cache", "packages", "node_modules", "ugb_backups"}
    for root in candidate_save_roots():
        try:
            for current, dirs, files in os.walk(root):
                current_path = Path(current)
                try:
                    depth = len(current_path.relative_to(root).parts)
                except ValueError:
                    dirs[:] = []
                    continue
                dirs[:] = [d for d in dirs if d.lower() not in ignored] if depth < max_depth else []
                for filename in files:
                    path = current_path / filename
                    if path.suffix.lower() in SAVE_EXTENSIONS:
                        found.add(path)
        except (PermissionError, OSError):
            continue
    return sorted(found, key=lambda p: str(p).lower())


def backup_file(source: Path) -> Path:
    source = Path(source)
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(source)
    backup_dir = source.parent / "UGT_Backups"
    backup_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination = backup_dir / f"{source.name}.{stamp}.bak"
    shutil.copy2(source, destination)
    return destination


def read_text_save(source: Path) -> str:
    source = Path(source)
    if source.suffix.lower() not in TEXT_EXTENSIONS:
        raise ValueError("Этот формат не поддерживается встроенным текстовым редактором.")
    if source.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Файл больше 2 МБ. Откройте его внешним редактором.")
    return source.read_text(encoding="utf-8-sig")


def write_text_save(source: Path, content: str) -> Path:
    """Always create a backup before replacing a supported text save."""
    source = Path(source)
    if source.suffix.lower() not in TEXT_EXTENSIONS:
        raise ValueError("Нельзя редактировать этот бинарный формат встроенным редактором.")
    backup = backup_file(source)
    source.write_text(content, encoding="utf-8", newline="")
    return backup
