"""Safe-zone geometry, style metadata lookup, and offline kit staging helpers."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from .jobs import DomainError

CODE_ROOT = Path(__file__).resolve().parents[1]
KIT_FILES = ("kit/ump-shell.css", "kit/ump-kit.js")
MAX_KIT_FILE_BYTES = 512 * 1024

SAFE_ZONES: dict[str, Any] = {
    "width": 1080,
    "height": 1920,
    "top": {"x": 0, "y": 0, "width": 1080, "height": 140},
    "header": {"x": 64, "y": 140, "width": 952, "height": 256},
    "stage": {
        "x": 56,
        "y": 400,
        "width": 968,
        "height": 1020,
        "slot_a": {"x": 56, "y": 400, "width": 968, "height": 660},
        "slot_b": {"x": 56, "y": 1080, "width": 968, "height": 340},
    },
    "subtitle": {"x": 64, "y": 1440, "width": 952, "height": 280},
    "bottom": {"x": 64, "y": 1720, "width": 952, "height": 200},
}

_BOTANICAL_FALLBACK_PALETTE = {
    "ground": "#EAE6DA",
    "ink": "#1D2B24",
    "accent": "#C85A32",
    "secondary": "#3F7655",
    "tertiary": "#D9A441",
}


def html_uses_kit(html: bytes | str) -> bool:
    if isinstance(html, bytes):
        text = html.decode("utf-8", "ignore")
    elif isinstance(html, str):
        text = html
    else:
        return False
    return "kit/ump-shell.css" in text or "kit/ump-kit.js" in text


def read_kit_blobs(repo_root: Path | None = None) -> list[tuple[str, bytes]]:
    root = (Path(repo_root) if repo_root is not None else CODE_ROOT).resolve()
    kit_dir = root / "kit"
    if kit_dir.is_symlink() or not kit_dir.is_dir():
        raise DomainError("KIT_UNAVAILABLE", "kit directory is missing or unsafe")
    blobs: list[tuple[str, bytes]] = []
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    for rel in KIT_FILES:
        name = Path(rel).name
        target = kit_dir / name
        try:
            fd = os.open(target, flags)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size < 1 or info.st_size > MAX_KIT_FILE_BYTES:
                    raise DomainError("KIT_UNAVAILABLE", f"{rel} is not a bounded regular file")
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    data = stream.read(MAX_KIT_FILE_BYTES + 1)
            finally:
                os.close(fd)
        except DomainError:
            raise
        except OSError as exc:
            raise DomainError("KIT_UNAVAILABLE", f"missing kit asset {rel}") from exc
        if len(data) != info.st_size or len(data) > MAX_KIT_FILE_BYTES:
            raise DomainError("KIT_UNAVAILABLE", f"{rel} changed or exceeded size limit")
        blobs.append((rel, data))
    return blobs


def load_style_ids(repo_root: Path | None = None) -> tuple[str, ...]:
    root = (Path(repo_root) if repo_root is not None else CODE_ROOT).resolve()
    registry = json.loads((root / "styles" / "registry.json").read_text(encoding="utf-8"))
    ids = []
    for row in registry.get("styles", []):
        sid = row.get("id") if isinstance(row, dict) else None
        if isinstance(sid, str) and sid:
            ids.append(sid)
    return tuple(ids)


def load_style_palette(style_id: str, repo_root: Path | None = None) -> dict[str, str]:
    root = (Path(repo_root) if repo_root is not None else CODE_ROOT).resolve()
    if style_id not in load_style_ids(root):
        raise DomainError("INVALID_STYLE", f"unknown style_id: {style_id}")
    preset_path = root / "styles" / style_id / "preset.json"
    if preset_path.is_file():
        doc = json.loads(preset_path.read_text(encoding="utf-8"))
        palette = doc.get("palette")
        if isinstance(palette, dict) and palette:
            return {str(k): str(v) for k, v in palette.items()}
    registry = json.loads((root / "styles" / "registry.json").read_text(encoding="utf-8"))
    for row in registry.get("styles", []):
        if isinstance(row, dict) and row.get("id") == style_id and isinstance(row.get("palette"), dict):
            return {str(k): str(v) for k, v in row["palette"].items()}
    if style_id == "botanical-paper":
        return dict(_BOTANICAL_FALLBACK_PALETTE)
    raise DomainError("INVALID_STYLE", f"palette missing for style_id: {style_id}")
