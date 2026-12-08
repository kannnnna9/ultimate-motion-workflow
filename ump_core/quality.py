from __future__ import annotations

import json
import math
import re
import subprocess
from bisect import bisect_right
from decimal import Decimal
from pathlib import Path
from typing import Any

from .reference import _probe as _reference_probe


class QualityError(ValueError):
    pass


MAX_IN_ACTION_SAMPLES = 24


def _run(args: list[str]) -> str:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise QualityError(result.stderr.strip() or "video probe/decode failed")
    return result.stdout


def _rotation(stream: dict[str, Any]) -> int:
    candidates = []
    for side_data in stream.get("side_data_list", []):
        if "rotation" in side_data:
            candidates.append(side_data["rotation"])
    tags = stream.get("tags", {})
    if "rotate" in tags:
        candidates.append(tags["rotate"])
    for value in candidates:
        try:
            degrees = round(float(value) / 90) * 90
            if abs(float(value) - degrees) < 0.1:
                return int(degrees) % 360
        except (TypeError, ValueError):
            continue
    return 0


def _probe(video: Path) -> tuple[list[Decimal], Decimal, int, int, int]:
    pts_ms, duration_ms = _reference_probe(video)
    doc = json.loads(_run([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams",
        "-of", "json", str(video),
    ]))
    stream = doc["streams"][0]
    width, height = int(stream["width"]), int(stream["height"])
    rotation = _rotation(stream)
    if rotation in (90, 270):
        width, height = height, width
    return pts_ms, duration_ms, width, height, rotation


def _sample_targets(action: dict[str, Any]) -> list[tuple[str, float]]:
    try:
        before = float(action["before_ms"])
        start = float(action["start_ms"])
        end = float(action["end_ms"])
        after = float(action["after_ms"])
    except (KeyError, TypeError, ValueError) as exc:
        raise QualityError("action requires before_ms, start_ms, end_ms and after_ms") from exc
    values = (before, start, end, after)
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise QualityError("action sample times must be finite non-negative milliseconds")
    if not before < start < end < after:
        raise QualityError("action samples must be ordered before < start < end < after")
    if "during_ms" not in action:
        during = [("during_mid", (start + end) / 2)]
    else:
        requested = action["during_ms"]
        if (not isinstance(requested, list)
                or not 1 <= len(requested) <= MAX_IN_ACTION_SAMPLES
                or any(isinstance(value, bool) for value in requested)):
            raise QualityError("during_ms must contain 1–24 in-action sample times")
        try:
            during_times = [float(value) for value in requested]
        except (TypeError, ValueError) as exc:
            raise QualityError("during_ms must contain numeric sample times") from exc
        if (any(not math.isfinite(value) or not start < value < end for value in during_times)
                or during_times != sorted(set(during_times))):
            raise QualityError("during_ms must be unique, ordered and inside the action")
        during = [(f"during_{index}", value)
                  for index, value in enumerate(during_times, start=1)]
    return [("before", before), ("during_start", start), *during,
            ("during_end", end), ("after", after)]


def _roi(value: Any, name: str) -> tuple[int, int, int, int]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise QualityError(f"{name} must be [x, y, width, height] in body-local pixels")
    if any(not isinstance(item, (int, float)) or isinstance(item, bool) or not math.isfinite(item)
           for item in value):
        raise QualityError(f"{name} contains a non-numeric coordinate")
    x, y, width, height = (int(round(item)) for item in value)
    if width < 2 or height < 2:
        raise QualityError(f"{name} is too small")
    return x, y, width, height


def _track_at(track: list[dict[str, Any]], time_ms: float, tolerance_ms: float) -> dict[str, Any]:
    times = [float(point["time_ms"]) for point in track]
    index = bisect_right(times, time_ms)
    if index and times[index - 1] == time_ms:
        left = right = track[index - 1]
    elif index == 0 or index == len(track):
        point = track[0] if index == 0 else track[-1]
        if abs(float(point["time_ms"]) - time_ms) > tolerance_ms:
            raise QualityError("body track does not cover a requested sample")
        left = right = point
    else:
        left, right = track[index - 1], track[index]
        if float(right["time_ms"]) - float(left["time_ms"]) > tolerance_ms * 2:
            raise QualityError("body track has a gap at a requested sample")
    if left is not right and left.get("shot", left.get("shot_id")) != right.get("shot", right.get("shot_id")):
        raise QualityError("shot_boundary")
    left_anchor = left["anchor"]
    right_anchor = right["anchor"]
    if len(left_anchor) != 2 or len(right_anchor) != 2:
        raise QualityError("body track anchor must have two coordinates")
    t0, t1 = float(left["time_ms"]), float(right["time_ms"])
    fraction = 0.0 if t0 == t1 else (time_ms - t0) / (t1 - t0)
    left_angle = float(left.get("angle_deg", 0.0))
    right_angle = float(right.get("angle_deg", 0.0))
    angle_delta = (right_angle - left_angle + 180) % 360 - 180
    return {
        "anchor": [float(left_anchor[i]) + (float(right_anchor[i]) - float(left_anchor[i])) * fraction
                   for i in range(2)],
        "angle_deg": left_angle + angle_delta * fraction,
        "confidence": min(float(left.get("confidence", 1.0)),
                          float(right.get("confidence", 1.0))),
        "shot": left.get("shot", left.get("shot_id")),
    }


def _crop(frame: bytes, frame_width: int, frame_height: int,
          anchor: list[float], angle_deg: float,
          region: tuple[int, int, int, int]) -> list[int]:
    x, y, width, height = region
    angle = math.radians(angle_deg)
    cosine, sine = math.cos(angle), math.sin(angle)
    crop = []
    for row in range(height):
        local_y = y + row
        for column in range(width):
            local_x = x + column
            px = round(anchor[0] + cosine * local_x - sine * local_y)
            py = round(anchor[1] + sine * local_x + cosine * local_y)
            if px < 0 or py < 0 or px >= frame_width or py >= frame_height:
                raise QualityError("body-relative crop is outside the decoded frame")
            crop.append(frame[py * frame_width + px])
    return crop


def _contrast(values: bytes | list[int]) -> float:
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _difference(first: list[int], second: list[int]) -> float:
    return sum(abs(a - b) for a, b in zip(first, second)) / (255 * len(first))


def _uncertain(reason: str, *, blank_detected: bool = False) -> dict[str, Any]:
    return {
        "source": "decoded_pixels",
        "reliable": False,
        "reason": reason,
        "blank_detected": blank_detected,
        "samples": [],
    }


def measure_motion(video_path: str | Path, calibration: dict[str, Any]) -> dict[str, Any]:
    """Measure a calibrated body-relative region from decoded grayscale frames.

    `body_track` contains image-tracked body anchors and clockwise image-plane
    angles keyed by presentation time. `wing_roi` and `reference_roi` are
    rectangles in that canonical body coordinate system. No scene-reported
    hinge angle or whole-frame motion score is used to classify the action.
    """
    blank_detected = False
    try:
        if not isinstance(calibration, dict) or calibration.get("locked") is not True:
            return _uncertain("calibration_not_locked")
        video = Path(video_path)
        if not video.is_file():
            return _uncertain("video_not_found")
        pts_ms, duration_ms, frame_width, frame_height, rotation_degrees = _probe(video)
        targets = _sample_targets(calibration["action"])
        wing_roi = _roi(calibration["wing_roi"], "wing_roi")
        reference_roi = _roi(calibration["reference_roi"], "reference_roi")
        track = calibration["body_track"]
        if not isinstance(track, list) or not track:
            return _uncertain("body_track_missing")
        if any(not isinstance(point, dict) for point in track):
            return _uncertain("body_track_invalid")
        track = sorted(track, key=lambda point: float(point["time_ms"]))
        track_times = [float(point["time_ms"]) for point in track]
        track_confidences = [float(point.get("confidence", 1.0)) for point in track]
        if (any(not math.isfinite(value) for value in track_times + track_confidences)
                or any(not 0 <= confidence <= 1 for confidence in track_confidences)):
            return _uncertain("body_track_invalid")

        sample_tolerance = float(calibration.get("sample_tolerance_ms", 100))
        track_tolerance = float(calibration.get("track_tolerance_ms", 250))
        min_track_confidence = float(calibration.get("min_track_confidence", 0.5))
        if (not all(math.isfinite(value) for value in
                    (sample_tolerance, track_tolerance, min_track_confidence))
                or sample_tolerance < 0 or track_tolerance <= 0
                or not 0 <= min_track_confidence <= 1):
            return _uncertain("invalid_tolerance")
        blank_limit = float(calibration.get("blank_frame_contrast", 1.0))
        min_contrast = float(calibration.get("min_crop_contrast", 5.0))
        if (not math.isfinite(blank_limit) or not math.isfinite(min_contrast)
                or blank_limit < 0 or min_contrast <= 0):
            return _uncertain("invalid_contrast_threshold")
        selected = []
        for label, target in targets:
            requested_time = Decimal(str(target))
            if requested_time < 0 or requested_time >= duration_ms:
                return _uncertain("sample_time_unavailable")
            frame_index = bisect_right(pts_ms, requested_time) - 1
            if frame_index < 0:
                return _uncertain("sample_time_unavailable")
            actual_pts = pts_ms[frame_index]
            if requested_time - actual_pts > Decimal(str(sample_tolerance)):
                return _uncertain("sample_time_unavailable")
            actual_time = float(actual_pts)
            selected.append({"label": label, "target_ms": target, "time_ms": actual_time,
                             "frame_index": frame_index})
        if len({sample["frame_index"] for sample in selected}) != len(selected):
            return _uncertain("insufficient_distinct_samples")

        poses = []
        for sample in selected:
            pose = _track_at(track, sample["time_ms"], track_tolerance)
            if pose["confidence"] < min_track_confidence:
                return _uncertain("body_track_unreliable")
            sample["pose"] = pose
            poses.append(pose)
        shot_ids = {pose["shot"] for pose in poses if pose["shot"] is not None}
        if len(shot_ids) > 1:
            return _uncertain("shot_boundary")

        indices = sorted({sample["frame_index"] for sample in selected})
        expression = "select=" + "+".join(f"eq(n\\,{index})" for index in indices)
        raw = subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video),
            "-map", "0:v:0", "-vf", expression, "-fps_mode", "passthrough",
            "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1",
        ], capture_output=True)
        if raw.returncode:
            return _uncertain("frame_decode_failed")
        frame_size = frame_width * frame_height
        if frame_size <= 0 or len(raw.stdout) != frame_size * len(indices):
            return _uncertain("decoded_frame_count_mismatch")
        decoded = {index: raw.stdout[offset * frame_size:(offset + 1) * frame_size]
                   for offset, index in enumerate(indices)}

        samples = []
        wing_crops = []
        reference_crops = []
        for sample in selected:
            frame = decoded[sample["frame_index"]]
            mean = sum(frame) / len(frame)
            frame_contrast = _contrast(frame)
            is_blank = frame_contrast <= blank_limit and (mean <= 20 or mean >= 235)
            blank_detected = blank_detected or is_blank
            pose = sample["pose"]
            wing = _crop(frame, frame_width, frame_height, pose["anchor"],
                         pose["angle_deg"], wing_roi)
            reference = _crop(frame, frame_width, frame_height, pose["anchor"],
                              pose["angle_deg"], reference_roi)
            if _contrast(wing) < min_contrast or _contrast(reference) < min_contrast:
                return _uncertain("crop_has_insufficient_contrast", blank_detected=blank_detected)
            wing_crops.append(wing)
            reference_crops.append(reference)
            samples.append({
                "phase": sample["label"],
                "target_ms": round(sample["target_ms"], 3),
                "pts_ms": round(sample["time_ms"], 3),
                "frame_index": sample["frame_index"],
                "shot": pose["shot"],
                "anchor": [round(value, 3) for value in pose["anchor"]],
                "angle_deg": round(pose["angle_deg"], 3),
                "blank_detected": is_blank,
                "wing_crop": {"roi_body_local": list(wing_roi), "width": wing_roi[2],
                              "height": wing_roi[3], "contrast": round(_contrast(wing), 5)},
                "reference_crop": {"roi_body_local": list(reference_roi),
                                   "width": reference_roi[2], "height": reference_roi[3],
                                   "contrast": round(_contrast(reference), 5)},
            })
        if blank_detected:
            return _uncertain("blank_frame", blank_detected=True)

        during_indices = [index for index, sample in enumerate(selected)
                          if sample["label"].startswith("during_")]
        during_pairs = tuple(zip(during_indices, during_indices[1:]))
        wing_diffs = [_difference(wing_crops[a], wing_crops[b]) for a, b in during_pairs]
        reference_diffs = [_difference(reference_crops[a], reference_crops[b])
                           for a, b in during_pairs]
        wing_motion = max(wing_diffs)
        reference_motion = max(reference_diffs)
        relative_motion = max(0.0, wing_motion - reference_motion * 1.5)
        displacement = max(math.dist(poses[a]["anchor"], poses[b]["anchor"])
                           for a, b in during_pairs)
        return {
            "source": "decoded_pixels",
            "reliable": True,
            "reason": None,
            "blank_detected": False,
            "samples": samples,
            "sample_phases": [sample["phase"] for sample in samples],
            "wing_motion": round(wing_motion, 7),
            "reference_motion": round(reference_motion, 7),
            "relative_motion": round(relative_motion, 7),
            "wing_pair_differences": [round(value, 7) for value in wing_diffs],
            "reference_pair_differences": [round(value, 7) for value in reference_diffs],
            "body_displacement_px": round(displacement, 4),
            "shot": next(iter(shot_ids), None),
            "frame_size": [frame_width, frame_height],
            "video_rotation_deg": rotation_degrees,
        }
    except (OSError, KeyError, IndexError, TypeError, ValueError, ArithmeticError,
            subprocess.SubprocessError, json.JSONDecodeError) as exc:
        reason = str(exc) if str(exc) == "shot_boundary" else "measurement_unavailable"
        return _uncertain(reason, blank_detected=blank_detected)


def assess_motion(intent: str, measurements: dict[str, Any], calibration: dict[str, Any]) -> str:
    """Return pass/fail only for reliable decoded-pixel evidence and locked calibration."""
    if (not isinstance(calibration, dict) or calibration.get("locked") is not True
            or not isinstance(measurements, dict)
            or measurements.get("source") != "decoded_pixels"
            or measurements.get("reliable") is not True
            or measurements.get("blank_detected") is True
            or not isinstance(intent, str)):
        return "pending_review"
    try:
        motion = float(measurements["relative_motion"])
        movement_threshold = float(calibration.get("movement_threshold", 0.04))
        still_threshold = float(calibration.get("still_threshold", 0.025))
    except (KeyError, TypeError, ValueError, OverflowError):
        return "pending_review"
    if (not all(math.isfinite(value) for value in
                (motion, movement_threshold, still_threshold))
            or not 0 <= motion <= 1
            or not 0 < movement_threshold <= 1
            or not 0 < still_threshold <= 1):
        return "pending_review"

    normalized = intent.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in {"hold", "still", "stillness", "intentional_stillness"}:
        if motion <= still_threshold:
            return "pass"
        if motion >= still_threshold * 2:
            return "fail"
        return "pending_review"
    if normalized in {"flap", "wing_flap", "articulate", "articulation", "move", "motion"}:
        if motion >= movement_threshold:
            return "pass"
        if motion < movement_threshold * 0.5:
            return "fail"
        return "pending_review"
    return "pending_review"


def _normalized_range(value: Any) -> tuple[float, float] | None:
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(not isinstance(item, (int, float)) or isinstance(item, bool)
                   or not math.isfinite(item) for item in value)):
        return None
    start, end = (float(item) for item in value)
    if start < 0 or end <= start:
        return None
    return start, end


def _requires_playback(check: dict[str, Any], category: str) -> bool:
    if check.get("requires_playback") is True:
        return True
    criterion = check.get("criterion")
    return (category == "editorial" and isinstance(criterion, str)
            and criterion.strip().lower() in {"pacing", "timing", "rhythm"})


def _is_blocking_check(check: dict[str, Any]) -> bool:
    return (check.get("advisory") is not True
            or check.get("required") is True
            or check.get("conflicts_with_intent") is True)


def _playback_observation_matches(binding: dict[str, Any], check: dict[str, Any]) -> bool:
    playback = check.get("playback_observation")
    if not isinstance(playback, dict):
        return False
    criterion = check.get("criterion")
    if (not isinstance(criterion, str) or not criterion.strip()
            or not isinstance(playback.get("criterion"), str)
            or playback["criterion"].strip().lower() != criterion.strip().lower()):
        return False
    expected_range = _normalized_range(check.get("range_ms"))
    observed_range = _normalized_range(playback.get("range_ms"))
    if expected_range is None or observed_range != expected_range:
        return False
    artifact_sha256 = playback.get("artifact_sha256")
    if (not isinstance(artifact_sha256, str)
            or artifact_sha256.lower() != binding["artifact_sha256"].lower()):
        return False
    reviewer = playback.get("reviewer")
    observation = playback.get("observation")
    if (not isinstance(reviewer, str) or not reviewer.strip()
            or not isinstance(observation, str) or not observation.strip()):
        return False
    speed = playback.get("speed")
    if (not isinstance(speed, (int, float)) or isinstance(speed, bool)
            or not math.isfinite(speed) or speed != 1.0):
        return False
    if any(playback.get(key) is True
           for key in ("automatic_completion", "auto_completed", "player_completion")):
        return False
    evidence_ref = playback.get("evidence_ref")
    if not isinstance(evidence_ref, str) or not evidence_ref.strip():
        return False
    references = check.get("evidence_refs", check.get("evidence_ref"))
    references = references if isinstance(references, list) else [references]
    return evidence_ref in references


def _category_status(checks: list[dict[str, Any]]) -> str:
    if not checks:
        return "pending_review"
    statuses = [check.get("status") for check in checks if _is_blocking_check(check)]
    if not statuses:
        # Advisory diagnostics alone do not establish that a category was reviewed.
        return "pending_review"
    if "fail" in statuses:
        return "fail"
    if "pending_review" in statuses:
        return "pending_review"
    if all(status == "pass" for status in statuses):
        return "pass"
    return "pending_review"


def build_review(binding: dict[str, Any], checks: list[dict[str, Any]],
                 observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a provenance-bound review with independent category decisions."""
    required = ("job_id", "rev", "run_id", "artifact_sha256")
    if not isinstance(binding, dict) or any(key not in binding or binding[key] in (None, "")
                                             for key in required):
        raise QualityError("binding requires job_id, rev, run_id and artifact_sha256")
    if not isinstance(binding["artifact_sha256"], str) or not re.fullmatch(
            r"[0-9a-fA-F]{64}", binding["artifact_sha256"]):
        raise QualityError("artifact_sha256 must be a 64-character hexadecimal digest")
    if not isinstance(checks, list) or not isinstance(observations, list):
        raise QualityError("checks and observations must be lists")
    categories = ("technical", "motion", "visual", "editorial")
    grouped = {category: [] for category in categories}
    for check in checks:
        if not isinstance(check, dict):
            raise QualityError("each check must be an object")
        category = check.get("category")
        status = check.get("status")
        if category not in grouped or status not in {"pass", "fail", "pending_review"}:
            raise QualityError("checks require a known category and pass/fail/pending_review status")
        grouped[category].append(dict(check))

    category_reviews = {}
    for category in categories:
        for check in grouped[category]:
            if (_is_blocking_check(check) and check["status"] == "pass"
                    and _requires_playback(check, category)
                    and not _playback_observation_matches(binding, check)):
                check["status"] = "pending_review"
        status = _category_status(grouped[category])
        category_reviews[category] = {"status": status, "checks": grouped[category]}

    normalized_observations = []
    observation_fields = (
        "shot", "time_ms", "intent", "actual", "severity", "suspected_cause", "repair",
        "impact", "status", "reviewer", "observation_type",
    )
    for observation in observations:
        if not isinstance(observation, dict):
            raise QualityError("each observation must be an object")
        normalized = {key: observation.get(key) for key in observation_fields}
        if normalized["status"] not in {"pass", "fail", "pending_review"}:
            normalized["status"] = "pending_review"
        normalized_observations.append(normalized)

    evidence = []
    for category, category_checks in grouped.items():
        for index, check in enumerate(category_checks):
            refs = check.get("evidence_refs", check.get("evidence_ref"))
            if refs is not None:
                refs = refs if isinstance(refs, list) else [refs]
                evidence.extend({"category": category, "check_index": index, "reference": ref}
                                for ref in refs)
    for index, observation in enumerate(observations):
        refs = observation.get("evidence_refs", observation.get("evidence_ref"))
        if refs is not None:
            refs = refs if isinstance(refs, list) else [refs]
            evidence.extend({"observation_index": index, "reference": ref} for ref in refs)

    # Observations are independent evidence, not decorative notes. An explicit
    # failure must veto a positive checklist; uncertainty cannot certify quality.
    # Optional stylistic suggestions belong in advisory checks instead.
    overall = _category_status([
        *({"status": category_reviews[name]["status"]} for name in categories),
        *({"status": observation["status"]} for observation in normalized_observations),
    ])
    return {
        "binding": {key: binding[key] for key in required},
        **category_reviews,
        "observations": normalized_observations,
        "evidence": evidence,
        "overall_status": overall,
    }


def _interval_is_held(start_s: float, end_s: float, dt_s: float, declared_holds: list[dict[str, Any]] | None) -> bool:
    if not declared_holds:
        return False
    for item in declared_holds:
        if not isinstance(item, dict):
            continue
        change = item.get("change")
        if not isinstance(change, str) or not change.strip():
            continue
        try:
            hold_from = float(item["from"])
            hold_to = float(item["to"])
        except (KeyError, TypeError, ValueError):
            continue
        if hold_to <= hold_from:
            continue
        overlap = min(end_s, hold_to) - max(start_s, hold_from)
        if overlap >= 0.5 * dt_s:
            return True
    return False


def _rgb24_to_luma_half(frame_mv: memoryview, w: int = 180, h: int = 320) -> bytearray:
    """Downsample decoded RGB24 frame by 2x2 stride into 90x160 integer luma."""
    hw = w // 2
    hh = h // 2
    out = bytearray(hw * hh)
    stride = w * 3
    idx = 0
    for y in range(hh):
        base = (y * 2) * stride
        for x in range(hw):
            off = base + (x * 2) * 3
            out[idx] = (frame_mv[off] + (frame_mv[off + 1] << 1) + frame_mv[off + 2]) >> 2
            idx += 1
    return out


_LUMA_SAMPLE_XS = tuple(range(12, 78, 3))
_LUMA_SAMPLE_YS = tuple(range(16, 144, 3))
_LUMA_SAMPLE_COUNT = len(_LUMA_SAMPLE_XS) * len(_LUMA_SAMPLE_YS)


def _compensated_content_delta(
    luma0: bytearray,
    luma1: bytearray,
    gw: int = 90,
    gh: int = 160,
) -> float:
    """Estimate content change ratio after removing small camera pan/zoom drift."""
    xs = _LUMA_SAMPLE_XS if gw == 90 else tuple(range(gw // 8, max(gw // 8 + 1, gw - gw // 8), 3))
    ys = _LUMA_SAMPLE_YS if gh == 160 else tuple(range(gh // 10, max(gh // 10 + 1, gh - gh // 10), 3))
    n_samples = len(xs) * len(ys)
    if n_samples == 0:
        return 0.0

    seen_int: set[tuple[int, int]] = set()
    best_ratio = 1.0
    best_dx = 0
    best_dy = 0

    def _eval_int_shift(dx: int, dy: int) -> float:
        nonlocal best_ratio, best_dx, best_dy
        if (dx, dy) in seen_int:
            return 1.0
        seen_int.add((dx, dy))
        changed = 0
        for y in ys:
            y1 = y + dy
            if y1 < 0 or y1 >= gh:
                return 1.0
            row0 = y * gw
            row1 = y1 * gw
            for x in xs:
                x1 = x + dx
                if x1 < 0 or x1 >= gw:
                    return 1.0
                if abs(luma1[row1 + x1] - luma0[row0 + x]) > 8:
                    changed += 1
        ratio = changed / n_samples
        if ratio < best_ratio:
            best_ratio = ratio
            best_dx = dx
            best_dy = dy
        return ratio

    # Stage 1: Coarse translation grid (put (0, 0) first)
    _eval_int_shift(0, 0)
    for dy in (-8, -4, 0, 4, 8):
        for dx in (-8, -4, 0, 4, 8):
            _eval_int_shift(dx, dy)

    # Stage 2: Fine integer refinement around best coarse translation
    cx, cy = best_dx, best_dy
    for oy in (-2, -1, 0, 1, 2):
        dy = cy + oy
        if abs(dy) > 12:
            continue
        for ox in (-2, -1, 0, 1, 2):
            dx = cx + ox
            if abs(dx) > 10:
                continue
            _eval_int_shift(dx, dy)

    # Stage 3: Half-pixel bilinear offsets around refined translation
    fx, fy = best_dx, best_dy
    for hdx in (-1, 0):
        # x + fx - 0.5 -> average (x + fx - 1) and (x + fx); +0.5 -> (x + fx) and (x + fx + 1)
        changed = 0
        valid = True
        for y in ys:
            y1 = y + fy
            if y1 < 0 or y1 >= gh:
                valid = False
                break
            row0 = y * gw
            row1 = y1 * gw
            for x in xs:
                x_left = x + fx + hdx
                if x_left < 0 or x_left + 1 >= gw:
                    valid = False
                    break
                p1 = (luma1[row1 + x_left] + luma1[row1 + x_left + 1]) >> 1
                if abs(p1 - luma0[row0 + x]) > 8:
                    changed += 1
            if not valid:
                break
        if valid:
            best_ratio = min(best_ratio, changed / n_samples)

    for hdy in (-1, 0):
        changed = 0
        valid = True
        for y in ys:
            y_top = y + fy + hdy
            if y_top < 0 or y_top + 1 >= gh:
                valid = False
                break
            row0 = y * gw
            row1a = y_top * gw
            row1b = (y_top + 1) * gw
            for x in xs:
                x1 = x + fx
                if x1 < 0 or x1 >= gw:
                    valid = False
                    break
                p1 = (luma1[row1a + x1] + luma1[row1b + x1]) >> 1
                if abs(p1 - luma0[row0 + x]) > 8:
                    changed += 1
            if not valid:
                break
        if valid:
            best_ratio = min(best_ratio, changed / n_samples)

    # Stage 4: Small uniform Ken Burns zoom around center (45.0, 80.0)
    half_w = gw * 0.5
    half_h = gh * 0.5
    for scale in (0.96, 0.98, 1.02, 1.04):
        changed = 0
        valid = True
        for y in ys:
            ry = half_h + (y - half_h) * scale + fy
            y0 = int(math.floor(ry))
            if y0 < 0 or y0 + 1 >= gh:
                valid = False
                break
            wy = ry - y0
            iwy = 1.0 - wy
            row0 = y * gw
            row1a = y0 * gw
            row1b = (y0 + 1) * gw
            for x in xs:
                rx = half_w + (x - half_w) * scale + fx
                x0 = int(math.floor(rx))
                if x0 < 0 or x0 + 1 >= gw:
                    valid = False
                    break
                wx = rx - x0
                iwx = 1.0 - wx
                p00 = luma1[row1a + x0]
                p01 = luma1[row1a + x0 + 1]
                p10 = luma1[row1b + x0]
                p11 = luma1[row1b + x0 + 1]
                p1 = iwy * (iwx * p00 + wx * p01) + wy * (iwx * p10 + wx * p11)
                if abs(p1 - luma0[row0 + x]) > 8.0:
                    changed += 1
            if not valid:
                break
        if valid:
            best_ratio = min(best_ratio, changed / n_samples)

    return best_ratio


def summarize_static_windows(
    windows: list[dict[str, Any]],
    *,
    sample_fps: int | float = 1,
    max_consecutive_static: int | float = 3,
    declared_holds: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Summarize decoded motion windows with optional declared_holds exemption."""
    import statistics

    fps_val = float(sample_fps)
    if fps_val <= 0:
        raise QualityError("sample_fps must be positive")
    dt = 1.0 / fps_val
    max_streak = float(max_consecutive_static)
    if not windows:
        return {
            "status": "pass",
            "sample_fps": fps_val,
            "frame_count": 0,
            "median_change_ratio": 0.0,
            "median_content_change_ratio": 0.0,
            "static_seconds": 0.0,
            "longest_static_streak": 0.0,
            "camera_only_seconds": 0.0,
            "suspect_dead_zones": [],
            "windows": [],
        }

    ratios: list[float] = []
    content_ratios: list[float] = []
    out_windows: list[dict[str, Any]] = []
    static_seconds = 0.0
    camera_only_seconds = 0.0
    longest_streak = 0.0
    current_streak = 0.0
    dead_zones: list[dict[str, Any]] = []
    dead_run: list[dict[str, Any]] = []

    def _flush_dead_run() -> None:
        if not dead_run:
            return
        start_val = float(dead_run[0]["start_s"])
        end_val = float(dead_run[-1]["end_s"])
        dur = end_val - start_val
        if dur >= max_streak - 1e-9:
            has_static = any(item["static"] for item in dead_run)
            has_cam = any(item.get("camera_only") for item in dead_run)
            kind = "static" if (has_static and not has_cam) else ("camera_only" if (has_cam and not has_static) else "mixed")
            dead_zones.append({
                "from": round(start_val, 3),
                "to": round(end_val, 3),
                "duration_s": round(dur, 3),
                "kind": kind,
                "mean_raw_delta": round(sum(float(item["change_ratio"]) for item in dead_run) / len(dead_run), 6),
                "mean_content_delta": round(
                    sum(float(item.get("content_change_ratio", item["change_ratio"])) for item in dead_run) / len(dead_run),
                    6,
                ),
            })
        dead_run.clear()

    for win in windows:
        start_s = float(win["start_s"])
        end_s = float(win["end_s"])
        ratio = float(win["change_ratio"])
        content_ratio = float(win.get("content_change_ratio", ratio))
        is_static = bool(win["static"])
        is_camera_only = bool(win.get("camera_only", False))
        held = _interval_is_held(start_s, end_s, dt, declared_holds)
        is_exempt = bool((is_static or is_camera_only) and held)
        ratios.append(ratio)
        content_ratios.append(content_ratio)
        if is_static and not is_exempt:
            static_seconds += dt
            current_streak += dt
            if current_streak > longest_streak:
                longest_streak = current_streak
        else:
            current_streak = 0.0
        if is_camera_only and not is_exempt:
            camera_only_seconds += dt
        entry = {
            **win,
            "content_change_ratio": round(content_ratio, 6),
            "camera_only": is_camera_only,
            "exempt": is_exempt,
        }
        out_windows.append(entry)
        if (is_static or is_camera_only) and not is_exempt:
            dead_run.append(entry)
        else:
            _flush_dead_run()
    _flush_dead_run()

    median_ratio = round(float(statistics.median(ratios)), 6) if ratios else 0.0
    median_content = round(float(statistics.median(content_ratios)), 6) if content_ratios else 0.0
    longest_rounded = round(longest_streak, 3)
    status = "pending_review" if longest_streak > max_streak + 1e-9 else "pass"
    return {
        "status": status,
        "sample_fps": fps_val,
        "frame_count": len(out_windows) + 1,
        "median_change_ratio": median_ratio,
        "median_content_change_ratio": median_content,
        "static_seconds": round(static_seconds, 3),
        "longest_static_streak": longest_rounded,
        "camera_only_seconds": round(camera_only_seconds, 3),
        "suspect_dead_zones": dead_zones,
        "windows": out_windows,
    }


def measure_static_seconds(
    video_path: str | Path,
    *,
    sample_fps: int | float = 1,
    min_delta_ratio: float = 0.02,
    max_consecutive_static: int | float = 3,
    declared_holds: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Measure static-frame streaks and camera-drift-only windows from decoded RGB24 frames.

    Flags `status="pending_review"` when unexplained static consecutive windows
    exceed `max_consecutive_static` seconds (default 3s). Windows covered by a
    declared hold (`{"from": s, "to": s, "change": "..."}`) are exempted.
    Also detects `camera_only_seconds` and `suspect_dead_zones` where raw pixels
    change only due to small camera pan/zoom while frame content stays static.
    """
    import subprocess

    fps_val = float(sample_fps)
    if fps_val <= 0:
        raise QualityError("sample_fps must be positive")
    video = Path(video_path)
    if not video.is_file():
        raise QualityError(f"video_not_found: {video}")

    w, h = 180, 320
    frame_bytes = w * h * 3
    total_pixels = w * h
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-i",
        str(video),
        "-vf",
        f"fps={fps_val:g},scale={w}:{h}:flags=fast_bilinear",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=False, timeout=60)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "ignore").strip()[:200]
        raise QualityError(f"ffmpeg decode failed: {err}")

    raw = proc.stdout
    n_frames = len(raw) // frame_bytes
    if n_frames < 2:
        return {
            "status": "pass",
            "sample_fps": fps_val,
            "frame_count": n_frames,
            "median_change_ratio": 0.0,
            "median_content_change_ratio": 0.0,
            "static_seconds": 0.0,
            "longest_static_streak": 0.0,
            "camera_only_seconds": 0.0,
            "suspect_dead_zones": [],
            "windows": [],
        }

    dt = 1.0 / fps_val
    mv = memoryview(raw)
    lumas = [_rgb24_to_luma_half(mv[i * frame_bytes : (i + 1) * frame_bytes], w, h) for i in range(n_frames)]
    windows: list[dict[str, Any]] = []
    threshold = float(min_delta_ratio)

    for idx in range(1, n_frames):
        f0 = mv[(idx - 1) * frame_bytes : idx * frame_bytes]
        f1 = mv[idx * frame_bytes : (idx + 1) * frame_bytes]
        changed = sum(
            1
            for r0, g0, b0, r1, g1, b1 in zip(f0[0::3], f0[1::3], f0[2::3], f1[0::3], f1[1::3], f1[2::3])
            if abs(r1 - r0) + abs(g1 - g0) + abs(b1 - b0) > 18
        )
        ratio = changed / total_pixels
        content_ratio = _compensated_content_delta(lumas[idx - 1], lumas[idx], w // 2, h // 2)
        start_s = (idx - 1) * dt
        end_s = idx * dt
        is_static = ratio < threshold
        is_camera_only = bool(not is_static and content_ratio < threshold)
        windows.append(
            {
                "start_s": round(start_s, 3),
                "end_s": round(end_s, 3),
                "change_ratio": round(ratio, 6),
                "content_change_ratio": round(content_ratio, 6),
                "static": is_static,
                "camera_only": is_camera_only,
                "exempt": False,
            }
        )

    summary = summarize_static_windows(
        windows,
        sample_fps=fps_val,
        max_consecutive_static=max_consecutive_static,
        declared_holds=declared_holds,
    )
    summary["frame_count"] = n_frames
    return summary

