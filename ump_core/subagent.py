"""Jalur 3 (Opsi A): single-profile multimodal Visual Illustrator & Visual Critic orchestration.

Policy invariants:
- ZERO hardcoded provider or model names anywhere in code or schemas.
- ZERO auto-guessing of frontier/vision capabilities from model/provider strings.
- ZERO silent fallback to the parent orchestrator model when delegation.* is unset.
- Read-only inspection of <HERMES_HOME>/config.yaml (never mutates user config).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from bisect import bisect_right
from pathlib import Path
from typing import Any

from .composition import (
    MAX_COMPOSITION_BYTES,
    MAX_DURATION_FRAMES,
    validate_composition,
)
from .jobs import DomainError, JobStore
from .kit import SAFE_ZONES, load_style_ids, load_style_palette
from . import quality, reference

MAX_VISUAL_REVISIONS = 2
MAX_CRITIC_IMAGES = 8

_URL_RE = re.compile(r"https?://[^\s\"'<>()]+", re.IGNORECASE)
_SVG_NS_URL = "http://www.w3.org/2000/svg"
_DARK_STYLE_IDS = frozenset({
    "dark-editorial",
    "synthwave",
    "webgl-3d-stage",
    "kinetic-bold",
    "motion-graphic",
    "infographic-tech",
})
_UNSET_TOKENS = frozenset({
    "",
    "auto",
    "inherit",
    "default",
    "none",
    "null",
    "unset",
    "parent",
    "same",
    "same_as_parent",
    "tbd",
})
_TRIVIAL_HOLD_CHANGES = frozenset({
    "none",
    "static",
    "diam",
    "tidak ada",
    "hold",
    "n/a",
    "-",
    "...",
})
_BARE_IMAGE_PATH_RE = re.compile(
    r"^(?:[A-Za-z]:[\\/]|/)?(?:[A-Za-z0-9_.-]+[\\/])*[A-Za-z0-9_.-]+\.(?:png|jpe?g|webp|gif|bmp)$",
    re.IGNORECASE,
)
_BLIND_VISION_RE = re.compile(
    r"(?:"
    r"path[-_\s]?hint"
    r"|cannot\s+(?:see|view|inspect|read)\s+(?:the\s+)?(?:image|images|frame|frames|png|screenshot|picture|visual)"
    r"|unable\s+to\s+(?:see|view|inspect|read)"
    r"|no\s+vision|without\s+vision|text-only|non-vision"
    r"|based\s+on\s+(?:the\s+)?file\s*name"
    r"|tidak\s+(?:bisa|dapat)\s+melihat\s+(?:gambar|frame|foto)"
    r"|hanya\s+melihat\s+(?:path|nama\s+file|teks)"
    r"|gagal\s+membaca\s+(?:gambar|visual)"
    r")",
    re.IGNORECASE,
)
_EMBEDDED_PATH_RE = re.compile(
    r"(?:file://)?(?:~|[A-Za-z]:)?(?:[/\\][A-Za-z0-9_.@+-]+)+(?:\.[A-Za-z0-9]{1,8})?"
    r"|\b[A-Za-z0-9_.-]+\.(?:png|jpe?g|webp|gif|bmp|mp4|json|html)\b",
    re.IGNORECASE,
)
_PATH_WRAPPER_WORDS = frozenset({
    "path",
    "file",
    "filepath",
    "filename",
    "image",
    "img",
    "frame",
    "uri",
    "url",
    "src",
    "ref",
    "attachment",
    "attached",
    "sheet",
    "keyframe",
    "see",
    "at",
    "in",
    "on",
    "of",
    "the",
    "and",
    "png",
    "jpg",
    "jpeg",
    "webp",
})


def _is_path_only_or_blind_evidence(evidence: Any) -> bool:
    if not isinstance(evidence, str):
        return True
    text = evidence.strip()
    if len(text) < 20:
        return True
    if _BARE_IMAGE_PATH_RE.fullmatch(text) or _BLIND_VISION_RE.search(text):
        return True
    has_path = bool(_EMBEDDED_PATH_RE.search(text))
    is_json_like = text.startswith(("{", "["))
    stripped = _EMBEDDED_PATH_RE.sub(" ", text)
    desc_words = [
        word
        for word in re.findall(r"[A-Za-z]{2,}", stripped)
        if word.lower() not in _PATH_WRAPPER_WORDS
    ]
    desc_text = " ".join(desc_words)
    if len(desc_words) < 4:
        return True
    if (has_path or is_json_like) and len(desc_text) < 25:
        return True
    return False
_FORBIDDEN_CODE_KEYS = frozenset({"html", "code", "patch", "diff", "script", "js", "css"})
_AUDIO_TRACK_REF_KEYS = (
    "track_id",
    "blob_ref",
    "kind",
    "offset_ms",
    "trim_start_ms",
    "trim_end_ms",
    "gain_db",
    "fade_in_ms",
    "fade_out_ms",
)
_METADATA_PASS_FIELDS = (
    "width",
    "height",
    "fps",
    "duration_frames",
    "audio_enabled",
    "subtitles_enabled",
    "subtitle_mode",
    "subtitle_effect",
    "style_id",
    "karaoke_style",
    "ass_style",
    "audio_mix",
    "draws_speech_text",
    "speech_anchors",
)

ILLUSTRATOR_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "html": {"type": "string", "minLength": 1},
        "beats": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "minLength": 1},
                    "start": {"type": "number", "minimum": 0},
                    "end": {"type": "number", "exclusiveMinimum": 0},
                    "verb": {"type": "string", "enum": ["cut", "move", "hold"]},
                    "group": {"type": ["string", "null"]},
                    "change": {"type": ["string", "null"]},
                },
                "required": ["id", "start", "end", "verb"],
                "additionalProperties": False,
            },
        },
        "holds": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from": {"type": "number", "minimum": 0},
                    "to": {"type": "number", "exclusiveMinimum": 0},
                    "change": {"type": "string", "minLength": 8},
                },
                "required": ["from", "to", "change"],
                "additionalProperties": False,
            },
        },
        "shots": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "t": {"type": "number", "minimum": 0},
                    "pose": {"type": "string", "minLength": 1},
                    "beat_id": {"type": "string"},
                },
                "required": ["t", "pose"],
                "additionalProperties": True,
            },
        },
        "camera": {
            "type": "object",
            "properties": {
                "keys": {"type": "integer", "minimum": 1},
                "cuts": {"type": "integer", "minimum": 0},
            },
            "required": ["keys", "cuts"],
            "additionalProperties": False,
        },
    },
    "required": ["html", "beats", "holds", "shots", "camera"],
    "additionalProperties": False,
}

CRITIC_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["accept", "reject"]},
        "vision_mode": {
            "type": "string",
            "enum": ["multimodal_pixels", "path_hint_only", "unavailable"],
        },
        "frame_observations": {
            "type": "array",
            "minItems": 2,
            "items": {
                "type": "object",
                "properties": {
                    "frame": {"type": "string", "minLength": 1},
                    "visual_evidence": {"type": "string", "minLength": 20},
                },
                "required": ["frame", "visual_evidence"],
                "additionalProperties": False,
            },
        },
        "static_audit_reviewed": {"type": "boolean"},
        "dead_zones": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from": {"type": "number", "minimum": 0},
                    "to": {"type": "number", "exclusiveMinimum": 0},
                    "reason": {"type": "string", "minLength": 1},
                },
                "required": ["from", "to", "reason"],
                "additionalProperties": False,
            },
        },
        "overlaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "string", "minLength": 1},
                    "elements": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "minLength": 1},
                    },
                    "detail": {"type": "string"},
                },
                "required": ["beat", "elements"],
                "additionalProperties": False,
            },
        },
        "contrast_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "string", "minLength": 1},
                    "detail": {"type": "string", "minLength": 1},
                },
                "required": ["beat", "detail"],
                "additionalProperties": False,
            },
        },
        "must_fix": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
        },
        "evidence_frames": {
            "type": "array",
            "items": {"type": "number", "minimum": 0},
        },
        "language_mismatches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "frame": {"type": "string", "minLength": 1},
                    "found_text": {"type": "string", "minLength": 1},
                    "expected_language": {"type": "string", "minLength": 1},
                },
                "required": ["frame", "found_text", "expected_language"],
                "additionalProperties": False,
            },
        },
        "sync_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "frame": {"type": "string", "minLength": 1},
                    "subtitle_or_beat": {"type": "string", "minLength": 1},
                    "visual_mismatch": {"type": "string", "minLength": 1},
                },
                "required": ["frame", "subtitle_or_beat", "visual_mismatch"],
                "additionalProperties": False,
            },
        },
        "legibility_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "frame": {"type": "string", "minLength": 1},
                    "detail": {"type": "string", "minLength": 1},
                },
                "required": ["frame", "detail"],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "verdict",
        "vision_mode",
        "frame_observations",
        "static_audit_reviewed",
        "dead_zones",
        "overlaps",
        "contrast_issues",
        "must_fix",
        "evidence_frames",
    ],
    "additionalProperties": False,
}


def _strip_yaml_comment(line: str) -> str:
    quote = ""
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if quote == '"':
            if ch == "\\":
                escaped = True
            elif ch == '"':
                quote = ""
            continue
        if quote == "'":
            if ch == "'":
                quote = ""
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "#" and (idx == 0 or line[idx - 1].isspace()):
            return line[:idx]
    return line


def _split_yaml_key_val(text: str) -> tuple[str, str] | None:
    quote = ""
    escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if quote == '"':
            if ch == "\\":
                escaped = True
            elif ch == '"':
                quote = ""
            continue
        if quote == "'":
            if ch == "'":
                quote = ""
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == ":" and (idx + 1 == len(text) or text[idx + 1].isspace()):
            key = text[:idx].strip()
            if len(key) >= 2 and ((key[0] == key[-1] == '"') or (key[0] == key[-1] == "'")):
                key = key[1:-1]
            return key, text[idx + 1 :].strip()
    return None


def _split_flow_items(inner: str) -> list[str]:
    items: list[str] = []
    cur: list[str] = []
    quote = ""
    escaped = False
    depth = 0
    for ch in inner:
        if escaped:
            cur.append(ch)
            escaped = False
            continue
        if quote == '"':
            cur.append(ch)
            if ch == "\\":
                escaped = True
            elif ch == '"':
                quote = ""
            continue
        if quote == "'":
            cur.append(ch)
            if ch == "'":
                quote = ""
            continue
        if ch in ('"', "'"):
            quote = ch
            cur.append(ch)
        elif ch in ("[", "{"):
            depth += 1
            cur.append(ch)
        elif ch in ("]", "}"):
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            part = "".join(cur).strip()
            if part:
                items.append(part)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        items.append(tail)
    return items


def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return None
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        inner = val[1:-1]
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    if val.startswith("[") and val.endswith("]"):
        return [_parse_yaml_scalar(part) for part in _split_flow_items(val[1:-1])]
    if val.startswith("{") and val.endswith("}"):
        out: dict[str, Any] = {}
        for part in _split_flow_items(val[1:-1]):
            kv = _split_yaml_key_val(part)
            if kv is not None:
                out[kv[0]] = _parse_yaml_scalar(kv[1])
        return out
    low = val.lower()
    if low in ("null", "~"):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if re.fullmatch(r"-?[0-9]+", val):
        return int(val)
    if re.fullmatch(r"-?[0-9]+\.[0-9]+", val):
        return float(val)
    return val


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse Hermes config YAML using PyYAML if available, else pure-stdlib parser."""
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(text)
        return loaded if isinstance(loaded, dict) else {}
    except ImportError:
        pass
    except Exception:
        return {}

    cleaned: list[tuple[int, str]] = []
    block_indent: int | None = None
    for raw_line in text.lstrip("\ufeff").splitlines():
        if block_indent is not None:
            stripped_raw = raw_line.strip()
            indent_raw = len(raw_line) - len(raw_line.lstrip(" "))
            if not stripped_raw or indent_raw > block_indent:
                continue
            block_indent = None
        no_comment = _strip_yaml_comment(raw_line).rstrip()
        if not no_comment.strip():
            continue
        indent = len(no_comment) - len(no_comment.lstrip(" "))
        stripped = no_comment[indent:]
        if stripped in ("---", "..."):
            continue
        cleaned.append((indent, stripped))
        if stripped.endswith(": |") or stripped.endswith(": >") or stripped in ("|", ">"):
            block_indent = indent

    if not cleaned:
        return {}

    def _parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        if idx >= len(cleaned):
            return {}, idx
        first_indent, first_text = cleaned[idx]
        if first_text == "-" or first_text.startswith("- "):
            seq: list[Any] = []
            list_indent = first_indent
            while idx < len(cleaned):
                ind, txt = cleaned[idx]
                if ind < list_indent or (ind == list_indent and not (txt == "-" or txt.startswith("- "))):
                    break
                if ind > list_indent:
                    idx += 1
                    continue
                after_dash = txt[1:].strip() if len(txt) > 1 else ""
                if not after_dash:
                    if idx + 1 < len(cleaned) and cleaned[idx + 1][0] > list_indent:
                        nested, idx = _parse_block(idx + 1, list_indent + 1)
                        seq.append(nested)
                    else:
                        seq.append(None)
                        idx += 1
                    continue
                kv = _split_yaml_key_val(after_dash)
                if kv is not None:
                    item_dict: dict[str, Any] = {}
                    key, val_str = kv
                    item_indent = ind + 2
                    if val_str and val_str not in ("|", ">"):
                        item_dict[key] = _parse_yaml_scalar(val_str)
                        idx += 1
                    elif val_str in ("|", ">"):
                        item_dict[key] = ""
                        idx += 1
                    else:
                        if idx + 1 < len(cleaned) and cleaned[idx + 1][0] > item_indent:
                            sub_val, idx = _parse_block(idx + 1, item_indent + 1)
                            item_dict[key] = sub_val
                        else:
                            item_dict[key] = None
                            idx += 1
                    if idx < len(cleaned) and cleaned[idx][0] >= item_indent:
                        rest, idx = _parse_block(idx, item_indent)
                        if isinstance(rest, dict):
                            item_dict.update(rest)
                    seq.append(item_dict)
                else:
                    seq.append(_parse_yaml_scalar(after_dash))
                    idx += 1
            return seq, idx

        mapping: dict[str, Any] = {}
        while idx < len(cleaned):
            ind, txt = cleaned[idx]
            if ind < min_indent or txt == "-" or txt.startswith("- "):
                break
            kv = _split_yaml_key_val(txt)
            if kv is None:
                idx += 1
                continue
            key, val_str = kv
            if val_str in ("|", ">"):
                mapping[key] = ""
                idx += 1
            elif val_str:
                mapping[key] = _parse_yaml_scalar(val_str)
                idx += 1
            else:
                if idx + 1 < len(cleaned):
                    next_ind, next_txt = cleaned[idx + 1]
                    if next_ind > ind or (next_ind == ind and (next_txt == "-" or next_txt.startswith("- "))):
                        sub_val, idx = _parse_block(idx + 1, next_ind)
                        mapping[key] = sub_val
                        continue
                mapping[key] = None
                idx += 1
        return mapping, idx

    parsed, _ = _parse_block(0, 0)
    return parsed if isinstance(parsed, dict) else {}


def _is_unset_value(value: Any) -> bool:
    if value is None or not isinstance(value, str):
        return True
    s = value.strip()
    if s.lower() in _UNSET_TOKENS:
        return True
    if s.startswith("<") and s.endswith(">"):
        return True
    if s.startswith("${") and s.endswith("}"):
        return True
    return False


def _extract_provider_catalog(
    data: dict[str, Any],
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> tuple[str, ...]:
    if configured_providers is not None:
        if not isinstance(configured_providers, (list, tuple)) or any(
            not isinstance(item, str) or not item.strip() for item in configured_providers
        ):
            raise DomainError("INVALID_PAYLOAD", "configured_providers must be a list of non-empty strings")
        seen: list[str] = []
        for item in configured_providers:
            name = item.strip()
            if name not in seen:
                seen.append(name)
        return tuple(seen)

    catalog: list[str] = []

    def _add(name: Any) -> None:
        if isinstance(name, str) and name.strip() and name.strip() not in catalog:
            catalog.append(name.strip())

    raw_providers = data.get("providers")
    if isinstance(raw_providers, dict):
        for k in raw_providers:
            _add(k)
    elif isinstance(raw_providers, list):
        for entry in raw_providers:
            if isinstance(entry, str):
                _add(entry)
            elif isinstance(entry, dict):
                _add(entry.get("name") or entry.get("id") or entry.get("provider"))

    if catalog:
        custom_providers = data.get("custom_providers")
        if isinstance(custom_providers, dict):
            for k in custom_providers:
                _add(k)
        elif isinstance(custom_providers, list):
            for entry in custom_providers:
                if isinstance(entry, str):
                    _add(entry)
                elif isinstance(entry, dict):
                    _add(entry.get("name") or entry.get("id") or entry.get("provider"))
        model_cfg = data.get("model")
        if isinstance(model_cfg, dict):
            _add(model_cfg.get("provider"))

    return tuple(catalog)


def inspect_delegation_config(
    hermes_home: Path | str,
    *,
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Read-only inspection of <HERMES_HOME>/config.yaml delegation.provider & delegation.model."""
    home = Path(hermes_home).expanduser().resolve(strict=False)
    config_path = home / "config.yaml"
    if not config_path.is_file():
        raise DomainError(
            "SUBAGENT_MODEL_UNSET",
            f"Missing Hermes config at {config_path}. Opsi A requires you to set a multimodal "
            "frontier model explicitly via `hermes config set delegation.provider <provider>` "
            "and `hermes config set delegation.model <model>`.",
        )
    try:
        text = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DomainError("SUBAGENT_MODEL_UNSET", f"Cannot read {config_path}: {exc}") from exc

    data = _parse_simple_yaml(text)
    delegation = data.get("delegation")
    if not isinstance(delegation, dict):
        raise DomainError(
            "SUBAGENT_MODEL_UNSET",
            f"delegation.provider and delegation.model are unset in {config_path}. "
            "Choose your multimodal frontier model explicitly: "
            "`hermes config set delegation.provider <provider>` and "
            "`hermes config set delegation.model <model>`.",
        )

    raw_provider = delegation.get("provider")
    raw_model = delegation.get("model")
    if _is_unset_value(raw_provider) or _is_unset_value(raw_model):
        raise DomainError(
            "SUBAGENT_MODEL_UNSET",
            f"delegation.provider and delegation.model must both be set explicitly in {config_path} "
            "(silent fallback to the parent model is forbidden). Set them via "
            "`hermes config set delegation.provider <provider>` and "
            "`hermes config set delegation.model <model>`.",
        )

    provider = raw_provider.strip()
    model = raw_model.strip()

    catalog = _extract_provider_catalog(data, configured_providers)
    if catalog and provider not in catalog:
        raise DomainError(
            "SUBAGENT_PROVIDER_UNKNOWN",
            f"delegation.provider '{provider}' is not in your configured Hermes providers: "
            f"{', '.join(catalog)}.",
        )

    model_cfg = data.get("model")
    parent_provider = model_cfg.get("provider").strip() if isinstance(model_cfg, dict) and isinstance(model_cfg.get("provider"), str) else None
    raw_parent_model = None
    if isinstance(model_cfg, dict):
        raw_parent_model = model_cfg.get("default") if isinstance(model_cfg.get("default"), str) else model_cfg.get("model")
    parent_model = raw_parent_model.strip() if isinstance(raw_parent_model, str) else None
    same_as_parent = bool(parent_provider == provider and parent_model == model)

    return {
        "mode": "single_profile_multimodal",
        "provider": provider,
        "model": model,
        "config_path": str(config_path),
        "provider_validated_against_catalog": bool(catalog),
        "configured_provider_count": len(catalog),
        "same_as_parent": same_as_parent,
    }


def _load_style_fonts(style_id: str) -> dict[str, Any]:
    root = Path(__file__).resolve().parents[1]
    preset_path = root / "styles" / style_id / "preset.json"
    if preset_path.is_file():
        try:
            doc = json.loads(preset_path.read_text(encoding="utf-8"))
            typo = doc.get("typography")
            if isinstance(typo, dict):
                return dict(typo)
        except (OSError, ValueError):
            pass
    return {}


def _validate_handoff_beats(beats: Any) -> list[dict[str, Any]]:
    if not isinstance(beats, list) or not beats:
        raise DomainError("INVALID_PAYLOAD", "beats must be a non-empty list")
    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    prev_start = -1.0
    for idx, beat in enumerate(beats):
        if not isinstance(beat, dict):
            raise DomainError("INVALID_PAYLOAD", f"beats[{idx}] must be an object")
        bid = beat.get("id")
        narration = beat.get("narration")
        start_s = beat.get("start_s")
        end_s = beat.get("end_s")
        if not isinstance(bid, str) or not bid.strip() or bid in seen_ids:
            raise DomainError("INVALID_PAYLOAD", f"beats[{idx}].id must be a unique non-empty string")
        if not isinstance(narration, str) or not narration.strip():
            raise DomainError("INVALID_PAYLOAD", f"beats[{idx}].narration must be a non-empty string")
        if (
            type(start_s) not in (int, float)
            or type(end_s) not in (int, float)
            or isinstance(start_s, bool)
            or isinstance(end_s, bool)
            or not math.isfinite(float(start_s))
            or not math.isfinite(float(end_s))
        ):
            raise DomainError("INVALID_PAYLOAD", f"beats[{idx}] start_s/end_s must be finite numbers")
        st = float(start_s)
        en = float(end_s)
        if st < 0 or en <= st or st + 1e-6 < prev_start:
            raise DomainError("INVALID_PAYLOAD", f"beats[{idx}] has invalid or out-of-order timing bounds")
        seen_ids.add(bid)
        prev_start = st
        row: dict[str, Any] = {
            "id": bid.strip(),
            "start_s": round(st, 3),
            "end_s": round(en, 3),
            "narration": narration.strip(),
        }
        if isinstance(beat.get("visual_intent"), str) and beat["visual_intent"].strip():
            row["visual_intent"] = beat["visual_intent"].strip()
        normalized.append(row)
    return normalized


def _normalize_word_timings(raw_words: Any) -> list[dict[str, Any]]:
    if raw_words is None:
        return []
    if not isinstance(raw_words, list):
        raise DomainError("INVALID_PAYLOAD", "word_timings must be a list")
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_words):
        if not isinstance(item, dict):
            raise DomainError("INVALID_PAYLOAD", f"word_timings[{idx}] must be an object")
        word = item.get("word") if isinstance(item.get("word"), str) else item.get("text")
        if not isinstance(word, str) or not word.strip():
            raise DomainError("INVALID_PAYLOAD", f"word_timings[{idx}] requires word text")
        if "start_ms" in item and "end_ms" in item:
            s_ms, e_ms = item["start_ms"], item["end_ms"]
        elif "start" in item and "end" in item:
            s_ms, e_ms = round(float(item["start"]) * 1000), round(float(item["end"]) * 1000)
        else:
            raise DomainError("INVALID_PAYLOAD", f"word_timings[{idx}] requires start_ms/end_ms")
        if (
            type(s_ms) not in (int, float)
            or type(e_ms) not in (int, float)
            or isinstance(s_ms, bool)
            or isinstance(e_ms, bool)
            or int(s_ms) < 0
            or int(e_ms) <= int(s_ms)
        ):
            raise DomainError("INVALID_PAYLOAD", f"word_timings[{idx}] has invalid millisecond bounds")
        entry = {"word": word.strip(), "start_ms": int(s_ms), "end_ms": int(e_ms)}
        if isinstance(item.get("beat_id"), str) and item["beat_id"].strip():
            entry["beat_id"] = item["beat_id"].strip()
        out.append(entry)
    return out


def _audio_summary_from_payload(payload: dict[str, Any], explicit_audio: Any) -> dict[str, Any]:
    if explicit_audio is not None:
        if not isinstance(explicit_audio, dict):
            raise DomainError("INVALID_PAYLOAD", "audio summary must be an object")
        return dict(explicit_audio)
    library = payload.get("audio_library") if isinstance(payload.get("audio_library"), list) else []
    voice_rec = next((r for r in library if isinstance(r, dict) and r.get("kind") == "voice"), None)
    tracks = [
        {
            "track_id": r.get("track_id"),
            "kind": r.get("kind"),
            "duration_ms": r.get("duration_ms"),
            "sha256": r.get("sha256"),
        }
        for r in library
        if isinstance(r, dict)
    ]
    return {
        "vo_sha256": voice_rec.get("sha256") if voice_rec else None,
        "duration_ms": voice_rec.get("duration_ms") if voice_rec else 0,
        "tracks": tracks,
    }


def _subagent_dir(store: JobStore, job_id: str) -> Path:
    path = store.root / "jobs" / job_id / "subagent"
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    return path


def _write_private_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    encoded = json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(encoded)
    os.chmod(tmp, 0o600)
    tmp.replace(path)


_ID_LANG_WORDS = frozenset({
    "dan", "yang", "di", "ke", "dari", "ini", "itu", "untuk", "dengan", "pada",
    "adalah", "akan", "bisa", "dalam", "saat", "lalu", "karena", "ketika",
    "tidak", "bukan", "sebagai", "tersebut", "atau", "juga",
})
_EN_LANG_WORDS = frozenset({
    "the", "and", "is", "are", "of", "to", "in", "for", "with", "on",
    "from", "that", "this", "into", "when", "because", "not", "which",
    "while", "then", "it", "by", "as",
})
_HTML_LANG_RE = re.compile(r"<html\b[^>]*\blang\s*=\s*[\"']([A-Za-z0-9_-]+)[\"']", re.IGNORECASE)


def _normalize_lang_code(value: str) -> str:
    low = value.strip().lower().replace("_", "-")
    if low in ("id", "indonesian", "bahasa indonesia", "bahasa", "in") or low.startswith("id-"):
        return "id"
    if low in ("en", "english") or low.startswith("en-"):
        return "en"
    return value.strip()


def _resolve_narration_language(
    explicit_language: str | None,
    beats: list[dict[str, Any]],
    payload: dict[str, Any] | None = None,
) -> str:
    if isinstance(explicit_language, str) and explicit_language.strip():
        return _normalize_lang_code(explicit_language)
    if isinstance(payload, dict):
        for container_key in ("naskah", "brand"):
            container = payload.get(container_key)
            if isinstance(container, dict) and isinstance(container.get("language"), str) and container["language"].strip():
                return _normalize_lang_code(container["language"])
    combined = " ".join(
        b.get("narration", "")
        for b in beats
        if isinstance(b, dict) and isinstance(b.get("narration"), str)
    ).lower()
    tokens = re.findall(r"[a-z]+", combined)
    id_hits = sum(1 for tok in tokens if tok in _ID_LANG_WORDS)
    en_hits = sum(1 for tok in tokens if tok in _EN_LANG_WORDS)
    if id_hits > en_hits and id_hits > 0:
        return "id"
    if en_hits > id_hits and en_hits > 0:
        return "en"
    return "match_narration"


def _load_handoff_sidecar(store: JobStore, job_id: str, rev: int) -> dict[str, Any] | None:
    path = store.root / "jobs" / job_id / "subagent" / f"handoff-rev-{rev}.json"
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def build_illustrator_handoff(
    store: JobStore,
    job_id: str,
    rev: int,
    *,
    hermes_home: Path | str,
    beats: list[dict[str, Any]],
    word_timings: list[dict[str, Any]] | None = None,
    style_id: str | None = None,
    duration_frames: int | None = None,
    audio: dict[str, Any] | None = None,
    language: str | None = None,
    revision_round: int = 0,
    revision_feedback: dict[str, Any] | None = None,
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Assemble the locked Orchestrator -> Visual Illustrator delegate_task handoff."""
    delegation = inspect_delegation_config(hermes_home, configured_providers=configured_providers)
    if type(revision_round) is not int or revision_round < 0:
        raise DomainError("INVALID_PAYLOAD", "revision_round must be a non-negative integer")
    if revision_round > MAX_VISUAL_REVISIONS:
        raise DomainError(
            "VISUAL_REVISION_LIMIT_EXCEEDED",
            f"Visual Illustrator loop is capped at {MAX_VISUAL_REVISIONS} revisions (got {revision_round}). "
            "Escalate to operator instead of looping further.",
        )
    if revision_round > 0 and (not isinstance(revision_feedback, dict) or not revision_feedback):
        raise DomainError(
            "INVALID_PAYLOAD",
            "revision_feedback from Visual Critic is required when revision_round > 0",
        )
    if language is not None and (not isinstance(language, str) or not language.strip()):
        raise DomainError("INVALID_PAYLOAD", "language must be a non-empty string when provided")

    current = store.get(job_id)
    if current["rev"] != rev:
        raise DomainError("STALE_REVISION", f"expected {current['rev']}")
    payload = store.get_revision_payload(job_id, rev)
    existing_comp = payload.get("composition") if isinstance(payload.get("composition"), dict) else {}
    existing_meta = existing_comp.get("metadata") if isinstance(existing_comp.get("metadata"), dict) else {}

    norm_beats = _validate_handoff_beats(beats)
    resolved_language = _resolve_narration_language(language, norm_beats, payload)
    resolved_style = style_id or payload.get("style_id") or existing_meta.get("style_id")
    if not isinstance(resolved_style, str) or resolved_style not in load_style_ids():
        raise DomainError("INVALID_STYLE", "a valid preset style_id must be selected before Illustrator handoff")
    palette = load_style_palette(resolved_style)
    fonts = _load_style_fonts(resolved_style)

    if duration_frames is None:
        duration_frames = existing_meta.get("duration_frames")
    if duration_frames is None:
        max_end_s = max(b["end_s"] for b in norm_beats)
        duration_frames = max(1, int(math.ceil(max_end_s * 30.0)))
    if type(duration_frames) is not int or duration_frames <= 0 or duration_frames > MAX_DURATION_FRAMES:
        raise DomainError("INVALID_DURATION", f"duration_frames must be 1..{MAX_DURATION_FRAMES}")

    raw_words = word_timings if word_timings is not None else payload.get("voice_words")
    norm_words = _normalize_word_timings(raw_words)
    audio_summary = _audio_summary_from_payload(payload, audio)

    constraints = {
        "safe_zones": SAFE_ZONES,
        "visual_standards": {
            "language": resolved_language,
            "max_labels_per_shot": 4,
            "min_canvas_font_px": 22,
            "sync_tolerance_ms": 400,
        },
        "camera_rig_api": [
            "UMPKit.createWorld({ style })",
            "world.atmosphere('tropical'|'ocean'|'sky'|'rain'|'dry'|'space')",
            "world.layer({ id, depth })",
            "world.beatGroup(id).add(layerNode, childEl)",
            "world.camera.key(t, pose).hold(from, to, { change }).cut(t, pose)",
            "world.beat({ start, end, group, onSeek })",
            "world.mountTimeline({ fps: 30, durationFrames })",
        ],
        "forbidden_tools": ["web_search", "session_search"],
        "rules": [
            "Render single self-contained HTML using kit/ump-shell.css and kit/ump-kit.js.",
            "Keep all vital visuals/labels in y: 160..1380; NEVER place content in y >= 1440.",
            "Use '.ump-chapter-badge' (top: 66px) so chapter labels never collide with top progress bar.",
            "Never use atmosphere('space') on bright/daylight styles unless scene is space or night.",
            "Do NOT invoke web_search or session_search or rewrite VO script or audio timings.",
            "Frame 0 must render complete subject immediately (opacity: 1, no blank fade-in).",
            (
                f"Language lock ({resolved_language}): ALL visible on-canvas text (chapter headers, diagram labels, "
                "units, callouts, counters) MUST strictly match narration language; never mix English labels into "
                "Indonesian narration or vice versa."
            ),
            (
                "Cue-anchored transitions: anchor every beat switch and major reveal directly to exact "
                "word_timings[] timestamps (within 400ms); never reveal a climax/effect before its narration cue "
                "or hold an unchanged diagram across 2+ consecutive contact-sheet tiles."
            ),
            (
                "Mobile legibility & separation: keep at most 4 short labels per shot, font size >= 22px on "
                "1080x1920, and keep all text clear of illustration outlines and dark divider strokes."
            ),
            (
                "Atmospheric contrast progression: evolve backdrop brightness/mood across beats to match narrative "
                "tension (e.g. bright opening transitioning to darker moody/storm backdrop for luminous strikes)."
            ),
        ],
    }

    handoff_context: dict[str, Any] = {
        "job_id": job_id,
        "rev": rev,
        "revision_round": revision_round,
        "language": resolved_language,
        "canvas": {"width": 1080, "height": 1920, "fps": 30, "duration_frames": duration_frames},
        "style": {"style_id": resolved_style, "palette": palette, "fonts": fonts},
        "beats": norm_beats,
        "word_timings": norm_words,
        "audio": audio_summary,
        "constraints": constraints,
    }
    if revision_feedback is not None:
        handoff_context["revision_feedback"] = revision_feedback

    _write_private_json(
        _subagent_dir(store, job_id) / f"handoff-rev-{rev}.json",
        {
            "job_id": job_id,
            "rev": rev,
            "language": resolved_language,
            "beats": norm_beats,
        },
    )

    # Note: NEVER include 'provider' or 'model' in delegate_task payload — Hermes reads
    # delegation.provider/model globally per profile and rejects them in delegate_task schema.
    delegate_task = {
        "role": "visual-illustrator",
        "goal": (
            f"Author or revise 9:16 portrait custom HTML/SVG composition with UMPKit Camera Rig "
            f"for job {job_id} (rev {rev}, round {revision_round}, language={resolved_language}) "
            f"matching the locked beats and word_timings, returning strictly one JSON object conforming to output_schema."
        ),
        "context": json.dumps(handoff_context, ensure_ascii=False, separators=(",", ":")),
        "toolsets": [],
        "output_schema": ILLUSTRATOR_OUTPUT_SCHEMA,
    }

    return {
        "mode": "single_profile_multimodal",
        "delegation": delegation,
        "job_id": job_id,
        "rev": rev,
        "revision_round": revision_round,
        "max_revisions": MAX_VISUAL_REVISIONS,
        **handoff_context,
        "delegate_task": delegate_task,
    }


def validate_illustrator_output(
    output: Any,
    *,
    duration_frames: int | None = None,
    style_id: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    """Validate structured Visual Illustrator JSON response before staging composition."""
    expected_keys = set(ILLUSTRATOR_OUTPUT_SCHEMA["required"])
    if not isinstance(output, dict) or set(output) != expected_keys:
        raise DomainError(
            "INVALID_ILLUSTRATOR_OUTPUT",
            "Illustrator output must contain exact keys: html, beats, holds, shots, camera",
        )

    html = output["html"]
    if not isinstance(html, str) or not html.strip():
        raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", "Illustrator html must be non-empty string")
    if len(html.encode("utf-8")) > MAX_COMPOSITION_BYTES:
        raise DomainError("COMPOSITION_TOO_LARGE", f"HTML exceeds {MAX_COMPOSITION_BYTES} UTF-8 bytes")

    for match in _URL_RE.findall(html):
        if match.rstrip("/") != _SVG_NS_URL:
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"External URL forbidden in composition: {match[:120]}")

    if "kit/ump-kit.js" not in html or (
        "window.UMP" not in html and "mountTimeline" not in html and "UMPKit" not in html
    ):
        raise DomainError(
            "INVALID_ILLUSTRATOR_OUTPUT",
            "HTML must reference kit/ump-kit.js and wire timeline via UMPKit/mountTimeline/window.UMP",
        )

    beats = output["beats"]
    if not isinstance(beats, list) or not beats:
        raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", "beats must be a non-empty list")
    norm_beats: list[dict[str, Any]] = []
    allowed_beat_keys = {"id", "start", "end", "verb", "group", "change"}
    for idx, beat in enumerate(beats):
        if not isinstance(beat, dict) or not {"id", "start", "end", "verb"} <= beat.keys() or not beat.keys() <= allowed_beat_keys:
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"beats[{idx}] has invalid keys")
        if not isinstance(beat["id"], str) or not beat["id"].strip():
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"beats[{idx}].id must be non-empty")
        if (
            type(beat["start"]) not in (int, float)
            or type(beat["end"]) not in (int, float)
            or isinstance(beat["start"], bool)
            or isinstance(beat["end"], bool)
            or float(beat["start"]) < 0
            or float(beat["end"]) <= float(beat["start"])
        ):
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"beats[{idx}] start/end bounds invalid")
        if beat["verb"] not in ("cut", "move", "hold"):
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"beats[{idx}].verb must be cut, move, or hold")
        entry = {
            "id": beat["id"].strip(),
            "start": float(beat["start"]),
            "end": float(beat["end"]),
            "verb": beat["verb"],
        }
        if isinstance(beat.get("group"), str) and beat["group"].strip():
            entry["group"] = beat["group"].strip()
        if isinstance(beat.get("change"), str) and beat["change"].strip():
            entry["change"] = beat["change"].strip()
        norm_beats.append(entry)

    holds = output["holds"]
    if not isinstance(holds, list):
        raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", "holds must be a list")
    norm_holds: list[dict[str, Any]] = []
    for idx, hold in enumerate(holds):
        if not isinstance(hold, dict) or set(hold) != {"from", "to", "change"}:
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"holds[{idx}] must have from, to, and change")
        if (
            type(hold["from"]) not in (int, float)
            or type(hold["to"]) not in (int, float)
            or isinstance(hold["from"], bool)
            or isinstance(hold["to"], bool)
            or float(hold["from"]) < 0
            or float(hold["to"]) <= float(hold["from"])
        ):
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"holds[{idx}] timing bounds invalid")
        change = hold["change"]
        if (
            not isinstance(change, str)
            or len(change.strip()) < 8
            or change.strip().lower() in _TRIVIAL_HOLD_CHANGES
        ):
            raise DomainError(
                "INVALID_ILLUSTRATOR_OUTPUT",
                f"holds[{idx}].change must describe real visible in-frame animation (>= 8 chars)",
            )
        norm_holds.append({
            "from": float(hold["from"]),
            "to": float(hold["to"]),
            "change": change.strip(),
        })

    shots = output["shots"]
    if not isinstance(shots, list) or not shots:
        raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", "shots must be a non-empty list")
    for idx, shot in enumerate(shots):
        if (
            not isinstance(shot, dict)
            or type(shot.get("t")) not in (int, float)
            or isinstance(shot.get("t"), bool)
            or float(shot["t"]) < 0
            or not isinstance(shot.get("pose"), str)
            or not shot["pose"].strip()
        ):
            raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", f"shots[{idx}] requires non-negative numeric t and pose")

    cam = output["camera"]
    if (
        not isinstance(cam, dict)
        or set(cam) != {"keys", "cuts"}
        or type(cam.get("keys")) is not int
        or cam["keys"] < 1
        or type(cam.get("cuts")) is not int
        or cam["cuts"] < 0
    ):
        raise DomainError("INVALID_ILLUSTRATOR_OUTPUT", "camera must declare integer keys >= 1 and cuts >= 0")

    warnings: list[str] = []
    if style_id and style_id not in _DARK_STYLE_IDS and (
        "atmosphere('space')" in html or 'atmosphere("space")' in html
    ):
        warnings.append(
            f"Style '{style_id}' uses atmosphere('space') which creates a dark space backdrop; "
            "prefer 'tropical', 'ocean', or 'sky' for bright scenes."
        )
    if isinstance(language, str) and language.strip():
        expected_base = _normalize_lang_code(language)
        if expected_base in ("id", "en"):
            lang_match = _HTML_LANG_RE.search(html)
            if lang_match:
                html_base = _normalize_lang_code(lang_match.group(1))
                if html_base != expected_base:
                    warnings.append(
                        f"HTML lang attribute '{lang_match.group(1)}' mismatches narration language '{expected_base}'."
                    )
    if duration_frames is not None and beats:
        video_s = duration_frames / 30.0
        max_beat_end = max(b["end"] for b in norm_beats)
        if max_beat_end > video_s + 2.0:
            warnings.append(
                f"Beat end ({max_beat_end:.2f}s) exceeds composition duration ({video_s:.2f}s)."
            )
        if video_s >= 20.0:
            for beat in norm_beats:
                span = beat["end"] - beat["start"]
                if span > 15.0:
                    shots_in_beat = sum(
                        1
                        for s in shots
                        if beat["start"] - 1e-6 <= float(s["t"]) < beat["end"] - 1e-6
                    )
                    if shots_in_beat < 2:
                        warnings.append(
                            f"Beat '{beat['id']}' spans {span:.1f}s with {shots_in_beat} shot(s); "
                            "add intermediate shot/reveal cues so contact-sheet tiles do not stall."
                        )

    return {
        "html": html,
        "beats": norm_beats,
        "holds": norm_holds,
        "shots": [dict(s) for s in shots],
        "camera": {"keys": cam["keys"], "cuts": cam["cuts"]},
        "warnings": warnings,
    }


def _build_composition_value_from_existing(
    existing_meta: dict[str, Any],
    composition_meta: dict[str, Any] | None,
    html: str,
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for key in _METADATA_PASS_FIELDS:
        if key in existing_meta and existing_meta[key] is not None:
            merged[key] = existing_meta[key]
    if existing_meta.get("subtitle_mode") != "web":
        merged.pop("subtitle_effect", None)

    if isinstance(existing_meta.get("assets"), list) and existing_meta["assets"]:
        merged["assets"] = [
            {"id": item["id"], "version": item["version"]}
            for item in existing_meta["assets"]
            if isinstance(item, dict) and "id" in item and "version" in item
        ]
    if isinstance(existing_meta.get("audio_tracks"), list) and existing_meta["audio_tracks"]:
        merged["audio_tracks"] = [
            {k: track[k] for k in _AUDIO_TRACK_REF_KEYS}
            for track in existing_meta["audio_tracks"]
            if isinstance(track, dict) and all(k in track for k in _AUDIO_TRACK_REF_KEYS)
        ]

    if composition_meta is not None:
        if not isinstance(composition_meta, dict):
            raise DomainError("INVALID_PAYLOAD", "composition_meta must be an object")
        for key, val in composition_meta.items():
            if key == "html":
                raise DomainError("INVALID_PAYLOAD", "composition_meta cannot override html")
            merged[key] = val

    merged["html"] = html
    required_meta = ("width", "height", "fps", "duration_frames", "audio_enabled", "subtitles_enabled")
    missing = [k for k in required_meta if k not in merged]
    if missing:
        raise DomainError(
            "INVALID_COMPOSITION",
            f"composition_meta is missing required field(s): {', '.join(missing)}",
        )
    return validate_composition(merged)


def apply_illustrator_output(
    store: JobStore,
    job_id: str,
    rev: int,
    output: Any,
    *,
    hermes_home: Path | str,
    composition_meta: dict[str, Any] | None = None,
    revision_round: int = 0,
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Validate Visual Illustrator JSON, persist composition via write_composition, and save visual plan sidecar."""
    delegation = inspect_delegation_config(hermes_home, configured_providers=configured_providers)
    if type(revision_round) is not int or revision_round < 0:
        raise DomainError("INVALID_PAYLOAD", "revision_round must be a non-negative integer")
    if revision_round > MAX_VISUAL_REVISIONS:
        raise DomainError(
            "VISUAL_REVISION_LIMIT_EXCEEDED",
            f"Visual Illustrator loop is capped at {MAX_VISUAL_REVISIONS} revisions (got {revision_round}).",
        )

    current = store.get(job_id)
    if current["rev"] != rev:
        raise DomainError("STALE_REVISION", f"expected {current['rev']}")
    payload = store.get_revision_payload(job_id, rev)
    existing_comp = payload.get("composition") if isinstance(payload.get("composition"), dict) else {}
    existing_meta = existing_comp.get("metadata") if isinstance(existing_comp.get("metadata"), dict) else {}

    eff_style = (
        composition_meta.get("style_id") if isinstance(composition_meta, dict) and composition_meta.get("style_id")
        else existing_meta.get("style_id") or payload.get("style_id")
    )
    eff_frames = (
        composition_meta.get("duration_frames") if isinstance(composition_meta, dict) and composition_meta.get("duration_frames")
        else existing_meta.get("duration_frames")
    )
    handoff_sidecar = _load_handoff_sidecar(store, job_id, rev)
    prev_plan = _load_plan_sidecar(store, job_id, rev) if handoff_sidecar is None else None
    eff_language = (
        handoff_sidecar.get("language")
        if handoff_sidecar is not None
        else (prev_plan.get("language") if prev_plan is not None else None)
    )
    eff_handoff_beats = (
        handoff_sidecar.get("beats")
        if handoff_sidecar is not None and isinstance(handoff_sidecar.get("beats"), list)
        else (
            prev_plan.get("handoff_beats")
            if prev_plan is not None and isinstance(prev_plan.get("handoff_beats"), list)
            else []
        )
    )

    validated = validate_illustrator_output(
        output,
        duration_frames=eff_frames if type(eff_frames) is int else None,
        style_id=eff_style if isinstance(eff_style, str) else None,
        language=eff_language if isinstance(eff_language, str) else None,
    )
    composition_value = _build_composition_value_from_existing(
        existing_meta,
        composition_meta,
        validated["html"],
    )
    written = store.write_composition(job_id, rev, composition_value)
    new_rev = written["rev"]
    plan_doc = {
        "job_id": job_id,
        "rev": new_rev,
        "revision_round": revision_round,
        "delegation": {
            "mode": delegation["mode"],
            "provider": delegation["provider"],
            "model": delegation["model"],
        },
        "language": eff_language,
        "handoff_beats": eff_handoff_beats,
        "html_sha256": hashlib.sha256(validated["html"].encode("utf-8")).hexdigest(),
        "beats": validated["beats"],
        "holds": validated["holds"],
        "shots": validated["shots"],
        "camera": validated["camera"],
        "warnings": validated["warnings"],
    }
    plan_path = _subagent_dir(store, job_id) / f"plan-rev-{new_rev}.json"
    _write_private_json(plan_path, plan_doc)
    return {**written, "visual_plan": plan_doc, "warnings": validated["warnings"]}


def _load_plan_sidecar(store: JobStore, job_id: str, rev: int) -> dict[str, Any] | None:
    plan_path = store.root / "jobs" / job_id / "subagent" / f"plan-rev-{rev}.json"
    if not plan_path.is_file():
        return None
    try:
        doc = json.loads(plan_path.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def _select_critical_timestamps_ms(
    duration_ms: float,
    *,
    beats: list[dict[str, Any]],
    holds: list[dict[str, Any]],
    dead_zones: list[dict[str, Any]],
) -> list[int]:
    max_ms = max(0, int(math.floor(duration_ms)) - 1)
    candidates: list[int] = [0]

    if len(beats) >= 2 and type(beats[1].get("start")) in (int, float):
        candidates.append(int(round(float(beats[1]["start"]) * 1000.0)))
    elif max_ms > 0:
        candidates.append(int(round(max_ms * 0.25)))

    if dead_zones:
        dz0 = dead_zones[0]
        candidates.append(int(round(((float(dz0["from"]) + float(dz0["to"])) * 0.5) * 1000.0)))
    elif holds:
        longest = max(holds, key=lambda item: float(item["to"]) - float(item["from"]))
        candidates.append(int(round(((float(longest["from"]) + float(longest["to"])) * 0.5) * 1000.0)))
    elif max_ms > 0:
        candidates.append(int(round(max_ms * 0.55)))

    if len(dead_zones) >= 2:
        dz1 = dead_zones[1]
        candidates.append(int(round(((float(dz1["from"]) + float(dz1["to"])) * 0.5) * 1000.0)))
    elif max_ms > 0:
        candidates.append(int(round(max_ms * 0.85)))

    picked: list[int] = []
    for raw_ms in candidates:
        clamped = max(0, min(max_ms, int(raw_ms)))
        if clamped not in picked:
            picked.append(clamped)
        if len(picked) == 4:
            break
    return picked


def _extract_frame_png(
    video_path: Path,
    clock: list,
    at_ms: int,
    out_png: Path,
) -> Path:
    frame_index = max(0, bisect_right(clock, at_ms) - 1)
    cmd = [
        "ffmpeg",
        "-xerror",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(video_path),
        "-map",
        "0:v:0",
        "-vf",
        f"select=eq(n\\,{frame_index}),scale=540:-2",
        "-frames:v",
        "1",
        "-threads",
        "1",
        str(out_png),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0 or not out_png.is_file():
        raise DomainError("CRITICAL_FRAME_EXTRACT_FAILED", proc.stderr.strip()[:200] or f"failed frame {frame_index}")
    os.chmod(out_png, 0o600)
    return out_png


def build_critic_handoff(
    store: JobStore,
    job_id: str,
    rev: int,
    artifact_row: dict[str, Any],
    *,
    hermes_home: Path | str,
    holds: list[dict[str, Any]] | None = None,
    beats: list[dict[str, Any]] | None = None,
    revision_round: int | None = None,
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Build contact sheet + critical frames + camera-drift static audit for Visual Critic."""
    delegation = inspect_delegation_config(hermes_home, configured_providers=configured_providers)
    if artifact_row.get("kind") not in ("preview", "final"):
        raise DomainError("INVALID_ARTIFACT", "Visual Critic requires a preview or final video artifact")

    video_path = Path(artifact_row["path"]).resolve()
    if not video_path.is_file():
        raise DomainError("NOT_FOUND", "artifact video missing")

    artifact_id = artifact_row["id"]
    art_rev = int(artifact_row.get("rev") or rev)
    if art_rev != rev:
        raise DomainError("INVALID_ARTIFACT", f"artifact {artifact_id} belongs to rev {art_rev}, expected rev {rev}")
    plan_sidecar = _load_plan_sidecar(store, job_id, art_rev) or _load_plan_sidecar(store, job_id, rev)
    resolved_holds = holds if holds is not None else (plan_sidecar.get("holds", []) if plan_sidecar else [])
    resolved_beats = beats if beats is not None else (plan_sidecar.get("beats", []) if plan_sidecar else [])
    narrative_beats = (
        beats
        if beats is not None
        else (
            plan_sidecar.get("handoff_beats")
            if plan_sidecar and isinstance(plan_sidecar.get("handoff_beats"), list) and plan_sidecar["handoff_beats"]
            else resolved_beats
        )
    )
    payload = store.get_revision_payload(job_id, art_rev)
    expected_language = (
        plan_sidecar.get("language")
        if plan_sidecar and isinstance(plan_sidecar.get("language"), str) and plan_sidecar["language"].strip()
        else _resolve_narration_language(None, narrative_beats, payload)
    )
    resolved_round = revision_round if revision_round is not None else (int(plan_sidecar.get("revision_round", 0)) if plan_sidecar else 0)

    raw_audit = quality.measure_static_seconds(video_path, declared_holds=None)
    hold_aware_audit = quality.summarize_static_windows(
        raw_audit["windows"],
        sample_fps=raw_audit["sample_fps"],
        declared_holds=resolved_holds,
    )
    hold_aware_audit["frame_count"] = raw_audit["frame_count"]

    clock, duration_dec = reference._probe(video_path)
    duration_ms = float(duration_dec)
    max_ms = max(0, int(math.floor(duration_ms)) - 1)
    tile_target = 12 if duration_ms > 60_000.0 else 9
    if max_ms == 0:
        sheet_times = [0]
    else:
        raw_tiles = [int(round((i / max(1, tile_target - 1)) * max_ms)) for i in range(tile_target)]
        sheet_times = []
        for ts in raw_tiles:
            clamped = max(0, min(max_ms, ts))
            if not sheet_times or clamped != sheet_times[-1]:
                sheet_times.append(clamped)

    workspace = _subagent_dir(store, job_id) / f"critic-rev-{art_rev}-{artifact_id}"
    workspace.mkdir(parents=True, mode=0o700, exist_ok=True)
    sheet_dir = workspace / "contact_sheet"
    reference.make_contact_sheet(video_path, sheet_times, sheet_dir)
    sheet_png = sheet_dir / "sheet.png"
    if sheet_png.is_file():
        os.chmod(sheet_png, 0o600)

    critical_times = _select_critical_timestamps_ms(
        duration_ms,
        beats=resolved_beats,
        holds=resolved_holds,
        dead_zones=hold_aware_audit.get("suspect_dead_zones", []),
    )
    critical_frames: list[dict[str, Any]] = []
    images: list[str] = [str(sheet_png)]
    for idx, ts_ms in enumerate(critical_times, start=1):
        out_png = workspace / f"frame_{idx:02d}.png"
        _extract_frame_png(video_path, clock, ts_ms, out_png)
        images.append(str(out_png))
        critical_frames.append({"at_ms": ts_ms, "path": str(out_png)})

    assert len(images) <= MAX_CRITIC_IMAGES
    artifact_sha256 = hashlib.sha256(video_path.read_bytes()).hexdigest()
    static_audit = {
        "raw": {
            "status": raw_audit["status"],
            "median_change_ratio": raw_audit["median_change_ratio"],
            "median_content_change_ratio": raw_audit["median_content_change_ratio"],
            "static_seconds": raw_audit["static_seconds"],
            "longest_static_streak": raw_audit["longest_static_streak"],
            "camera_only_seconds": raw_audit["camera_only_seconds"],
            "suspect_dead_zones": raw_audit["suspect_dead_zones"],
        },
        "hold_aware": {
            "status": hold_aware_audit["status"],
            "median_change_ratio": hold_aware_audit["median_change_ratio"],
            "median_content_change_ratio": hold_aware_audit["median_content_change_ratio"],
            "static_seconds": hold_aware_audit["static_seconds"],
            "longest_static_streak": hold_aware_audit["longest_static_streak"],
            "camera_only_seconds": hold_aware_audit["camera_only_seconds"],
            "suspect_dead_zones": hold_aware_audit["suspect_dead_zones"],
        },
    }
    _write_private_json(workspace / "static_audit.json", static_audit)

    handoff_context = {
        "job_id": job_id,
        "rev": art_rev,
        "artifact_id": artifact_id,
        "artifact_sha256": artifact_sha256,
        "revision_round": resolved_round,
        "max_revisions": MAX_VISUAL_REVISIONS,
        "duration_ms": round(duration_ms, 2),
        "expected_language": expected_language,
        "beats": narrative_beats,
        "sheet_timestamps_ms": sheet_times,
        "static_audit": static_audit,
        "declared_holds": resolved_holds,
        "critical_frames": [{"label": Path(cf["path"]).name, "at_ms": cf["at_ms"]} for cf in critical_frames],
        "rules": [
            "Inspect actual attached images (sheet.png + frame_01..frame_04.png) with vision.",
            "Set vision_mode='multimodal_pixels' ONLY if you saw pixels; otherwise return 'path_hint_only'.",
            "Cross-check static_audit.hold_aware.suspect_dead_zones and camera_only_seconds against images; flag repeated/near-identical consecutive tiles in dead_zones.",
            f"Check language consistency: flag any on-canvas label/header whose language differs from '{expected_language}' in language_mismatches.",
            "Check subtitle/narration sync on every contact-sheet tile against sheet_timestamps_ms & beats[]; flag premature reveals or stale lagged diagrams in sync_issues.",
            "Check mobile legibility: flag label-vs-illustration-stroke collisions in overlaps and >4 labels/shot or <22px micro-text in legibility_issues.",
            "Check atmospheric contrast: flag flat pale backgrounds that wash out luminous climaxes in contrast_issues.",
            "NEVER emit html, code, patch, or script — return structured visual findings only.",
        ],
    }
    _write_private_json(workspace / "handoff.json", handoff_context)

    delegate_task = {
        "role": "visual-critic",
        "goal": (
            f"Inspect rendered portrait video artifacts (contact sheet + critical frames + static_audit) "
            f"for job {job_id} (rev {art_rev}, artifact {artifact_id}) and return strict JSON verdict."
        ),
        "context": json.dumps(handoff_context, ensure_ascii=False, separators=(",", ":")),
        "images": images,
        "toolsets": [],
        "output_schema": CRITIC_OUTPUT_SCHEMA,
    }

    return {
        "mode": "single_profile_multimodal",
        "delegation": delegation,
        "job_id": job_id,
        "rev": art_rev,
        "artifact_id": artifact_id,
        "artifact_sha256": artifact_sha256,
        "revision_round": resolved_round,
        "max_revisions": MAX_VISUAL_REVISIONS,
        "workspace": str(workspace),
        "images": images,
        "expected_language": expected_language,
        "sheet_timestamps_ms": sheet_times,
        "critical_timestamps_ms": critical_times,
        "static_audit": static_audit,
        "declared_holds": resolved_holds,
        "delegate_task": delegate_task,
    }


def _find_preview_run(store: JobStore, job_id: str, rev: int, artifact_id: str) -> dict[str, Any] | None:
    try:
        with store._db() as db:
            row = db.execute(
                "SELECT run_id, rev, target, status FROM runs WHERE job_id=? AND artifact_id=? ORDER BY rowid DESC LIMIT 1",
                (job_id, artifact_id),
            ).fetchone()
            return dict(row) if row is not None else None
    except Exception:
        return None


def evaluate_critic_report(
    store: JobStore,
    job_id: str,
    rev: int,
    artifact_row: dict[str, Any],
    report: Any,
    *,
    hermes_home: Path | str,
    revision_round: int | None = None,
    configured_providers: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Enforce vision guard, forbid critic HTML writes, bind provenance review, and route next loop step."""
    delegation = inspect_delegation_config(hermes_home, configured_providers=configured_providers)
    if not isinstance(report, dict):
        raise DomainError("INVALID_CRITIC_REPORT", "Visual Critic report must be a JSON object")

    forbidden = sorted(set(report) & _FORBIDDEN_CODE_KEYS)
    if forbidden:
        raise DomainError(
            "CRITIC_CODE_FORBIDDEN",
            f"Visual Critic must never write or patch code ({', '.join(forbidden)} forbidden)",
        )

    required_keys = set(CRITIC_OUTPUT_SCHEMA["required"])
    allowed_keys = set(CRITIC_OUTPUT_SCHEMA["properties"])
    report_keys = set(report)
    if not required_keys <= report_keys or not report_keys <= allowed_keys:
        raise DomainError(
            "INVALID_CRITIC_REPORT",
            f"Visual Critic report requires {', '.join(sorted(required_keys))} (only allowed optional keys: {', '.join(sorted(allowed_keys - required_keys))})",
        )

    vision_mode = report.get("vision_mode")
    if vision_mode != "multimodal_pixels":
        raise DomainError(
            "CRITIC_VISION_UNAVAILABLE",
            f"Delegation model ({delegation['provider']}:{delegation['model']}) reported vision_mode='{vision_mode}'. "
            "Opsi A requires a vision-capable multimodal model that actually inspects pixels.",
        )

    frame_obs = report.get("frame_observations")
    if not isinstance(frame_obs, list) or len(frame_obs) < 2:
        raise DomainError(
            "CRITIC_VISION_UNAVAILABLE",
            "Visual Critic must inspect pixels and provide at least 2 frame_observations with concrete visual_evidence",
        )
    normalized_obs: list[dict[str, str]] = []
    for idx, obs in enumerate(frame_obs):
        if not isinstance(obs, dict) or set(obs) != {"frame", "visual_evidence"}:
            raise DomainError("INVALID_CRITIC_REPORT", f"frame_observations[{idx}] requires frame and visual_evidence")
        frame_lbl = obs["frame"]
        evidence = obs["visual_evidence"]
        if not isinstance(frame_lbl, str) or not frame_lbl.strip():
            raise DomainError("INVALID_CRITIC_REPORT", f"frame_observations[{idx}].frame must be non-empty")
        if _is_path_only_or_blind_evidence(evidence):
            raise DomainError(
                "CRITIC_VISION_UNAVAILABLE",
                f"frame_observations[{idx}] indicates path-hint / path-only / non-vision fallback instead of pixel inspection.",
            )
        normalized_obs.append({"frame": frame_lbl.strip(), "visual_evidence": evidence.strip()})

    if report.get("static_audit_reviewed") is not True:
        raise DomainError("INVALID_CRITIC_REPORT", "static_audit_reviewed must be true")

    verdict = report.get("verdict")
    if verdict not in ("accept", "reject"):
        raise DomainError("INVALID_CRITIC_REPORT", "verdict must be 'accept' or 'reject'")

    dead_zones = report["dead_zones"]
    overlaps = report["overlaps"]
    contrast_issues = report["contrast_issues"]
    must_fix = report["must_fix"]
    evidence_frames = report["evidence_frames"]
    language_mismatches = report.get("language_mismatches", [])
    sync_issues = report.get("sync_issues", [])
    legibility_issues = report.get("legibility_issues", [])

    if (
        not isinstance(dead_zones, list)
        or not isinstance(overlaps, list)
        or not isinstance(contrast_issues, list)
        or not isinstance(must_fix, list)
        or not isinstance(evidence_frames, list)
        or not isinstance(language_mismatches, list)
        or not isinstance(sync_issues, list)
        or not isinstance(legibility_issues, list)
    ):
        raise DomainError(
            "INVALID_CRITIC_REPORT",
            "dead_zones, overlaps, contrast_issues, must_fix, evidence_frames, and optional issue lists must be lists",
        )

    for idx, item in enumerate(language_mismatches):
        if (
            not isinstance(item, dict)
            or set(item) != {"frame", "found_text", "expected_language"}
            or any(not isinstance(item.get(k), str) or not item[k].strip() for k in ("frame", "found_text", "expected_language"))
        ):
            raise DomainError("INVALID_CRITIC_REPORT", f"language_mismatches[{idx}] requires frame, found_text, and expected_language")
    for idx, item in enumerate(sync_issues):
        if (
            not isinstance(item, dict)
            or set(item) != {"frame", "subtitle_or_beat", "visual_mismatch"}
            or any(not isinstance(item.get(k), str) or not item[k].strip() for k in ("frame", "subtitle_or_beat", "visual_mismatch"))
        ):
            raise DomainError("INVALID_CRITIC_REPORT", f"sync_issues[{idx}] requires frame, subtitle_or_beat, and visual_mismatch")
    for idx, item in enumerate(legibility_issues):
        if (
            not isinstance(item, dict)
            or set(item) != {"frame", "detail"}
            or any(not isinstance(item.get(k), str) or not item[k].strip() for k in ("frame", "detail"))
        ):
            raise DomainError("INVALID_CRITIC_REPORT", f"legibility_issues[{idx}] requires frame and detail")

    if any(not isinstance(item, str) or not item.strip() for item in must_fix):
        raise DomainError("INVALID_CRITIC_REPORT", "must_fix entries must be non-empty strings")
    if any(
        type(item) not in (int, float) or isinstance(item, bool) or not math.isfinite(float(item)) or float(item) < 0
        for item in evidence_frames
    ):
        raise DomainError("INVALID_CRITIC_REPORT", "evidence_frames must contain finite non-negative numbers")

    if verdict == "reject" and not must_fix:
        raise DomainError("INVALID_CRITIC_REPORT", "verdict='reject' requires at least one concrete must_fix instruction")
    if verdict == "accept" and (
        dead_zones or overlaps or contrast_issues or language_mismatches or sync_issues or legibility_issues or must_fix
    ):
        raise DomainError(
            "INVALID_CRITIC_REPORT",
            "verdict='accept' cannot contain dead_zones, overlaps, contrast_issues, language_mismatches, sync_issues, legibility_issues, or must_fix",
        )

    art_rev = int(artifact_row.get("rev") or rev)
    if art_rev != rev:
        raise DomainError("INVALID_ARTIFACT", f"artifact {artifact_row['id']} belongs to rev {art_rev}, expected rev {rev}")
    plan_sidecar = _load_plan_sidecar(store, job_id, art_rev) or _load_plan_sidecar(store, job_id, rev)
    resolved_round = (
        revision_round
        if revision_round is not None
        else (int(plan_sidecar.get("revision_round", 0)) if plan_sidecar else 0)
    )
    if type(resolved_round) is not int or resolved_round < 0 or resolved_round > MAX_VISUAL_REVISIONS:
        raise DomainError("INVALID_PAYLOAD", f"revision_round must be 0..{MAX_VISUAL_REVISIONS}")

    feedback_block = None
    if verdict == "accept":
        next_action = "proceed_to_approval"
        next_revision_round = None
    elif resolved_round < MAX_VISUAL_REVISIONS:
        next_action = "revise_with_illustrator"
        next_revision_round = resolved_round + 1
        feedback_block = {
            "dead_zones": dead_zones,
            "overlaps": overlaps,
            "contrast_issues": contrast_issues,
            "language_mismatches": language_mismatches,
            "sync_issues": sync_issues,
            "legibility_issues": legibility_issues,
            "must_fix": [item.strip() for item in must_fix],
            "evidence_frames": [float(ts) for ts in evidence_frames],
        }
    else:
        next_action = "escalate_to_operator"
        next_revision_round = None
        feedback_block = {
            "dead_zones": dead_zones,
            "overlaps": overlaps,
            "contrast_issues": contrast_issues,
            "language_mismatches": language_mismatches,
            "sync_issues": sync_issues,
            "legibility_issues": legibility_issues,
            "must_fix": [item.strip() for item in must_fix],
            "evidence_frames": [float(ts) for ts in evidence_frames],
        }

    artifact_id = artifact_row["id"]
    video_path = Path(artifact_row["path"]).resolve()
    artifact_sha256 = hashlib.sha256(video_path.read_bytes()).hexdigest()
    run_row = _find_preview_run(store, job_id, art_rev, artifact_id)
    run_id = run_row["run_id"] if run_row else artifact_id
    binding = {
        "job_id": job_id,
        "rev": int(run_row["rev"]) if run_row else art_rev,
        "run_id": run_id,
        "artifact_sha256": artifact_sha256,
    }
    reviewer_tag = f"{delegation['provider']}:{delegation['model']}"
    motion_failed = bool(dead_zones)
    visual_failed = bool(overlaps or contrast_issues or legibility_issues or (verdict == "reject" and not dead_zones))
    editorial_failed = bool(
        language_mismatches
        or sync_issues
        or (verdict == "reject" and not (dead_zones or overlaps or contrast_issues or legibility_issues))
    )

    checks = [
        {
            "category": "technical",
            "criterion": "artifact_sha256_bound",
            "status": "pass",
            "evidence_refs": [f"artifact:{artifact_id}"],
        },
        {
            "category": "motion",
            "criterion": "static_and_camera_drift_audit",
            "status": "fail" if motion_failed else "pass",
            "evidence_refs": [f"static_audit:rev:{binding['rev']}"],
        },
        {
            "category": "visual",
            "criterion": "multimodal_visual_critic",
            "status": "fail" if visual_failed else "pass",
            "evidence_refs": [f"critic:rev:{binding['rev']}"],
        },
        {
            "category": "editorial",
            "criterion": "visual_critic_audit",
            "status": "fail" if editorial_failed else "pass",
            "evidence_refs": [f"critic:rev:{binding['rev']}"],
        },
    ]
    observations = [
        {
            "shot": obs["frame"],
            "time_ms": int(round(float(evidence_frames[idx]) * 1000.0)) if idx < len(evidence_frames) else 0,
            "intent": "visual quality and motion continuity",
            "actual": obs["visual_evidence"],
            "severity": "major" if verdict == "reject" else "minor",
            "repair": must_fix[0].strip() if (verdict == "reject" and must_fix) else None,
            "status": "fail" if verdict == "reject" else "pass",
            "reviewer": reviewer_tag,
            "observation_type": "visual_critic",
            "evidence_refs": [f"critic:frame:{idx}"],
        }
        for idx, obs in enumerate(normalized_obs)
    ]

    quality_review = quality.build_review(binding, checks, observations)
    current = store.get(job_id)
    if (
        run_row is not None
        and run_row.get("target") == "preview"
        and run_row.get("status") == "finished"
        and binding["rev"] == current["rev"]
    ):
        quality_review = store.record_quality_review(quality_review)

    persisted_doc = {
        "job_id": job_id,
        "rev": binding["rev"],
        "artifact_id": artifact_id,
        "revision_round": resolved_round,
        "next_action": next_action,
        "next_revision_round": next_revision_round,
        "report": report,
        "quality_review": quality_review,
    }
    report_path = _subagent_dir(store, job_id) / f"critic-report-rev-{binding['rev']}-{artifact_id}.json"
    _write_private_json(report_path, persisted_doc)

    return {
        "mode": "single_profile_multimodal",
        "delegation": delegation,
        "job_id": job_id,
        "rev": binding["rev"],
        "artifact_id": artifact_id,
        "verdict": verdict,
        "revision_round": resolved_round,
        "max_revisions": MAX_VISUAL_REVISIONS,
        "next_action": next_action,
        "next_revision_round": next_revision_round,
        "revision_feedback": feedback_block,
        "quality_review": quality_review,
    }
