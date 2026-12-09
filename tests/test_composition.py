import unittest

from ump_core.composition import validate_composition
import ump_core.composition as composition_module
from ump_core.jobs import DomainError


VALID = {
    "html": "<!doctype html><html><body>scene</body></html>",
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "duration_frames": 30,
    "audio_enabled": False,
    "subtitles_enabled": False,
    "subtitle_mode": "none",
    "subtitle_effect": None,
    "draws_speech_text": False,
    "speech_anchors": [],
}


def manifest_asset(asset_id="leaf", size_bytes=1):
    return {
        "id": asset_id, "version": 1, "sha256": "a" * 64, "type": "vector",
        "format": "svg", "media_type": "image/svg+xml", "size_bytes": size_bytes,
        "width": 8, "height": 6, "source": "procedural", "provenance": "test shape",
        "license": "MIT", "seed": 1, "parameters": {"color": "blue"}, "locked": True,
        "path": f"assets/{asset_id}-v1.svg",
    }


AUDIO_TRACK = {
    "track_id": "music1",
    "blob_ref": "A" * 16,
    "kind": "music",
    "offset_ms": 0,
    "trim_start_ms": 0,
    "trim_end_ms": 20_000,
    "gain_db": -20.0,
    "fade_in_ms": 500,
    "fade_out_ms": 500,
}
SPEECH_ANCHOR = {
    "id": "anchor1", "word_id": "w00001", "action_id": "train-arrives", "offset_ms": 0,
}


class CompositionValidationTests(unittest.TestCase):
    def test_accepts_the_pinned_silent_vertical_composition(self):
        self.assertEqual(validate_composition(VALID), VALID)

    def test_accepts_unique_versioned_asset_references_without_changing_m1_defaults(self):
        self.assertEqual(validate_composition(VALID), VALID)
        payload = {**VALID, "assets": [{"id": "leaf", "version": 2}]}
        self.assertEqual(validate_composition(payload), payload)

    def test_rejects_asset_paths_duplicates_and_invalid_versions(self):
        cases = (
            [{"id": "leaf", "version": 1, "path": "../../etc/passwd"}],
            [{"id": "leaf", "version": 1}, {"id": "leaf", "version": 2}],
            [{"id": "leaf", "version": True}],
        )
        for assets in cases:
            with self.subTest(assets=assets):
                with self.assertRaises(DomainError) as raised:
                    validate_composition({**VALID, "assets": assets})
                self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_asset_manifest_requires_canonical_relative_paths_and_bundle_bound(self):
        good = manifest_asset()
        self.assertEqual(composition_module.validate_asset_manifest([good]), [good])
        for field, value in (("path", "../../etc/passwd"), ("sha256", "bad")):
            malformed = {**good, field: value}
            with self.subTest(field=field), self.assertRaises(DomainError) as raised:
                composition_module.validate_asset_manifest([malformed])
            self.assertEqual(raised.exception.code, "INVALID_ASSET_MANIFEST")

        oversized = [manifest_asset(f"leaf-{index}", 10 * 1024 * 1024) for index in range(5)]
        with self.assertRaises(DomainError) as raised:
            composition_module.validate_asset_manifest(oversized)
        self.assertEqual(raised.exception.code, "ASSET_BUNDLE_TOO_LARGE")

    def test_rejects_canvas_or_frame_rate_mismatch(self):
        for field, value in (("width", 720), ("height", 1280), ("fps", 24)):
            with self.subTest(field=field):
                payload = {**VALID, field: value}
                with self.assertRaises(DomainError) as raised:
                    validate_composition(payload)
                self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_rejects_zero_or_non_integer_frame_count(self):
        for frames in (0, -1, 30.0, True):
            with self.subTest(frames=frames):
                payload = {**VALID, "duration_frames": frames}
                with self.assertRaises(DomainError) as raised:
                    validate_composition(payload)
                self.assertEqual(raised.exception.code, "INVALID_DURATION")

    def test_accepts_up_to_two_minutes_and_rejects_over_120s(self):
        for frames in (1801, 3600):
            with self.subTest(frames=frames):
                normalized = validate_composition({**VALID, "duration_frames": frames})
                self.assertEqual(normalized["duration_frames"], frames)
        track = {**AUDIO_TRACK, "offset_ms": 119_999}
        long_audio = validate_composition({
            **VALID, "duration_frames": 3600, "audio_enabled": True, "audio_tracks": [track],
        })
        self.assertEqual(long_audio["audio_tracks"][0]["offset_ms"], 119_999)
        payload = {**VALID, "duration_frames": 3601}
        with self.assertRaises(DomainError) as raised:
            validate_composition(payload)
        self.assertEqual(raised.exception.code, "DURATION_LIMIT_EXCEEDED")

    def test_rejects_oversized_html(self):
        payload = {**VALID, "html": "x" * (1_048_576 + 1)}
        with self.assertRaises(DomainError) as raised:
            validate_composition(payload)
        self.assertEqual(raised.exception.code, "COMPOSITION_TOO_LARGE")

    def test_rejects_html_that_cannot_be_encoded_as_utf8(self):
        payload = {**VALID, "html": "<html>\ud800</html>"}
        with self.assertRaises(DomainError) as raised:
            validate_composition(payload)
        self.assertEqual(raised.exception.code, "INVALID_HTML_ENCODING")

    def test_rejects_paths_and_unknown_fields(self):
        payload = {**VALID, "path": "/etc/passwd"}
        with self.assertRaises(DomainError) as raised:
            validate_composition(payload)
        self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_rejects_audio_or_subtitles_in_the_m1_silent_route(self):
        for field in ("audio_enabled", "subtitles_enabled"):
            with self.subTest(field=field):
                payload = {**VALID, field: True}
                with self.assertRaises(DomainError) as raised:
                    validate_composition(payload)
                self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_m1_subtitle_boolean_normalizes_to_none_mode(self):
        legacy_payload = {
            key: value for key, value in VALID.items()
            if key not in {"subtitle_mode", "subtitle_effect"}
        }
        normalized = validate_composition(legacy_payload)
        self.assertEqual(normalized["subtitle_mode"], "none")
        self.assertIsNone(normalized["subtitle_effect"])
        self.assertIs(normalized["subtitles_enabled"], False)

    def test_ass_subtitle_mode_requires_voice_audio_and_matching_boolean(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        payload = {
            **VALID, "audio_enabled": True, "audio_tracks": [voice],
            "subtitle_mode": "ass", "subtitles_enabled": True,
        }
        normalized = validate_composition(payload)
        self.assertEqual(normalized["subtitle_mode"], "ass")
        self.assertIsNone(normalized["subtitle_effect"])
        self.assertIs(normalized["subtitles_enabled"], True)

    def test_web_karaoke_mode_requires_voice_and_exclusive_subtitle_owner(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        payload = {
            **VALID, "audio_enabled": True, "audio_tracks": [voice],
            "subtitles_enabled": True, "subtitle_mode": "web", "subtitle_effect": "karaoke",
        }
        normalized = validate_composition(payload)
        self.assertEqual(normalized["subtitle_mode"], "web")
        self.assertEqual(normalized["subtitle_effect"], "karaoke")
        self.assertIs(normalized["subtitles_enabled"], True)

        bed = {**AUDIO_TRACK, "track_id": "bed", "kind": "music"}
        invalid = (
            {**payload, "subtitle_effect": None},
            {**payload, "draws_speech_text": True},
            {**VALID, "subtitles_enabled": True, "subtitle_mode": "web", "subtitle_effect": "karaoke"},
            {**VALID, "audio_enabled": True, "audio_tracks": [bed], "subtitles_enabled": True,
             "subtitle_mode": "web", "subtitle_effect": "karaoke"},
            {**payload, "subtitle_mode": "ass", "subtitle_effect": "karaoke"},
            {**VALID, "subtitle_effect": "karaoke"},
        )
        for composition in invalid:
            with self.subTest(composition=composition), self.assertRaises(DomainError):
                validate_composition(composition)

    def test_rejects_ass_without_voice_or_conflicting_mode(self):
        bed = {**AUDIO_TRACK, "track_id": "bed", "kind": "music"}
        cases = (
            {**VALID, "subtitle_mode": "ass", "subtitles_enabled": True},
            {**VALID, "audio_enabled": True, "audio_tracks": [bed], "subtitle_mode": "ass", "subtitles_enabled": True},
            {**VALID, "subtitle_mode": "other", "subtitles_enabled": False},
            {**VALID, "subtitle_mode": "none", "subtitles_enabled": True},
        )
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(DomainError) as raised:
                validate_composition(payload)
            self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_accepts_speech_anchors_bound_to_a_voice_track(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        payload = {**VALID, "audio_enabled": True, "audio_tracks": [voice], "speech_anchors": [SPEECH_ANCHOR]}
        self.assertEqual(validate_composition(payload), payload)

    def test_rejects_anchors_without_voice_and_duplicate_speech_owners(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        cases = (
            {**VALID, "speech_anchors": [SPEECH_ANCHOR]},
            {**VALID, "audio_enabled": True, "audio_tracks": [AUDIO_TRACK], "speech_anchors": [SPEECH_ANCHOR]},
            {
                **VALID, "audio_enabled": True, "audio_tracks": [voice],
                "subtitle_mode": "ass", "subtitles_enabled": True,
                "draws_speech_text": True,
            },
        )
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(DomainError):
                validate_composition(payload)

    def test_rejects_malformed_speech_anchor_specs(self):
        cases = (
            {**SPEECH_ANCHOR, "id": "../anchor"},
            {**SPEECH_ANCHOR, "word_id": "../../word"},
            {**SPEECH_ANCHOR, "action_id": "bad action"},
            {**SPEECH_ANCHOR, "offset_ms": True},
            {**SPEECH_ANCHOR, "offset_ms": 1001},
            {**SPEECH_ANCHOR, "path": "../../etc/passwd"},
        )
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        for anchor in cases:
            with self.subTest(anchor=anchor), self.assertRaises(DomainError):
                validate_composition({**VALID, "audio_enabled": True, "audio_tracks": [voice], "speech_anchors": [anchor]})

    def test_accepts_bounded_voice_and_bed_tracks_when_audio_is_explicitly_enabled(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice", "gain_db": 0.0}
        bed = {**AUDIO_TRACK, "track_id": "bed", "blob_ref": "B" * 16, "kind": "music", "gain_db": -20.0}
        payload = {**VALID, "audio_enabled": True, "audio_tracks": [voice, bed]}
        self.assertEqual(validate_composition(payload), payload)

    def test_audio_enablement_must_match_track_presence(self):
        for payload in (
            {**VALID, "audio_enabled": True},
            {**VALID, "audio_enabled": False, "audio_tracks": [AUDIO_TRACK]},
        ):
            with self.subTest(payload=payload), self.assertRaises(DomainError) as raised:
                validate_composition(payload)
            self.assertEqual(raised.exception.code, "INVALID_COMPOSITION")

    def test_rejects_invalid_audio_track_identifiers_paths_and_kinds(self):
        cases = (
            {**AUDIO_TRACK, "track_id": "../music"},
            {**AUDIO_TRACK, "blob_ref": "../../etc/passwd"},
            {**AUDIO_TRACK, "kind": "video"},
            {**AUDIO_TRACK, "path": "../../etc/passwd"},
        )
        for track in cases:
            with self.subTest(track=track), self.assertRaises(DomainError) as raised:
                validate_composition({**VALID, "audio_enabled": True, "audio_tracks": [track]})
            self.assertEqual(raised.exception.code, "INVALID_AUDIO_TRACK")

    def test_rejects_duplicate_track_ids_and_more_than_eight_tracks(self):
        duplicate = {**AUDIO_TRACK, "track_id": "music1"}
        with self.assertRaises(DomainError) as raised:
            validate_composition({**VALID, "audio_enabled": True, "audio_tracks": [AUDIO_TRACK, duplicate]})
        self.assertEqual(raised.exception.code, "INVALID_AUDIO_TRACK")

        tracks = [{**AUDIO_TRACK, "track_id": f"music{i}"} for i in range(9)]
        with self.assertRaises(DomainError) as raised:
            validate_composition({**VALID, "audio_enabled": True, "audio_tracks": tracks})
        self.assertEqual(raised.exception.code, "AUDIO_TRACK_LIMIT_EXCEEDED")

    def test_rejects_audio_mix_values_outside_pinned_bounds(self):
        cases = (
            {**AUDIO_TRACK, "offset_ms": 30_000},
            {**AUDIO_TRACK, "trim_start_ms": -1},
            {**AUDIO_TRACK, "trim_start_ms": 20_000, "trim_end_ms": 20_000},
            {**AUDIO_TRACK, "gain_db": 6.01},
            {**AUDIO_TRACK, "gain_db": float("nan")},
            {**AUDIO_TRACK, "fade_in_ms": -1},
            {**AUDIO_TRACK, "fade_in_ms": 15_000, "fade_out_ms": 5_001},
        )
        for track in cases:
            with self.subTest(track=track), self.assertRaises(DomainError) as raised:
                validate_composition({**VALID, "audio_enabled": True, "audio_tracks": [track]})
            self.assertEqual(raised.exception.code, "INVALID_AUDIO_TRACK")

    def test_validates_style_id_karaoke_style_and_audio_mix(self):
        voice = {**AUDIO_TRACK, "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice"}
        valid_mix = validate_composition({
            **VALID,
            "style_id": "cyber-hud",
            "audio_enabled": True,
            "audio_tracks": [voice],
            "subtitles_enabled": True,
            "subtitle_mode": "web",
            "subtitle_effect": "karaoke",
            "karaoke_style": {"active_color": "#00E5FF", "pause_bridge_ms": 180},
            "audio_mix": {"normalize": True, "duck_bgm_db": -12.0},
        })
        self.assertEqual(valid_mix["style_id"], "cyber-hud")
        self.assertEqual(valid_mix["karaoke_style"]["font_name"], "JetBrains Mono")
        self.assertEqual(valid_mix["karaoke_style"]["active_color"], "#00E5FF")
        self.assertEqual(valid_mix["karaoke_style"]["pause_bridge_ms"], 180)
        self.assertEqual(valid_mix["audio_mix"], {
            "normalize": True, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": -12.0,
        })

        with self.assertRaises(DomainError) as bad_style:
            validate_composition({**VALID, "style_id": "unknown-style"})
        self.assertEqual(bad_style.exception.code, "INVALID_STYLE")

        with self.assertRaises(DomainError) as bad_karaoke_mode:
            validate_composition({**VALID, "karaoke_style": {"active_color": "#FFFFFF"}})
        self.assertEqual(bad_karaoke_mode.exception.code, "INVALID_COMPOSITION")

        with self.assertRaises(DomainError) as bad_karaoke_css:
            validate_composition({
                **VALID, "audio_enabled": True, "audio_tracks": [voice],
                "subtitles_enabled": True, "subtitle_mode": "web", "subtitle_effect": "karaoke",
                "karaoke_style": {"pill_bg": "url(https://evil.test)"},
            })
        self.assertEqual(bad_karaoke_css.exception.code, "INVALID_KARAOKE_STYLE")

        with self.assertRaises(DomainError) as bad_mix:
            validate_composition({**VALID, "audio_mix": {"normalize": True}})
        self.assertEqual(bad_mix.exception.code, "INVALID_COMPOSITION")


if __name__ == "__main__":
    unittest.main()
