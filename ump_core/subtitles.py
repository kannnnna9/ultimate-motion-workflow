from __future__ import annotations

import copy
import json
import math
import re
import unicodedata
from collections.abc import Mapping
from typing import Any

from .audio import validate_speech_timeline


MOBILE_ASS_STYLE = {
    "font_name": "DejaVu Sans",
    "font_size": 56,
    "bold": True,
    "outline": 3.0,
    "shadow": 0.0,
    "margin_l": 64,
    "margin_r": 64,
    "margin_v": 230,
    "max_words_per_cue": 5,
    "anchor": "bottom-center",
}
_STYLE_FIELDS = frozenset(MOBILE_ASS_STYLE)

DEFAULT_KARAOKE_STYLE: dict[str, Any] = {
    "theme": "default",
    "font_name": "Montserrat",
    "font_fallback": ["Inter", "Liberation Sans", "DejaVu Sans", "sans-serif"],
    "font_size": 54,
    "bold": True,
    "outline": 2.0,
    "shadow": 0.0,
    "margin_l": 64,
    "margin_r": 64,
    "margin_v": 230,
    "max_words_per_cue": 5,
    "anchor": "bottom-center",
    "inactive_color": "#FFFFFF",
    "active_color": "#FE7945",
    "outline_color": "#000000",
    "pill_bg": "rgba(11, 15, 25, 0.78)",
    "pill_border": "rgba(255, 255, 255, 0.16)",
    "pill_border_width": 2,
    "pill_radius": 24,
    "pill_pad_x": 30,
    "pill_pad_y": 16,
    "pill_blur": 12,
    "pill_shadow": "0 12px 32px rgba(0, 0, 0, 0.34)",
    "active_scale": 1.1,
    "active_bg": "transparent",
    "pause_bridge_ms": 220,
    "word_bridge_ms": 0,
}

KARAOKE_STYLE_THEMES: dict[str, dict[str, Any]] = {
    "flat-vector": {
        "pill_bg": "rgba(21, 20, 51, 0.92)",
        "pill_border": "rgba(255, 255, 255, 0.20)",
        "pill_border_width": 2,
        "pill_radius": 24,
        "pill_blur": 0,
        "pill_shadow": "none",
        "inactive_color": "#FFF6E9",
        "active_color": "#FFC62B",
    },
    "dark-editorial": {
        "pill_bg": "rgba(16, 26, 34, 0.84)",
        "pill_border": "rgba(242, 239, 230, 0.20)",
        "pill_radius": 20,
        "pill_blur": 14,
        "inactive_color": "#F2EFE6",
        "active_color": "#FF7A45",
    },
    "minimal-explainer": {
        "pill_bg": "rgba(24, 33, 43, 0.88)",
        "pill_border": "rgba(255, 255, 255, 0.18)",
        "pill_radius": 18,
        "pill_blur": 10,
        "inactive_color": "#F4F0E8",
        "active_color": "#5CE1D6",
    },
    "kinetic-bold": {
        "pill_bg": "rgba(11, 11, 11, 0.92)",
        "pill_border": "#FFE500",
        "pill_border_width": 3,
        "pill_radius": 12,
        "pill_blur": 0,
        "pill_shadow": "4px 4px 0 #FFE500",
        "inactive_color": "#FAF7F0",
        "active_color": "#FFE500",
    },
    "halftone-dossier": {
        "font_name": "Georgia",
        "font_fallback": ["Liberation Serif", "DejaVu Serif", "serif"],
        "pill_bg": "rgba(26, 26, 46, 0.94)",
        "pill_border": "#F2C14E",
        "pill_border_width": 2,
        "pill_radius": 6,
        "pill_blur": 0,
        "pill_shadow": "5px 5px 0 #2E4DA7",
        "inactive_color": "#F2E6D0",
        "active_color": "#F2C14E",
    },
    "bauhaus": {
        "pill_bg": "#111111",
        "pill_border": "#F2B705",
        "pill_border_width": 3,
        "pill_radius": 0,
        "pill_blur": 0,
        "pill_shadow": "none",
        "inactive_color": "#F1E9DA",
        "active_color": "#F2B705",
    },
    "cyber-hud": {
        "font_name": "JetBrains Mono",
        "font_fallback": ["Liberation Mono", "DejaVu Sans Mono", "monospace"],
        "pill_bg": "rgba(4, 20, 26, 0.88)",
        "pill_border": "rgba(0, 229, 255, 0.68)",
        "pill_border_width": 2,
        "pill_radius": 6,
        "pill_blur": 8,
        "pill_shadow": "0 0 18px rgba(0, 229, 255, 0.28)",
        "inactive_color": "#E0FBFF",
        "active_color": "#FF6A00",
    },
    "aurora-glass": {
        "pill_bg": "rgba(12, 16, 38, 0.68)",
        "pill_border": "rgba(255, 255, 255, 0.28)",
        "pill_border_width": 2,
        "pill_radius": 28,
        "pill_blur": 20,
        "pill_shadow": "0 12px 32px rgba(7, 10, 24, 0.45)",
        "inactive_color": "#EEF2FF",
        "active_color": "#3FC8E4",
    },
    "synthwave": {
        "pill_bg": "rgba(16, 6, 48, 0.86)",
        "pill_border": "rgba(34, 211, 238, 0.70)",
        "pill_border_width": 2,
        "pill_radius": 16,
        "pill_blur": 10,
        "pill_shadow": "0 0 20px rgba(255, 45, 149, 0.35)",
        "inactive_color": "#F3E9FF",
        "active_color": "#FF2D95",
    },
    "isometric": {
        "pill_bg": "rgba(42, 35, 64, 0.90)",
        "pill_border": "rgba(255, 255, 255, 0.20)",
        "pill_radius": 18,
        "pill_blur": 10,
        "pill_shadow": "6px 6px 0 rgba(158, 146, 196, 0.70)",
        "inactive_color": "#FFFFFF",
        "active_color": "#FF8A65",
    },
    "line-art": {
        "font_name": "Georgia",
        "font_fallback": ["Liberation Serif", "DejaVu Serif", "serif"],
        "pill_bg": "rgba(11, 19, 32, 0.86)",
        "pill_border": "rgba(233, 215, 165, 0.48)",
        "pill_radius": 16,
        "pill_blur": 10,
        "pill_shadow": "none",
        "inactive_color": "#F5EEDC",
        "active_color": "#E9D7A5",
    },
    "liquid": {
        "pill_bg": "rgba(36, 18, 51, 0.86)",
        "pill_border": "rgba(255, 237, 213, 0.25)",
        "pill_radius": 28,
        "pill_blur": 14,
        "inactive_color": "#FFEDD5",
        "active_color": "#FF7A3D",
    },
    "morph": {
        "pill_bg": "rgba(18, 18, 28, 0.86)",
        "pill_border": "rgba(123, 92, 255, 0.55)",
        "pill_radius": 24,
        "pill_blur": 12,
        "inactive_color": "#F3F2EE",
        "active_color": "#22C9A6",
    },
    "paperclip": {
        "pill_bg": "rgba(38, 49, 59, 0.90)",
        "pill_border": "rgba(255, 255, 255, 0.24)",
        "pill_radius": 18,
        "pill_blur": 10,
        "inactive_color": "#FFFFFF",
        "active_color": "#FF5A36",
    },
    "pixel": {
        "font_name": "JetBrains Mono",
        "font_fallback": ["Liberation Mono", "DejaVu Sans Mono", "monospace"],
        "pill_bg": "#1A142B",
        "pill_border": "#F4F1E8",
        "pill_border_width": 3,
        "pill_radius": 0,
        "pill_blur": 0,
        "pill_shadow": "4px 4px 0 #FF3D7F",
        "inactive_color": "#F4F1E8",
        "active_color": "#FFC857",
    },
    "cel-boil": {
        "font_name": "Georgia",
        "font_fallback": ["Liberation Serif", "DejaVu Serif", "serif"],
        "pill_bg": "rgba(26, 21, 18, 0.90)",
        "pill_border": "#F4B942",
        "pill_border_width": 3,
        "pill_radius": 14,
        "pill_blur": 0,
        "pill_shadow": "4px 4px 0 #E8462F",
        "inactive_color": "#F2E7D3",
        "active_color": "#F4B942",
    },
    "collage": {
        "font_name": "Georgia",
        "font_fallback": ["Liberation Serif", "DejaVu Serif", "serif"],
        "pill_bg": "rgba(20, 18, 16, 0.92)",
        "pill_border": "#F4EEDF",
        "pill_border_width": 2,
        "pill_radius": 4,
        "pill_blur": 0,
        "pill_shadow": "5px 5px 0 #C1272D",
        "inactive_color": "#F4EEDF",
        "active_color": "#D99B26",
    },
    "csw-transit-editorial": {
        "pill_bg": "rgba(18, 79, 140, 0.92)",
        "pill_border": "#E7B93D",
        "pill_border_width": 2,
        "pill_radius": 18,
        "pill_blur": 8,
        "inactive_color": "#FFFFFF",
        "active_color": "#E7B93D",
    },
    "webgl-3d-stage": {
        "pill_bg": "rgba(7, 11, 20, 0.84)",
        "pill_border": "rgba(255, 122, 47, 0.55)",
        "pill_radius": 22,
        "pill_blur": 14,
        "inactive_color": "#F6F1E7",
        "active_color": "#FF7A2F",
    },
    "botanical-paper": {
        "font_name": "Georgia",
        "font_fallback": ["Liberation Serif", "DejaVu Serif", "serif"],
        "pill_bg": "rgba(29, 43, 36, 0.90)",
        "pill_border": "rgba(217, 164, 65, 0.55)",
        "pill_radius": 18,
        "pill_blur": 6,
        "inactive_color": "#F7F4EC",
        "active_color": "#D9A441",
    },
}

_KARAOKE_FIELDS = frozenset(DEFAULT_KARAOKE_STYLE)
_FONT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,63}\Z")
_THEME_NAME = re.compile(r"[a-z][a-z0-9_-]{0,47}\Z")
_COLOR_VALUE = re.compile(
    r"(?:transparent|#[0-9A-Fa-f]{6}|rgba\(\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*"
    r"(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*"
    r"(?:0(?:\.\d+)?|1(?:\.0+)?)\s*\))\Z"
)
_SHADOW_VALUE = re.compile(
    r"(?:none|(?:0|-?\d{1,2}px)\s+(?:0|-?\d{1,2}px)\s+(?:0|\d{1,2}px)(?:\s+(?:0|-?\d{1,2}px))?\s+"
    r"(?:#[0-9A-Fa-f]{6}|rgba\(\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*"
    r"(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*,\s*"
    r"(?:0(?:\.\d+)?|1(?:\.0+)?)\s*\)))\Z"
)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_MAX_ASS_DIMENSION = 8192
_MAX_CUE_GAP_MS = 600
_SENTENCE_END = frozenset(".!?…")
_CLOSING_PUNCTUATION = "\"'’”)]}»"
_WORD_JOINER = "\u2060"


def _integer(value: Any, field: str, *, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{field} must be an integer between {minimum} and {maximum}")
    return value


def _finite_number(value: Any, field: str, *, minimum: float, maximum: float) -> float:
    if type(value) is int:
        try:
            number = float(value)
        except OverflowError as exc:
            raise ValueError(f"{field} must be a finite number") from exc
    elif type(value) is float and math.isfinite(value):
        number = value
    else:
        raise ValueError(f"{field} must be a finite number")
    if not minimum <= number <= maximum:
        raise ValueError(f"{field} must be between {minimum} and {maximum}")
    return number


def _validate_style(style: Mapping[str, Any], *, width: int, height: int) -> dict[str, Any]:
    if not isinstance(style, Mapping) or set(style) != _STYLE_FIELDS:
        raise ValueError("style must contain exactly the supported mobile ASS fields")
    font_name = style["font_name"]
    if not isinstance(font_name, str) or not _FONT_NAME.fullmatch(font_name):
        raise ValueError("font_name contains unsupported ASS style characters")
    font_size = _integer(style["font_size"], "font_size", minimum=18, maximum=112)
    if type(style["bold"]) is not bool:
        raise ValueError("bold must be boolean")
    outline = _finite_number(style["outline"], "outline", minimum=0, maximum=8)
    shadow = _finite_number(style["shadow"], "shadow", minimum=0, maximum=8)
    margin_l = _integer(style["margin_l"], "margin_l", minimum=0, maximum=width)
    margin_r = _integer(style["margin_r"], "margin_r", minimum=0, maximum=width)
    margin_v = _integer(style["margin_v"], "margin_v", minimum=0, maximum=height)
    max_words = _integer(style["max_words_per_cue"], "max_words_per_cue", minimum=1, maximum=8)
    if style["anchor"] != "bottom-center":
        raise ValueError("anchor must be bottom-center")
    return {
        "font_name": font_name,
        "font_size": font_size,
        "bold": style["bold"],
        "outline": outline,
        "shadow": shadow,
        "margin_l": margin_l,
        "margin_r": margin_r,
        "margin_v": margin_v,
        "max_words_per_cue": max_words,
        "anchor": "bottom-center",
    }


def karaoke_style_for_preset(style_id: str | None) -> dict[str, Any]:
    base = copy.deepcopy(DEFAULT_KARAOKE_STYLE)
    if style_id is None:
        return base
    if not isinstance(style_id, str) or style_id not in KARAOKE_STYLE_THEMES:
        raise ValueError(f"unsupported karaoke theme: {style_id}")
    return {**base, "theme": style_id, **copy.deepcopy(KARAOKE_STYLE_THEMES[style_id])}


def validate_karaoke_style(
    overrides: Mapping[str, Any] | None = None,
    *,
    base_style: Mapping[str, Any] | None = None,
    width: int = 1080,
    height: int = 1920,
) -> dict[str, Any]:
    merged = copy.deepcopy(dict(base_style) if base_style is not None else DEFAULT_KARAOKE_STYLE)
    if overrides is not None:
        if not isinstance(overrides, Mapping):
            raise ValueError("karaoke_style must be an object")
        unknown = set(overrides) - _KARAOKE_FIELDS
        if unknown:
            raise ValueError(f"unsupported karaoke_style field: {sorted(unknown)[0]}")
        for key, value in overrides.items():
            merged[key] = copy.deepcopy(value)
    if set(merged) != _KARAOKE_FIELDS:
        raise ValueError("karaoke_style is missing required fields")

    theme = merged["theme"]
    if not isinstance(theme, str) or not _THEME_NAME.fullmatch(theme):
        raise ValueError("karaoke_style.theme is invalid")
    font_name = merged["font_name"]
    if not isinstance(font_name, str) or not _FONT_NAME.fullmatch(font_name):
        raise ValueError("karaoke_style.font_name contains unsupported characters")
    fallback = merged["font_fallback"]
    if (
        not isinstance(fallback, list)
        or not 1 <= len(fallback) <= 6
        or any(not isinstance(item, str) or not _FONT_NAME.fullmatch(item) for item in fallback)
    ):
        raise ValueError("karaoke_style.font_fallback must contain 1-6 valid font names")
    if type(merged["bold"]) is not bool:
        raise ValueError("karaoke_style.bold must be boolean")
    if merged["anchor"] != "bottom-center":
        raise ValueError("karaoke_style.anchor must be bottom-center")

    for color_key in ("inactive_color", "active_color", "outline_color", "pill_bg", "pill_border", "active_bg"):
        val = merged[color_key]
        if not isinstance(val, str) or not _COLOR_VALUE.fullmatch(val):
            raise ValueError(f"karaoke_style.{color_key} must be #RRGGBB, rgba(...), or transparent")
    if not isinstance(merged["pill_shadow"], str) or not _SHADOW_VALUE.fullmatch(merged["pill_shadow"]):
        raise ValueError("karaoke_style.pill_shadow contains unsupported syntax")

    return {
        "theme": theme,
        "font_name": font_name,
        "font_fallback": list(fallback),
        "font_size": _integer(merged["font_size"], "font_size", minimum=18, maximum=112),
        "bold": merged["bold"],
        "outline": _finite_number(merged["outline"], "outline", minimum=0, maximum=8),
        "shadow": _finite_number(merged["shadow"], "shadow", minimum=0, maximum=8),
        "margin_l": _integer(merged["margin_l"], "margin_l", minimum=0, maximum=width),
        "margin_r": _integer(merged["margin_r"], "margin_r", minimum=0, maximum=width),
        "margin_v": _integer(merged["margin_v"], "margin_v", minimum=0, maximum=height),
        "max_words_per_cue": _integer(merged["max_words_per_cue"], "max_words_per_cue", minimum=1, maximum=8),
        "anchor": "bottom-center",
        "inactive_color": merged["inactive_color"],
        "active_color": merged["active_color"],
        "outline_color": merged["outline_color"],
        "pill_bg": merged["pill_bg"],
        "pill_border": merged["pill_border"],
        "pill_border_width": _integer(merged["pill_border_width"], "pill_border_width", minimum=0, maximum=8),
        "pill_radius": _integer(merged["pill_radius"], "pill_radius", minimum=0, maximum=64),
        "pill_pad_x": _integer(merged["pill_pad_x"], "pill_pad_x", minimum=0, maximum=80),
        "pill_pad_y": _integer(merged["pill_pad_y"], "pill_pad_y", minimum=0, maximum=48),
        "pill_blur": _integer(merged["pill_blur"], "pill_blur", minimum=0, maximum=40),
        "pill_shadow": merged["pill_shadow"],
        "active_scale": _finite_number(merged["active_scale"], "active_scale", minimum=1.0, maximum=1.4),
        "active_bg": merged["active_bg"],
        "pause_bridge_ms": _integer(merged["pause_bridge_ms"], "pause_bridge_ms", minimum=0, maximum=1000),
        "word_bridge_ms": _integer(merged["word_bridge_ms"], "word_bridge_ms", minimum=0, maximum=500),
    }


def _ends_sentence(text: str) -> bool:
    stripped = text.rstrip(_CLOSING_PUNCTUATION)
    return bool(stripped and stripped[-1] in _SENTENCE_END)


def _cue_groups(words: list[dict[str, Any]], max_words: int) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []

    def append_balanced(segment: list[dict[str, Any]]) -> None:
        while len(segment) > max_words:
            take = max_words
            if take > 1 and len(segment) - take == 1:
                take -= 1
            groups.append(segment[:take])
            segment = segment[take:]
        if segment:
            groups.append(segment)

    for word in words:
        text = word["text"]
        if any(unicodedata.category(char) == "Cc" or char in "\u2028\u2029" for char in text):
            raise ValueError("word text cannot contain control or line-separator characters")
        if current and word["start_ms"] - current[-1]["end_ms"] > _MAX_CUE_GAP_MS:
            append_balanced(current)
            current = []
        current.append(word)
        if _ends_sentence(text):
            append_balanced(current)
            current = []
    if current:
        append_balanced(current)
    return groups


def _escape_ass_text(text: str) -> str:
    escaped: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\":
            escaped.append("\\")
            if index + 1 >= len(text) or text[index + 1] != _WORD_JOINER:
                escaped.append(_WORD_JOINER)
        elif char == "{":
            escaped.append(r"\{{}")
        else:
            escaped.append(char)
        index += 1
    return "".join(escaped)


def _ass_time(milliseconds: int) -> str:
    centiseconds = milliseconds // 10
    seconds, cs = divmod(centiseconds, 100)
    minutes, second = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours}:{minute:02}:{second:02}.{cs:02}"


def _serialize_ass(
    words: list[dict[str, Any]], style: dict[str, Any], *, width: int, height: int,
) -> bytes:
    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "WrapStyle:0",
        "ScaledBorderAndShadow:yes",
        f"PlayResX:{width}",
        f"PlayResY:{height}",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,{font_name},{font_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,{bold},0,0,0,100,100,0,0,1,{outline:g},{shadow:g},2,{margin_l},{margin_r},{margin_v},1".format(
            font_name=style["font_name"],
            font_size=style["font_size"],
            bold=-1 if style["bold"] else 0,
            outline=style["outline"],
            shadow=style["shadow"],
            margin_l=style["margin_l"],
            margin_r=style["margin_r"],
            margin_v=style["margin_v"],
        ),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    lines = header
    for group in _cue_groups(words, style["max_words_per_cue"]):
        start_ms = group[0]["start_ms"]
        end_ms = group[-1]["end_ms"]
        start_cs = start_ms // 10
        end_cs = end_ms // 10
        if start_cs >= end_cs:
            raise ValueError("subtitle cue is shorter than ASS centisecond resolution")
        text = " ".join(word["text"] for word in group)
        lines.append(
            f"Dialogue: 0,{_ass_time(start_ms)},{_ass_time(end_ms)},Default,,0,0,0,,{_escape_ass_text(text)}"
        )
    return ("\n".join(lines) + "\n").encode("utf-8", "strict")


def render_ass(
    timeline: Mapping[str, Any],
    style: Mapping[str, Any],
    *,
    audio_sha256: str,
    track_duration_ms: int,
    width: int = 1080,
    height: int = 1920,
) -> bytes:
    if not isinstance(audio_sha256, str) or not _SHA256.fullmatch(audio_sha256):
        raise ValueError("audio_sha256 must be lowercase SHA-256 hex")
    if type(track_duration_ms) is not int or track_duration_ms < 1:
        raise ValueError("track_duration_ms must be a positive integer")
    width = _integer(width, "width", minimum=1, maximum=_MAX_ASS_DIMENSION)
    height = _integer(height, "height", minimum=1, maximum=_MAX_ASS_DIMENSION)
    validated_style = _validate_style(style, width=width, height=height)
    validated = validate_speech_timeline(
        timeline, audio_sha256=audio_sha256, duration_ms=track_duration_ms,
    )
    if validated["status"] == "unresolved":
        raise ValueError("unresolved speech timing cannot create ASS subtitles")
    if not validated["words"]:
        raise ValueError("ASS subtitles require at least one timed word")
    if any(word["timing_status"] == "unresolved" for word in validated["words"]):
        raise ValueError("unresolved word timing cannot create ASS subtitles")
    return _serialize_ass(validated["words"], validated_style, width=width, height=height)


def render_karaoke_subtitles(
    timeline: Mapping[str, Any],
    *,
    audio_sha256: str,
    track_duration_ms: int,
    width: int = 1080,
    height: int = 1920,
    style_id: str | None = None,
    karaoke_style: Mapping[str, Any] | None = None,
) -> bytes:
    if not isinstance(audio_sha256, str) or not _SHA256.fullmatch(audio_sha256):
        raise ValueError("audio_sha256 must be lowercase SHA-256 hex")
    if type(track_duration_ms) is not int or track_duration_ms < 1:
        raise ValueError("track_duration_ms must be a positive integer")
    width = _integer(width, "width", minimum=1, maximum=_MAX_ASS_DIMENSION)
    height = _integer(height, "height", minimum=1, maximum=_MAX_ASS_DIMENSION)
    base_style = karaoke_style_for_preset(style_id)
    style_document = validate_karaoke_style(
        karaoke_style, base_style=base_style, width=width, height=height,
    )
    validated = validate_speech_timeline(
        timeline, audio_sha256=audio_sha256, duration_ms=track_duration_ms,
    )
    if validated["status"] == "unresolved":
        raise ValueError("unresolved speech timing cannot create karaoke subtitles")
    if not validated["words"]:
        raise ValueError("karaoke subtitles require at least one timed word")
    if any(word["timing_status"] == "unresolved" for word in validated["words"]):
        raise ValueError("unresolved word timing cannot create karaoke subtitles")

    groups = []
    for index, group in enumerate(_cue_groups(validated["words"], style_document["max_words_per_cue"]), start=1):
        groups.append({
            "id": f"g{index:04d}",
            "start_ms": group[0]["start_ms"],
            "end_ms": group[-1]["end_ms"],
            "words": [
                {key: word[key] for key in ("id", "text", "start_ms", "end_ms")}
                for word in group
            ],
        })
    document = {
        "schema_version": 1,
        "mode": "web",
        "effect": "karaoke",
        "audio_sha256": audio_sha256,
        "duration_ms": track_duration_ms,
        "canvas": {"width": width, "height": height},
        "style": style_document,
        "groups": groups,
    }
    return json.dumps(
        document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8", "strict")


def render_subtitles(
    mode: str,
    timeline: Mapping[str, Any] | None,
    style: Mapping[str, Any] | None,
    *,
    audio_sha256: str | None = None,
    track_duration_ms: int | None = None,
    width: int = 1080,
    height: int = 1920,
) -> bytes | None:
    if mode == "none":
        return None
    if mode != "ass":
        raise ValueError("subtitle mode must be none or ass")
    if timeline is None or style is None or audio_sha256 is None or track_duration_ms is None:
        raise ValueError("ASS mode requires timeline, style, source hash, and track duration")
    return render_ass(
        timeline,
        style,
        audio_sha256=audio_sha256,
        track_duration_ms=track_duration_ms,
        width=width,
        height=height,
    )
