from __future__ import annotations
import os
import shutil
from datetime import datetime
from pathlib import Path

def candidate_save_roots() -> list[Path]:
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
    roaming = Path(os.environ.get("APPDATA", home / "AppData/Roaming"))
    docs = home / "Documents"
    roots = [local, roaming, docs / "My Games", home / "Saved Games", docs]
    steam = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Steam/userdata"
    roots.append(steam)
    return [p for p in roots if p.exists() and p.is_dir()]

def discover_saves() -> list[Path]:
    found: list[Path] = []
    extensions = {".sav", ".save", ".dat", ".json", ".ini"}
    for root in candidate_save_roots():
        try:
            for path in root.iterdir():
                if path.is_file() and path.suffix.lower() in extensions:
                    found.append(path)
                elif path.is_dir() and path.name.lower() not in {"temp", "cache", "packages"}:
                    try:
                        found.extend(child for child in path.iterdir()
                                     if child.is_file() and child.suffix.lower() in extensions)
                    except (PermissionError, OSError):
                        pass
        except (PermissionError, OSError):
            pass
    return sorted(set(found), key=lambda p: str(p).lower())

def backup_file(source: Path) -> Path:
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(source)
    backup_dir = source.parent / "UGT_Backups"
    backup_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = backup_dir / f"{source.name}.{stamp}.bak"
    shutil.copy2(source, destination)
    return destination
