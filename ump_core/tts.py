"""Local Piper text-to-speech. No network, no new Python dependency."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Mapping

MAX_TTS_CHARS = 2000
SYNTHESIS_TIMEOUT_S = 120


class PiperUnavailable(Exception):
    """Piper binary or voice model is not present on this machine."""


class PiperFailed(Exception):
    """Piper ran but produced no usable audio."""


def resolve_piper(env: Mapping[str, str] | None = None) -> tuple[Path, Path]:
    env = os.environ if env is None else env
    raw_bin = env.get("UMP_PIPER_BIN") or shutil.which("piper") or ""
    raw_model = env.get("UMP_PIPER_MODEL") or ""
    binary = Path(raw_bin) if raw_bin else None
    model = Path(raw_model) if raw_model else None
    if binary is None or not binary.is_file() or not os.access(binary, os.X_OK):
        raise PiperUnavailable(
            f"piper binary not found or not executable: {binary or '<unset UMP_PIPER_BIN>'}"
        )
    if model is None or not model.is_file():
        raise PiperUnavailable(
            f"piper voice model not found: {model or '<unset UMP_PIPER_MODEL>'}"
        )
    return binary, model


def synthesize(text: str, output: Path, env: Mapping[str, str] | None = None) -> Path:
    """Render `text` to a WAV at `output` using the local Piper CLI.

    Text travels on stdin, never through a shell string, so quotes and shell
    metacharacters are spoken literally.
    """
    if not isinstance(text, str) or not text.strip():
        raise PiperFailed("text is empty")
    if len(text) > MAX_TTS_CHARS:
        raise PiperFailed(f"text exceeds {MAX_TTS_CHARS} characters")
    binary, model = resolve_piper(env)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    try:
        result = subprocess.run(
            [str(binary), "-m", str(model), "-f", str(output)],
            input=text, capture_output=True, text=True,
            timeout=SYNTHESIS_TIMEOUT_S, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output.unlink(missing_ok=True)
        raise PiperFailed(f"piper timed out after {SYNTHESIS_TIMEOUT_S}s") from exc
    except OSError as exc:
        raise PiperFailed(f"piper could not be executed: {exc}") from exc
    if result.returncode:
        output.unlink(missing_ok=True)
        raise PiperFailed(f"piper exited {result.returncode}: {result.stderr[-400:]}")
    if not output.exists() or output.stat().st_size == 0:
        output.unlink(missing_ok=True)
        raise PiperFailed("piper produced no audio")
    return output
