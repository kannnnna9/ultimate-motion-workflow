"""Hermes-native UMP adapter; all tool inputs are IDs or structured episode data."""
from __future__ import annotations

import copy
import fcntl
import hashlib
import json
import logging
import math
import os
import re
import secrets
import stat
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .assets import AssetStore
from .composition import COMPOSITION_SCHEMA
from .gateway import require_gateway_provenance
from .jobs import APPROVAL_PREVIOUS_STAGE, STAGE_KIND, DomainError, JobStore
from .worker import FIXTURES, ID, MEDIA, ROOT, _valid_words, episode_docs, owned, reconcile, submit, execute_run

_APPROVAL = re.compile(
    r'(?:UMP\s+APPROVE\s+([A-Za-z0-9_-]{16})\s+([1-9][0-9]{0,8})\s+'
    r'(brief|research|naskah|style|storyboard|script_style|preview)\s+([A-Za-z0-9_-]{16}))\Z')
_UNLOCK = re.compile(r'UMP\s+UNLOCK\s+([A-Za-z0-9_-]{16})\s+([1-9][0-9]{0,8})\s+([a-z][a-z0-9_.-]{0,127})\Z')
_AUDIO = re.compile(r'UMP VO ([A-Za-z0-9_-]{16}) ([1-9][0-9]{0,8})\Z')
_AUDIO_IMPORT = re.compile(
    r'UMP AUDIO ([A-Za-z0-9_-]{16}) ([1-9][0-9]{0,8}) ([a-z][a-z0-9_-]{0,47}) '
    r'(voice|music|sfx|ambience)\Z')
# ---- sentence approval ---------------------------------------------------
# The operator writes in Indonesian and should not have to type identifiers
# they never see. A clear sentence of approval is taken as approval; anything
# uncertain is classified "unclear" so the caller asks instead of guessing.
# The evidence is always the operator's inbound message text, never model output.
# A conditional or delegated sentence is not consent: "anggap saja setuju",
# "bisa dianggap setuju", "karena model bilang". Only a direct statement counts.
_HEDGE_WORDS = ("anggap", "menganggap", "dianggap", "anggapnya", "kalau", "kalo", "seandainya",
                "menurutku", "menurutmu", "kayaknya", "sepertinya", "mungkin",
                "bisa dianggap", "anggap saja", "model bilang", "asumsi",
                "nanti", "besok", "tunggu", "belum")
_APPROVE_WORDS = ("setuju", "setujui", "disetujui", "approved", "approve", "acc", "oke", "ok",
                  "okee", "okey", "okay", "oke setuju", "ok setuju", "oke aja", "ok sip",
                  "sip", "sipp", "sippp", "sip setuju", "sip gas", "oke gas", "gas lanjut",
                  "lanjut", "lanjutkan", "lanjutin", "gas", "gass", "gaskan", "gaskeun", "gaspol",
                  "siap", "deal", "cus", "cuss", "lgtm", "eksekusi",
                  "silakan lanjut", "boleh lanjut", "terima", "mantap", "cocok", "pas",
                  "bagus lanjut", "ya setuju", "iya setuju", "yoi", "boleh", "go",
                  "setuju banget", "fix", "okedeh", "oke deh", "oke lah", "okelah")
_REJECT_WORDS = ("tolak", "jangan", "batal", "tidak setuju", "gak setuju", "ga setuju",
                 "nggak setuju", "gak usah", "ga usah", "jangan lanjut", "belum setuju",
                 "salah", "ganti", "ulang", "revisi", "perbaiki", "kurang")
# Clear phrases meaning "no revision needed" must not trigger _REJECT_WORDS ("revisi")
# or bare negation tokens ("tidak"/"gak") when combined with an approval ("Setuju, gak ada revisi").
_NO_CHANGE_RE = re.compile(
    r"\b(?:tidak|gak|ga|nggak|ndak|tak|tanpa|no)\s+"
    r"(?:ada\s+|perlu\s+)?"
    r"(?:revisi|perubahan|ubah|diubah|diganti|diperbaiki|edit|masalah|komentar|catatan|kurang)\b"
)
# Stage words the operator may name to disambiguate which artefact they mean.
_STAGE_WORDS = {
    "brief": ("brief", "ringkasan", "ringkasan brief"),
    "research": ("riset", "research", "penelitian", "sumber"),
    "style": ("style", "gaya", "preset", "visual"),
    "naskah": ("naskah", "skrip", "script", "teks"),
    "storyboard": ("storyboard", "story board", "papan cerita", "panel"),
    "script_style": ("style frame", "style_frame", "frame", "contoh frame"),
    "preview": ("preview", "pratinjau", "preview video", "video preview"),
}
# Matched against whole words, never substrings: "kah" lives inside "naskahnya"
# and "apa" inside "apabila", so a substring test silently turned an approval
# into a question.
_QUESTION_WORDS = ("apa", "apakah", "kenapa", "mengapa", "gimana", "bagaimana",
                   "harus", "kalau", "sih", "kah", "bisakah", "bolehkah", "perlukah")

_EVENTS = {}
_EVENT_LOCK = threading.Lock()
_MAX_AUDIO = 20 * 1024 * 1024
_MAX_IMAGE = 20 * 1024 * 1024
_EXTRA_ARTIFACTS = {
    "source": "source.zip", "web_preview": "web-preview.html",
    "speech_timeline": "speech_timeline.json", "subtitles": "subtitles.ass",
}

# action -> (stages it may start from, stage it lands in)
# Every pipeline step is an explicit route; anything absent is INVALID_ACTION.
# import_naskah always lands in naskah_draft so an imported script still has to
# be approved before a style can be chosen.
# The style is decided before the script: research establishes the facts, the
# style establishes the visual register, and the script is written against it.
_STAGE_ROUTES = {
    'set_brief': (('intake',), 'brief_draft'),
    'research': (('brief_approved',), 'research_draft'),
    'select_style': (('research_approved',), 'style_approved'),
    'write_naskah': (('style_approved',), 'naskah_draft'),
    'import_naskah': (('style_approved',), 'naskah_draft'),
}


def _home():
    from hermes_constants import get_hermes_home
    return Path(get_hermes_home()).resolve()


def _store():
    root = owned(_home(), 'ump')
    root.mkdir(mode=0o700, exist_ok=True)
    return JobStore(root)


def _resolve_hermes_home():
    try:
        return _home()
    except ImportError:
        raw = os.environ.get('HERMES_HOME')
        return Path(raw).expanduser().resolve() if raw else (Path.home() / '.hermes').resolve()


def inbound(event, gateway, **_):
    """Observe original gateway metadata; this hook runs before gateway authorization."""
    from gateway.platforms.event import MessageType
    source = event.source
    if (getattr(source.platform, 'value', None) != 'telegram' or source.chat_type != 'dm'
            or not source.user_id or str(source.user_id) != str(source.chat_id)
            or getattr(source, 'is_bot', False) or not event.message_id):
        return
    raw = getattr(event, 'raw_message', None)
    if getattr(raw, 'forward_origin', None) or getattr(raw, 'via_bot', None) or getattr(raw, 'is_automatic_forward', False):
        return
    text = event.text or ''
    is_text = event.message_type == MessageType.TEXT and not event.media_urls and bool(text.strip())
    is_audio = ((_AUDIO.fullmatch(text) or _AUDIO_IMPORT.fullmatch(text))
                and len(event.media_urls or ()) == 1 and len(event.media_types or ()) == 1
                and event.media_types[0].startswith('audio/'))
    if not (is_text or is_audio):
        return
    if not gateway._is_user_authorized_for_source(source, allow_adapter_delegation=False):
        return
    key = (_home(), str(source.chat_id), str(source.user_id), str(event.message_id))
    now = time.monotonic()
    if is_text:
        _remember_command(key, text, now, thread_id=getattr(source, 'thread_id', '') or '',
                          reply_to=getattr(event, 'reply_to_message_id', None))
        return
    with _EVENT_LOCK:
        for stale in [k for k, v in _EVENTS.items() if now - v[0] > 600]:
            del _EVENTS[stale]
        if len(_EVENTS) < 512:
            _EVENTS.setdefault(key, (now, text, event.media_urls[0]))


def _event_key():
    from gateway.session_context import get_session_env
    platform, chat_type, chat, user, msg = (get_session_env(f'HERMES_SESSION_{tag}')
                                            for tag in ('PLATFORM', 'CHAT_TYPE', 'CHAT_ID', 'USER_ID', 'MESSAGE_ID'))
    if platform != 'telegram' or chat_type != 'dm' or not chat or chat != user or not msg:
        raise DomainError('OPERATOR_REQUIRED', 'use the current authorized Telegram DM')
    return _home(), chat, user, msg


def classify_approval(text, awaiting):
    """Return (verdict, stage) for one operator reply.

    verdict is "approve", "reject" or "unclear". A question is never an
    approval even when it contains an approval word, and a line that names two
    different artefacts is unclear rather than a guess between them.
    """
    raw = (text or "").strip(" \t\r\n\u200b\ufeff")
    if not raw:
        return "unclear", None
    # The documented command form carries the stage verbatim, so it is decided
    # before prose rules: a scrub through the language model (question marks,
    # hedges, the word "approve" on its own) must not downgrade an exact line.
    command = _APPROVAL.fullmatch(" ".join(raw.split()))
    if command:
        return "approve", command.group(3)
    lines = [line.strip(" \t\r\u200b\ufeff") for line in raw.splitlines() if line.strip()]
    if not lines or len(lines) > 4 or any(line.startswith(("'", ">")) for line in lines):
        return "unclear", None
    joined = " ".join(lines)
    if len(joined) > 280 or re.search(r'["“”«»`]|\bUMP\s+(?:APPROVE|UNLOCK)\b', joined, re.I):
        return "unclear", None
    low = " ".join(joined.lower().split())
    # A question about approving is not an approval ("setujui?", "harus setuju gak sih").
    raw_words = set(re.findall(r"[a-z]+", low))
    if "?" in low or raw_words & set(_QUESTION_WORDS):
        return "unclear", None

    def phrase_hit(table, tok_set):
        return any(
            (set(re.findall(r"[a-z]+", phrase)) <= tok_set) if " " in phrase else (phrase in tok_set)
            for phrase in table
        )

    # A hedged or hypothetical line is not consent (whole-word/phrase check).
    if phrase_hit(_HEDGE_WORDS, raw_words):
        return "unclear", None
    # Negation wins over any approve word the sentence also contains:
    # "jangan lanjut" and "gak setuju" both carry an approve token.
    # Phrase lists are matched as whole words: "pas" must not fire inside
    # "napas", and "ganti" must stay a rejection even next to "setuju".
    # Explicit no-change statements ("gak ada revisi") are scrubbed first so they do not invert approval.
    scrubbed = _NO_CHANGE_RE.sub(" ", low)
    words = set(re.findall(r"[a-z]+", scrubbed))

    if phrase_hit(_REJECT_WORDS, words):
        return "reject", None
    if words & {"no", "not", "tidak", "nggak", "gak", "ga", "bukan"}:
        return "reject", None
    if words & {"bilang", "katanya", "contoh", "kutip", "tulis", "ketik", "ujar"}:
        return "unclear", None
    approve = phrase_hit(_APPROVE_WORDS, words) or bool(re.fullmatch(r"(?:ya+|iya+|yes+|yep|yup|go+)[!.]*", low))
    if not approve:
        return "unclear", None

    def _stage_match(w):
        return bool(re.search(rf"\b{re.escape(w)}(?:-?nya)?\b", low))

    named = {stage for stage, stage_words in _STAGE_WORDS.items() if any(_stage_match(w) for w in stage_words)}
    # "style frame" mentions both the style and the frame; the longer phrase is
    # the one the operator meant, so a specific stage beats a substring match.
    for stage, stage_words in _STAGE_WORDS.items():
        if any(' ' in w and _stage_match(w) for w in stage_words):
            named = {stage} | {s for s in named if s != 'style' or stage != 'script_style'}
            break
    # `style_frame` and `frame-nya` are ordinary spellings of the frame stage.
    if 'script_style' in named or re.search(r'\bstyle[_-]?frame(?:-?nya)?\b|\bframe(?:-?nya)?\b', low):
        named = {s for s in named if s != 'style'} | {'script_style'}
    if len(named) > 1:
        # "setuju brief dan riset" commits to two things at once: ask, never guess.
        return "unclear", None
    stage = next(iter(named)) if named else awaiting
    return "approve", stage


def _command_path():
    """Profile-local offers and operator receipts shared with tool processes."""
    return _home() / 'ump' / 'approvals.json'


@contextmanager
def _approval_ledger():
    """Keep gateway writes and tool claims atomic across processes."""
    path = _command_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(path.read_text()) if path.is_file() else {}
        yield data
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(data))
        os.chmod(tmp, 0o600)
        tmp.replace(path)


def _offer_key(key, thread_id):
    return f'offer:{key[1]}:{key[2]}:{thread_id or ""}'


def _earlier_message(first, second):
    # Telegram's numeric message IDs increase within the chat.
    return int(first) < int(second) if first.isdecimal() and second.isdecimal() else first != second


def _offer_approval(store, job, artifact):
    """Remember the review target returned to this Telegram conversation before its reply."""
    try:
        key = _event_key()
    except (ImportError, DomainError):
        return
    try:
        from gateway.session_context import get_session_env
        thread_id = get_session_env('HERMES_SESSION_THREAD_ID')
    except ImportError:
        thread_id = os.environ.get('HERMES_SESSION_THREAD_ID', '')
    current = store.get(job)
    row = next((a for a in current['artifacts'] if a['id'] == artifact and a['rev'] == current['rev']), None)
    if row is None:
        return
    stage = next((stage for stage, previous in APPROVAL_PREVIOUS_STAGE.items()
                  if previous == current['stage'] and STAGE_KIND[stage] == row['kind']), None)
    if stage is None:
        return
    target = {'job': job, 'rev': row['rev'], 'stage': stage, 'artifact': artifact}
    slot = _offer_key(key, thread_id)
    with _approval_ledger() as data:
        previous = data.get(slot, {})
        previous_id = previous.get('message_id', '')
        if previous_id.isdecimal() and key[3].isdecimal() and int(previous_id) > int(key[3]):
            return
        targets = previous.get('targets', []) if previous_id == key[3] else []
        if target not in targets:
            targets.append(target)
        data[slot] = {'message_id': key[3], 'targets': targets}


def _offer_current_pending_artifact(store, job_id):
    """Auto-register the single pending review artifact for plain-reply binding."""
    current = store.get(job_id)
    pending_stage = next((st for st, prev in APPROVAL_PREVIOUS_STAGE.items() if prev == current['stage']), None)
    if pending_stage is None:
        return None
    kind = STAGE_KIND.get(pending_stage)
    matches = [a for a in current['artifacts'] if a['rev'] == current['rev'] and a['kind'] == kind]
    if len(matches) == 1:
        _offer_approval(store, job_id, matches[0]['id'])
        return matches[0]['id']
    return None


def _remember_command(key, text, now, *, thread_id='', reply_to=None):
    """Bind this inbound message to the exact command or a previously shown review target."""
    lines = [line.strip(" \t\r\u200b\ufeff") for line in (text or '').strip().splitlines() if line.strip()]
    if not lines:
        return
    command = ' '.join(lines[0].split())
    match = _APPROVAL.fullmatch(command)
    unlock = _UNLOCK.fullmatch(command)
    if match or unlock:
        if len(lines) > 1 and not (match and len(lines) == 2 and lines[1].lower() in ('go', 'lanjut')):
            return
        verdict, stage = ('approve', match[3]) if match else ('unclear', None)
    else:
        if len(lines) > 4:
            return
        candidate = ' '.join(lines)
        if len(candidate) > 280:
            return
        verdict, stage = classify_approval(candidate, awaiting=None)
        if verdict not in ('approve', 'reject'):
            return
    stamp = f'{key[1]}:{key[2]}:{key[3]}'
    with _approval_ledger() as data:
        for expired in [k for k, v in data.items() if 'at' in v and not 0 <= now - v['at'] <= 600]:
            del data[expired]
        if stamp in data:
            return
        if match:
            entry = {'job': match[1], 'rev': int(match[2]), 'stage': match[3], 'artifact': match[4],
                     'command': command}
        elif unlock:
            entry = {'job': unlock[1], 'rev': int(unlock[2]), 'scope': unlock[3], 'command': command}
        else:
            offer = data.get(_offer_key(key, thread_id), {})
            candidates = [t for t in offer.get('targets', ()) if stage is None or t['stage'] == stage]
            offered_after = offer.get('message_id', '')
            reply_matches_turn = not reply_to or _earlier_message(offered_after, str(reply_to))
            if len(candidates) == 1 and _earlier_message(offered_after, key[3]) and reply_matches_turn:
                entry = {**candidates[0], 'verdict': verdict}
            else:
                entry = {}  # An unbound reply cannot acquire a target on redelivery.
        data[stamp] = {**entry, 'at': now}


def _claimed_command(expected, job_id, rev, *, consume=True):
    """Validate only the current DM receipt. Retries may reuse it for the identical approval."""
    try:
        key = _event_key()
    except (ImportError, DomainError):
        return False
    if not _command_path().is_file():
        return False
    stamp = f'{key[1]}:{key[2]}:{key[3]}'
    with _approval_ledger() as data:
        entry = data.get(stamp, {})
        if (entry.get('job') != job_id or entry.get('rev') != rev or entry.get('used')
                or not 0 <= time.monotonic() - entry['at'] <= 600):
            return False
        approval = _APPROVAL.fullmatch(expected)
        if approval:
            matches = entry.get('stage') == approval[3] and entry.get('artifact') == approval[4]
        elif expected in STAGE_KIND:
            matches = entry.get('stage') == expected
        else:
            matches = entry.get('command') == expected
        if not matches:
            return False
        if entry.get('verdict') == 'reject':
            raise DomainError('APPROVAL_REJECTED', 'the operator declined')
        if consume:
            entry['used'] = True
        return True


def _authorization(expected, job_id=None, rev=None, code="EXPLICIT_APPROVAL_REQUIRED"):
    require_gateway_provenance()
    if job_id is not None:
        if _claimed_command(expected, job_id, rev, consume=not bool(_APPROVAL.fullmatch(expected))):
            return "ok"
        raise DomainError(
            "APPROVAL_UNCLEAR",
            "Check the current job stage. The pending artifact is registered for this chat—show it if needed and "
            "ask the operator once for a short plain reply such as Setuju, Ok, Lanjut, or Gas. "
            "NEVER ask the operator to type 'UMP APPROVE' or any job/artifact IDs or random tokens.",
        )
    try:
        key = _event_key()
    except DomainError:
        raise DomainError(code, 'the current operator message must provide the requested attachment') from None
    with _EVENT_LOCK:
        entry = _EVENTS.get(key)
        if entry and entry[1] == expected and time.monotonic() - entry[0] <= 600 and entry[2] is not None:
            _EVENTS[key] = (entry[0], '', None)
            return entry[2]
    raise DomainError(code, 'the current operator message must provide the requested attachment')


def _read_audio_attachment(requested):
    """Read only the current owned Telegram audio, without following aliases."""
    from gateway.platforms.base import get_audio_cache_dir
    home = _home()
    cache = Path(get_audio_cache_dir())
    if cache not in (home / 'cache/audio', home / 'audio_cache') or cache.resolve() != cache:
        raise DomainError('INVALID_ATTACHMENT', 'runtime audio cache outside profile')
    path = Path(requested or '')
    if path.parent != cache or not re.fullmatch(
            r'audio_[0-9a-f]{12}\.(mp3|ogg|wav|m4a|opus|aac|flac|webm)', path.name):
        raise DomainError('INVALID_ATTACHMENT', 'expected the current Telegram audio attachment')
    source = owned(cache, path.name)
    try:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or not 0 < info.st_size <= _MAX_AUDIO):
                raise DomainError('INVALID_ATTACHMENT', 'audio must be a regular owned file up to 20 MiB')
            data = stream.read(_MAX_AUDIO + 1)
    except OSError as exc:
        raise DomainError('INVALID_ATTACHMENT', 'cached audio no longer available') from exc
    if not 0 < len(data) <= _MAX_AUDIO:
        raise DomainError('INVALID_ATTACHMENT', 'audio exceeds size limit')
    return data, source.suffix.lower()


def _parse_audio_probe(probe, suffix):
    from .composition import MAX_AUDIO_DURATION_MS, _AUDIO_FORMATS

    if not isinstance(probe, dict) or not isinstance(probe.get("format"), dict):
        raise DomainError("INVALID_AUDIO_METADATA", "ffprobe returned no format metadata")
    streams = probe.get("streams")
    if not isinstance(streams, list) or any(not isinstance(stream, dict) for stream in streams):
        raise DomainError("INVALID_AUDIO_METADATA", "ffprobe returned no valid stream list")
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    other_streams = []
    for stream in streams:
        if stream.get("codec_type") == "audio":
            continue
        disposition = stream.get("disposition")
        if not isinstance(disposition, dict) or disposition.get("attached_pic") not in (1, "1", True):
            other_streams.append(stream)
    if len(audio_streams) != 1 or other_streams:
        raise DomainError("INVALID_AUDIO_METADATA", "attachment must contain exactly one audio stream")
    stream = audio_streams[0]
    codec = stream.get("codec_name")
    audio_format = _AUDIO_FORMATS.get(suffix)
    format_names = probe["format"].get("format_name")
    names = set(format_names.split(",")) if isinstance(format_names, str) else set()
    if (audio_format is None or not isinstance(codec, str) or codec not in audio_format["codecs"]
            or not names.intersection(audio_format["format_names"])):
        raise DomainError("UNSUPPORTED_AUDIO_FORMAT", "codec or container is not in the supported audio set")
    try:
        seconds = float(probe["format"]["duration"])
        duration_ms = int(round(seconds * 1000))
        sample_rate = int(stream["sample_rate"])
        channels = int(stream["channels"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise DomainError("INVALID_AUDIO_METADATA", "ffprobe returned invalid duration or stream values") from exc
    if (not math.isfinite(seconds) or not 1 <= duration_ms <= MAX_AUDIO_DURATION_MS
            or sample_rate < 1 or channels < 1):
        raise DomainError("INVALID_AUDIO_METADATA", "audio duration or stream values are outside bounds")
    return {
        "codec": codec,
        "media_type": audio_format["media_type"],
        "source_format": audio_format["source_format"],
        "duration_ms": duration_ms,
        "sample_rate": sample_rate,
        "channels": channels,
    }


def _probe_audio_file(path):
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-max_streams", "8",
             "-show_entries", "format=format_name,duration:stream=codec_type,codec_name,sample_rate,channels,disposition",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DomainError("AUDIO_PROBE_FAILED", "local FFprobe could not inspect the audio attachment") from exc
    if result.returncode:
        raise DomainError("INVALID_AUDIO_METADATA", "FFprobe rejected the audio attachment")
    try:
        probe = json.loads(result.stdout)
    except (TypeError, ValueError) as exc:
        raise DomainError("INVALID_AUDIO_METADATA", "FFprobe returned malformed JSON") from exc
    return _parse_audio_probe(probe, Path(path).suffix.lower())


def _attachment(store, job_id, requested):
    data, suffix = _read_audio_attachment(requested)
    name = secrets.token_urlsafe(12) + suffix
    directory = owned(store.root, Path('jobs') / job_id / 'voice')
    directory.mkdir(mode=0o700, exist_ok=True)
    target = directory / name
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as destination:
        destination.write(data)
    return name



def _read_image_attachment(requested):
    """Read only the current owned Telegram image, without following aliases."""
    from gateway.platforms.base import get_image_cache_dir
    home = _home()
    cache = Path(get_image_cache_dir())
    if cache not in (home / 'cache/images', home / 'image_cache') or cache.resolve() != cache:
        raise DomainError('INVALID_ATTACHMENT', 'runtime image cache outside profile')
    path = Path(requested or '')
    if path.parent != cache or not re.fullmatch(r'img_[0-9a-f]{12}[.](jpg|jpeg|png|webp)', path.name):
        raise DomainError('INVALID_ATTACHMENT', 'expected the current Telegram image attachment')
    source = owned(cache, path.name)
    try:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            import stat
            st = os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or not 0 < st.st_size <= _MAX_IMAGE:
                raise DomainError('INVALID_ATTACHMENT', 'image must be a regular owned file up to 20 MiB')
            data = stream.read(_MAX_IMAGE + 1)
    except OSError as exc:
        raise DomainError('INVALID_ATTACHMENT', 'cached image no longer available') from exc
    if not 0 < len(data) <= _MAX_IMAGE:
        raise DomainError('INVALID_ATTACHMENT', 'image exceeds size limit')
    return data, source.suffix.lower()


def _image_attachment(store, job_id, requested):
    """Copy the current Telegram image into the job's storyboard slot."""
    data, suffix = _read_image_attachment(requested)
    name = secrets.token_urlsafe(12) + suffix
    directory = owned(store.root, Path('jobs') / job_id / 'storyboard')
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / name).open('xb') as destination:
        destination.write(data)
    return name


def _check_keys(data, required, optional=()):
    if not isinstance(data, dict) or not set(required) <= data.keys() or data.keys() - set(required) - set(optional):
        raise DomainError('INVALID_PAYLOAD', 'unexpected or missing fields')


def _identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise DomainError('INVALID_ID', 'expected an opaque job, run or artifact ID')
    return value


def _revision(value):
    if type(value) is not int or not 0 < value <= 999999999:
        raise DomainError('INVALID_REVISION', 'expected a positive integer revision')
    return value


def _assets(store, payload):
    action = payload.get('action') if isinstance(payload, dict) else None
    shapes = {
        'list': (('action',), ()),
        'create_svg': (('action', 'asset_id', 'svg', 'source', 'provenance', 'license'),
                       ('seed', 'parameters', 'locked')),
        'import_image': (('action', 'asset_id', 'attachment', 'source', 'provenance', 'license'),
                         ('locked',)),
    }
    shape = shapes.get(action)
    if shape is None:
        raise DomainError('INVALID_ACTION', 'unsupported asset operation')
    _check_keys(payload, *shape)
    assets = AssetStore(store.root)
    if action == 'list':
        return assets.list()
    if action == 'create_svg':
        return assets.add_svg(
            payload['asset_id'], payload['svg'], source=payload['source'],
            provenance=payload['provenance'], license=payload['license'],
            seed=payload.get('seed'), parameters=payload.get('parameters'),
            locked=payload.get('locked', False),
        )
    data, suffix = _read_image_attachment(payload['attachment'])
    return assets.add_image(
        payload['asset_id'], data, f"attachment{suffix}", source=payload['source'],
        provenance=payload['provenance'], license=payload['license'],
        locked=payload.get('locked', False),
    )


def _catalog():
    registry = json.loads((ROOT / 'styles/registry.json').read_text(encoding='utf-8'))
    styles = []
    for row in registry['styles']:
        item = {key: row[key] for key in ('id', 'name', 'status', 'summary') if key in row}
        try:
            manifest = _manifest(row)
        except (DomainError, OSError, ValueError):
            item['renderable'] = False
        else:
            item['renderable'] = True
            for key in ('palette', 'typography', 'layout', 'motion', 'caption_safe_area'):
                item[key] = manifest[key]
        styles.append(item)
    return {'default': registry['default'], 'styles': styles}


def _manifest(row):
    # Discovery runs inside a Hermes-scoped package. The renderer additionally
    # runs the full T3 manifest validation in its standalone subprocess.
    style = row['id']
    path = owned(ROOT, row.get('manifest', f'styles/{style}/preset.json'))
    doc = json.loads(path.read_text(encoding='utf-8'))
    if doc.get('id') != style or doc.get('version') != 1:
        raise DomainError('INVALID_STYLE', 'preset manifest ID/version mismatch')
    for name in (doc['entry'], *doc['assets']):
        if not owned(path.parent, name).is_file():
            raise DomainError('INVALID_STYLE', 'preset is missing a required file')
    return doc


def _snapshot(store, job, rev):
    path = owned(store.root, Path('jobs') / job / 'revisions' / str(rev) / 'input.json')
    return json.loads(path.read_text(encoding='utf-8'))


def _check_patch(store, job, rev, patch):
    if '.' in (__package__ or ''):
        from ..templates.episode.validate import _check
    else:
        from templates.episode.validate import _check
    allowed = ('brand', 'naskah', 'cue', 'cues', 'style_id', 'fixture', 'voice_words', 'brief', 'sources')
    _check_keys(patch, (), allowed)
    if not patch or len(json.dumps(patch, allow_nan=False)) > 131072:
        raise DomainError('INVALID_PAYLOAD', 'revision is empty or too large')
    if 'fixture' in patch and patch['fixture'] is not None and patch['fixture'] not in FIXTURES:
        raise DomainError('INVALID_PAYLOAD', 'unknown bundled fixture')
    if 'voice_words' in patch and patch['voice_words'] is not None and not _valid_words({'words': patch['voice_words']}):
        raise DomainError('INVALID_AUDIO_TIMING', 'supply measured word timestamps only')
    if 'cues' in patch:
        if not isinstance(patch['cues'], dict):
            raise DomainError('INVALID_PAYLOAD', 'cues must be an object indexed by cue ID')
        for key, entry in patch['cues'].items():
            _check_keys(entry, ('t_ms',))
            if not re.fullmatch(r'c[0-9]{3}', key) or type(entry['t_ms']) is not int or not 0 <= entry['t_ms'] <= 175000:
                raise DomainError('INVALID_TIMESTAMP', 'cue override requires a valid cue ID and millisecond position')
    old = _snapshot(store, job, rev)
    if 'brand' in patch and isinstance(patch['brand'], dict) and 'style_id' in patch['brand']:
        patch = {**patch, 'style_id': patch['brand']['style_id']}
    merged = JobStore._merge(old, patch)
    if merged.get('fixture') and any(merged.get(k) is not None for k in ('brand', 'naskah', 'cue')):
        raise DomainError('INVALID_PAYLOAD', 'choose the fixture or custom episode documents')
    cue = None
    if not merged.get('fixture') and not any(merged.get(k) is not None for k in ('brand', 'naskah', 'cue')):
        if any(k in patch for k in ('cues', 'voice_words')):
            raise DomainError('EPISODE_REQUIRED', 'first provide an episode')
        style = merged.get('style_id')
        if style is None:
            return patch
    else:
        brand, naskah, cue = episode_docs(copy.deepcopy(merged))
        for doc in (brand, naskah, cue):
            doc['episode'] = 'episode'
        errors = _check('episode', brand, naskah, cue)
        if errors:
            raise DomainError('INVALID_EPISODE', errors[0][:300])
        if set(merged.get('cues', {})) - {c['id'] for c in cue['cues']}:
            raise DomainError('UNKNOWN_CUE', 'cue override does not exist in the episode')
        style = brand['style_id']
    if not isinstance(style, str):
        raise DomainError('INVALID_STYLE', 'expected a preset ID')
    if not any(item['id'] == style and item['renderable'] for item in _catalog()['styles']):
        raise DomainError('INVALID_STYLE', 'preset is not renderable')
    if any(k in patch for k in ('naskah', 'fixture')) and 'voice_words' not in patch:
        patch = {**patch, 'voice_words': None}
    if cue is not None and (patch.get('fixture') in FIXTURES or 'cue' in patch):
        # T2 annotation looks up only the canonical cue-ID index.
        patch = {**patch, 'cues': {c['id']: {'t_ms': c['t_ms']} for c in cue['cues']}}
    return patch


def _stage_action(store, job, rev, action, target, payload):
    """Apply one pipeline step and record the transition.

    The revision is captured before mutating so the documented flow of
    `revise` -> `advance` -> `_job` stays consistent with rev increments.
    """
    _revision(rev)
    note = None
    if action == 'set_brief':
        patch = payload['patch']
        _check_keys(patch, ('brief',))
        if not isinstance(patch['brief'], str) or not patch['brief'].strip() or len(patch['brief']) > 12000:
            raise DomainError('INVALID_PAYLOAD', 'brief must be text up to 12000 characters')
        store.revise(job, rev, {'brief': patch['brief']})
    elif action == 'research':
        sources = payload['sources']
        if not isinstance(sources, list) or not sources:
            raise DomainError('RESEARCH_REQUIRED', 'record at least one source')
        for index, item in enumerate(sources):
            _check_keys(item, ('id', 'url'), ('title', 'note'))
            if not isinstance(item['id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', item['id']):
                raise DomainError('INVALID_PAYLOAD', f'sources[{index}].id')
            if not isinstance(item['url'], str) or not item['url'].startswith(('https://', 'http://')):
                raise DomainError('INVALID_PAYLOAD', f'sources[{index}].url')
        current = _snapshot(store, job, _current_rev(store, job))
        if isinstance(current.get('sources'), list) and current['sources']:
            existing = {item['id'] for item in current['sources']}
            incoming = [item['id'] for item in sources]
            if len(incoming) != len(set(incoming)) or existing.intersection(incoming):
                raise DomainError('DUPLICATE_SOURCE_ID', 'source IDs must be unique')
            sources = current['sources'] + sources
        elif len({item['id'] for item in sources}) != len(sources):
            raise DomainError('DUPLICATE_SOURCE_ID', 'source IDs must be unique')
        store.revise(job, rev, {'sources': sources})
    elif action in ('write_naskah', 'import_naskah'):
        if action == 'import_naskah':
            note = payload.get('origin') or 'imported'
            if note != 'imported':
                raise DomainError('INVALID_PAYLOAD', 'origin must be "imported"')
        _check_fact_refs(store, job, payload['naskah'], payload['cue'])
        store.revise(job, rev, {'naskah': payload['naskah'], 'cue': payload['cue']})
    elif action == 'select_style':
        style = payload['style_id']
        if not isinstance(style, str):
            raise DomainError('INVALID_STYLE', 'expected a preset ID')
        if not any(item['id'] == style and item['renderable'] for item in _catalog()['styles']):
            raise DomainError('INVALID_STYLE', 'preset is not renderable')
        current = _snapshot(store, job, rev)
        if 'brand' not in current:
            template = json.loads((ROOT / 'templates/episode/episodes/_contoh/brand.json').read_text(encoding='utf-8'))
            template['style_id'] = style
            store.revise(job, rev, {'brand': template})
            rev = _current_rev(store, job)
        else:
            store.revise(job, rev, {'style_id': style})

    new_rev = _current_rev(store, job)
    origin = 'imported' if note == 'imported' else None
    return store.advance(job, new_rev, action, expect=store.stage_of(job), to=target,
                         note=note, origin=origin)


def _current_rev(store, job):
    return store.get(job)['rev']


def _repair_budget(store, job, rev):
    from . import resources, sandbox

    payload = store.get_revision_payload(job, rev)
    custom = isinstance(payload.get('composition'), dict)
    metadata = payload.get('composition', {}).get('metadata', {}) if custom else {}
    audio_enabled = isinstance(metadata, dict) and metadata.get('audio_enabled') is True
    workload = 'custom_repair' if custom else 'legacy_repair'
    projection = resources.estimate_render_projection(workload, audio_enabled=audio_enabled)
    try:
        sample = resources.probe_resources(
            data_root=store.root, root=Path('/'), temp_root=sandbox.SHM_ROOT,
        )
    except (OSError, ValueError) as exc:
        return {'decision': 'stop', 'reasons': ['resource_probe_failed'], 'detail': str(exc)[:300]}
    phase = projection['phases']['initial']
    sample['projected_temp_bytes'] = phase['temporary_bytes']
    budget = resources.check_budget(sample, phase['data_root_bytes'], workload)
    budget['phase'] = 'initial'
    return budget


def _check_fact_refs(store, job, naskah, cue):
    """Every beat must cite a source that the research step actually recorded."""
    if not isinstance(naskah, dict) or not isinstance(naskah.get('beats'), list):
        raise DomainError('INVALID_PAYLOAD', 'naskah.beats must be a list')
    if not isinstance(cue, dict) or not isinstance(cue.get('cues'), list):
        raise DomainError('INVALID_PAYLOAD', 'cue.cues must be a list')
    snapshot = _snapshot(store, job, _current_rev(store, job))
    known = {item['id'] for item in snapshot.get('sources', []) if isinstance(item, dict) and 'id' in item}
    if not known:
        raise DomainError('RESEARCH_REQUIRED', 'record sources before writing the script')
    beats = {}
    for index, beat in enumerate(naskah['beats']):
        if not isinstance(beat, dict) or not isinstance(beat.get('id'), str):
            raise DomainError('INVALID_PAYLOAD', f'naskah.beats[{index}].id')
        refs = beat.get('fact_refs')
        if not isinstance(refs, list) or not refs:
            raise DomainError('FACT_REFS', f"{beat['id']} has no fact_refs")
        unknown = [ref for ref in refs if ref not in known]
        if unknown:
            raise DomainError('FACT_REFS', f"{beat['id']} cites unknown source {unknown[0]}")
        beats[beat['id']] = refs
    for index, item in enumerate(cue['cues']):
        if not isinstance(item, dict) or item.get('beat') not in beats:
            raise DomainError('INVALID_PAYLOAD', f'cue.cues[{index}].beat')


def _artifact(store, job, artifact):
    row = next((a for a in store.get(job)['artifacts'] if a['id'] == artifact), None)
    if not row:
        raise DomainError('NOT_FOUND', 'artifact')
    rel = Path(row['path'])
    expected_name = MEDIA.get(row['kind'], _EXTRA_ARTIFACTS.get(row['kind']))
    accepted_names = {expected_name}
    if row['kind'] == 'subtitles':
        accepted_names.add('subtitles.json')
    if (len(rel.parts) != 3 or rel.parts[0] != 'runs' or not ID.fullmatch(rel.parts[1])
            or rel.name not in accepted_names):
        raise DomainError('INVALID_ARTIFACT', 'not a registered worker output')
    path = owned(store.root, rel)
    if not path.is_file() or path.stat().st_size == 0:
        raise DomainError('INVALID_ARTIFACT', 'file missing or empty')
    return {**row, 'job_id': job, 'path': str(path)}


def _job(store, action, payload):
    shape = {
        'create': (('brief',), ('mode', 'requirements')), 'get': (('job_id',), ('run_id',)),
        'write_composition': (('job_id', 'rev', 'value'), ()),
        'import_audio': (('job_id', 'rev', 'track_id', 'kind'), ()),
        'synthesize_voice': (('job_id', 'rev', 'track_id', 'text'), ()),
        'synthesize_bgm': (('job_id', 'rev', 'track_id', 'duration_ms'), ('mood', 'style_id', 'seed')),
        'synthesize_sfx': (('job_id', 'rev', 'track_id', 'duration_ms', 'sfx_cues'), ('seed',)),
        'revise': (('job_id', 'rev'), ('patch', 'import_voice')),
        'annotate': (('job_id', 'rev', 't_ms', 'text'), ('cue_id',)),
        'approve': (('job_id', 'rev', 'stage', 'artifact_id'), ()),
        'set_brief': (('job_id', 'rev', 'patch'), ()),
        'research': (('job_id', 'rev', 'sources'), ()),
        'write_naskah': (('job_id', 'rev', 'naskah', 'cue'), ()),
        'import_naskah': (('job_id', 'rev', 'naskah', 'cue'), ('origin',)),
        'select_style': (('job_id', 'rev', 'style_id'), ()),
        'attach_storyboard': (('job_id', 'rev', 'storyboard'), ()),
        'lock': (('job_id', 'rev', 'scope'), ()),
        'unlock': (('job_id', 'rev', 'scope'), ()),
        'rollback': (('job_id', 'rev', 'source_rev'), ()),
        'repair': (('job_id', 'rev', 'review'), ('initial_rev', 'issue_id', 'request_id', 'patch', 'value')),
        'check_subagent_config': ((), ('configured_providers',)),
        'prepare_illustrator_handoff': (
            ('job_id', 'rev', 'beats'),
            ('word_timings', 'style_id', 'duration_frames', 'audio', 'language', 'revision_round', 'revision_feedback', 'configured_providers'),
        ),
        'apply_illustrator_output': (
            ('job_id', 'rev', 'output'),
            ('composition_meta', 'revision_round', 'configured_providers'),
        ),
        'prepare_critic_handoff': (
            ('job_id', 'rev', 'artifact_id'),
            ('holds', 'beats', 'revision_round', 'configured_providers'),
        ),
        'evaluate_critic_report': (
            ('job_id', 'rev', 'artifact_id', 'report'),
            ('revision_round', 'configured_providers'),
        ),
    }.get(action)
    if shape is None:
        raise DomainError('INVALID_ACTION', 'unsupported job operation')
    _check_keys(payload, *shape)
    if action == 'create':
        brief = payload['brief']
        if not isinstance(brief, str) or len(brief) > 12000:
            raise DomainError('INVALID_PAYLOAD', 'brief must be text up to 12000 characters')
        return store.create(brief, mode=payload.get('mode', 'collaborative'),
                            requirements=payload.get('requirements'))
    if action == 'check_subagent_config':
        from .subagent import inspect_delegation_config

        return inspect_delegation_config(
            _resolve_hermes_home(),
            configured_providers=payload.get('configured_providers'),
        )
    job = _identifier(payload['job_id'])
    current = store.get(job)
    if action in _STAGE_ROUTES:
        allowed, target = _STAGE_ROUTES[action]
        if current['stage'] not in allowed:
            raise DomainError('STAGE_ORDER', f"{action} requires {allowed[0]}..{allowed[-1]} (at {current['stage']})")
        return _stage_action(store, job, payload['rev'], action, target, payload)
    if action == 'get':
        reconcile(store, job)
        data = store.get(job)
        if 'run_id' in payload:
            run = store.get_run(_identifier(payload['run_id']))
            if run['job_id'] != job:
                raise DomainError('NOT_FOUND', 'run')
            data['run'] = {k: run[k] for k in ('run_id', 'job_id', 'rev', 'target', 'status', 'error', 'artifact_id')}
        _offer_current_pending_artifact(store, job)
        return data
    rev = _revision(payload['rev'])
    if action == 'repair':
        from .repair import repair_job

        if 'patch' in payload and 'value' in payload:
            raise DomainError('INVALID_PAYLOAD', 'provide patch or value, not both')
        repair_patch = payload.get('patch')
        if repair_patch is not None:
            repair_patch = _check_patch(store, job, rev, repair_patch)
        budget = _repair_budget(store, job, rev)
        return repair_job(
            store, job, rev, payload['review'],
            initial_rev=_revision(payload['initial_rev']) if 'initial_rev' in payload else None,
            issue_id=payload.get('issue_id'), request_id=payload.get('request_id'),
            patch=repair_patch, value=payload.get('value'),
            budget_ok=budget.get('decision') == 'allow', budget=budget,
        )
    if action == 'unlock':
        require_gateway_provenance()
        scope = payload['scope']
        command = f'UMP UNLOCK {job} {rev} {scope}'
        if not _claimed_command(command, job, rev):
            raise DomainError('UNLOCK_AUTHORIZATION_REQUIRED', 'a matching explicit unlock command is required')
        key = _event_key()
        evidence = {
            'job_id': job, 'rev': rev, 'scope': scope,
            'message_id': key[3], 'chat_id': key[1],
        }
        return store.unlock_scope(job, rev, scope, evidence=evidence)
    if rev != current['rev']:
        raise DomainError('STALE_REVISION', f"expected {current['rev']}")
    if action == 'prepare_illustrator_handoff':
        from .subagent import build_illustrator_handoff

        return build_illustrator_handoff(
            store, job, rev,
            hermes_home=_resolve_hermes_home(),
            beats=payload['beats'],
            word_timings=payload.get('word_timings'),
            style_id=payload.get('style_id'),
            duration_frames=payload.get('duration_frames'),
            audio=payload.get('audio'),
            language=payload.get('language'),
            revision_round=payload.get('revision_round', 0),
            revision_feedback=payload.get('revision_feedback'),
            configured_providers=payload.get('configured_providers'),
        )
    if action == 'apply_illustrator_output':
        from .subagent import apply_illustrator_output

        return apply_illustrator_output(
            store, job, rev, payload['output'],
            hermes_home=_resolve_hermes_home(),
            composition_meta=payload.get('composition_meta'),
            revision_round=payload.get('revision_round', 0),
            configured_providers=payload.get('configured_providers'),
        )
    if action == 'prepare_critic_handoff':
        from .subagent import build_critic_handoff

        art = _artifact(store, job, _identifier(payload['artifact_id']))
        return build_critic_handoff(
            store, job, rev, art,
            hermes_home=_resolve_hermes_home(),
            holds=payload.get('holds'),
            beats=payload.get('beats'),
            revision_round=payload.get('revision_round'),
            configured_providers=payload.get('configured_providers'),
        )
    if action == 'evaluate_critic_report':
        from .subagent import evaluate_critic_report

        art = _artifact(store, job, _identifier(payload['artifact_id']))
        return evaluate_critic_report(
            store, job, rev, art, payload['report'],
            hermes_home=_resolve_hermes_home(),
            revision_round=payload.get('revision_round'),
            configured_providers=payload.get('configured_providers'),
        )
    if action == 'lock':
        return store.lock_scope(job, rev, payload['scope'])
    if action == 'rollback':
        return store.rollback(job, rev, _revision(payload['source_rev']))
    if action == 'import_audio':
        track_id, kind = payload['track_id'], payload['kind']
        if (not isinstance(track_id, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', track_id)
                or not isinstance(kind, str) or kind not in {'voice', 'music', 'sfx', 'ambience'}):
            raise DomainError('INVALID_AUDIO_TRACK', 'track_id or kind is invalid')
        source = _authorization(
            f'UMP AUDIO {job} {rev} {track_id} {kind}', None, None, 'ATTACHMENT_REQUIRED',
        )
        if current['stage'] not in {'intake', 'naskah_approved', 'composition_draft', 'preview', 'final_ready'}:
            raise DomainError('STAGE_ORDER', 'audio tracks can only be imported on the custom composition route')
        from .composition import MAX_AUDIO_TRACKS, validate_audio_library
        job_payload = store.get_revision_payload(job, rev)
        library = validate_audio_library(job_payload.get('audio_library', []))
        if len(library) >= MAX_AUDIO_TRACKS:
            raise DomainError('AUDIO_TRACK_LIMIT_EXCEEDED', 'job audio library is full')
        if any(record['track_id'] == track_id for record in library):
            raise DomainError('AUDIO_TRACK_EXISTS', track_id)
        data, suffix = _read_audio_attachment(source)
        blob_ref = secrets.token_urlsafe(12)
        audio_root = owned(store.root, Path('jobs') / job / 'audio_blobs')
        audio_root.mkdir(mode=0o700, exist_ok=True)
        blob_path = audio_root / f'{blob_ref}{suffix}'
        fd = os.open(blob_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, 'wb') as output:
                output.write(data)
            probe = _probe_audio_file(blob_path)
            record = {
                'track_id': track_id, 'blob_ref': blob_ref, 'kind': kind,
                'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data),
                'extension': suffix, 'source_format': probe['source_format'],
                'media_type': probe['media_type'], 'codec': probe['codec'],
                'duration_ms': probe['duration_ms'], 'sample_rate': probe['sample_rate'],
                'channels': probe['channels'], 'provenance': 'Telegram DM audio attachment',
                'rights_status': 'unverified',
            }
            updated_library = validate_audio_library([*library, record])
            revised = store.revise(job, rev, {'audio_library': updated_library})
            return {**revised, 'audio_library': updated_library}
        except Exception:
            blob_path.unlink(missing_ok=True)
            raise
    if action == 'synthesize_voice':
        track_id = payload['track_id']
        text = payload.get('text')
        if (not isinstance(track_id, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', track_id)
                or not isinstance(text, str) or not text.strip()):
            raise DomainError('INVALID_AUDIO_TRACK', 'track_id or text is invalid')
        if current['stage'] not in {'intake', 'naskah_approved', 'composition_draft', 'preview', 'final_ready'}:
            raise DomainError('STAGE_ORDER', 'voice synthesis is only available on the custom composition route')
        from . import tts
        from .composition import MAX_AUDIO_TRACKS, validate_audio_library
        job_payload = store.get_revision_payload(job, rev)
        library = validate_audio_library(job_payload.get('audio_library', []))
        if len(library) >= MAX_AUDIO_TRACKS:
            raise DomainError('AUDIO_TRACK_LIMIT_EXCEEDED', 'job audio library is full')
        if any(record['track_id'] == track_id for record in library):
            raise DomainError('AUDIO_TRACK_EXISTS', track_id)
        blob_ref = secrets.token_urlsafe(12)
        audio_root = owned(store.root, Path('jobs') / job / 'audio_blobs')
        audio_root.mkdir(mode=0o700, exist_ok=True)
        blob_path = audio_root / f'{blob_ref}.wav'
        try:
            tts.synthesize(text, blob_path)
        except tts.PiperUnavailable as exc:
            blob_path.unlink(missing_ok=True)
            raise DomainError('TTS_UNAVAILABLE', str(exc)) from exc
        except tts.PiperFailed as exc:
            blob_path.unlink(missing_ok=True)
            raise DomainError('TTS_FAILED', str(exc)) from exc
        try:
            os.chmod(blob_path, 0o600)
            data = blob_path.read_bytes()
            probe = _probe_audio_file(blob_path)
            record = {
                'track_id': track_id, 'blob_ref': blob_ref, 'kind': 'voice',
                'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data),
                'extension': '.wav', 'source_format': probe['source_format'],
                'media_type': probe['media_type'], 'codec': probe['codec'],
                'duration_ms': probe['duration_ms'], 'sample_rate': probe['sample_rate'],
                'channels': probe['channels'],
                'provenance': 'synthesized locally with piper (offline TTS, no external service)',
                'rights_status': 'unverified',
            }
            updated_library = validate_audio_library([*library, record])
            revised = store.revise(job, rev, {'audio_library': updated_library})
            return {**revised, 'audio_library': updated_library}
        except Exception:
            blob_path.unlink(missing_ok=True)
            raise
    if action == 'synthesize_bgm':
        track_id = payload['track_id']
        duration_ms = payload['duration_ms']
        style_id = payload.get('style_id')
        mood = payload.get('mood')
        seed = payload.get('seed', 1)
        if not isinstance(track_id, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', track_id):
            raise DomainError('INVALID_AUDIO_TRACK', 'track_id is invalid')
        if current['stage'] not in {'intake', 'naskah_approved', 'composition_draft', 'preview', 'final_ready'}:
            raise DomainError('STAGE_ORDER', 'bgm synthesis is only available on the custom composition route')
        from . import kit, soundscape
        from .composition import MAX_AUDIO_TRACKS, validate_audio_library

        if style_id is not None and (not isinstance(style_id, str) or style_id not in kit.load_style_ids()):
            raise DomainError('INVALID_STYLE', f'unknown style_id: {style_id}')
        resolved_mood = soundscape.default_bgm_mood(style_id) if mood is None else mood
        job_payload = store.get_revision_payload(job, rev)
        library = validate_audio_library(job_payload.get('audio_library', []))
        if len(library) >= MAX_AUDIO_TRACKS:
            raise DomainError('AUDIO_TRACK_LIMIT_EXCEEDED', 'job audio library is full')
        if any(record['track_id'] == track_id for record in library):
            raise DomainError('AUDIO_TRACK_EXISTS', track_id)
        blob_ref = secrets.token_urlsafe(12)
        audio_root = owned(store.root, Path('jobs') / job / 'audio_blobs')
        audio_root.mkdir(mode=0o700, exist_ok=True)
        blob_path = audio_root / f'{blob_ref}.wav'
        try:
            soundscape.synthesize_bgm(blob_path, duration_ms=duration_ms, mood=resolved_mood, seed=seed)
        except ValueError as exc:
            blob_path.unlink(missing_ok=True)
            raise DomainError('INVALID_AUDIO_TRACK', str(exc)) from exc
        try:
            os.chmod(blob_path, 0o600)
            data = blob_path.read_bytes()
            probe = _probe_audio_file(blob_path)
            record = {
                'track_id': track_id, 'blob_ref': blob_ref, 'kind': 'music',
                'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data),
                'extension': '.wav', 'source_format': probe['source_format'],
                'media_type': probe['media_type'], 'codec': probe['codec'],
                'duration_ms': probe['duration_ms'], 'sample_rate': probe['sample_rate'],
                'channels': probe['channels'],
                'provenance': f'synthesized locally via ump_core.soundscape ({resolved_mood}, seed={seed}, offline procedural audio)',
                'rights_status': 'unverified',
            }
            updated_library = validate_audio_library([*library, record])
            revised = store.revise(job, rev, {'audio_library': updated_library})
            return {**revised, 'audio_library': updated_library}
        except Exception:
            blob_path.unlink(missing_ok=True)
            raise
    if action == 'synthesize_sfx':
        track_id = payload['track_id']
        duration_ms = payload['duration_ms']
        sfx_cues = payload['sfx_cues']
        seed = payload.get('seed', 1)
        if not isinstance(track_id, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', track_id):
            raise DomainError('INVALID_AUDIO_TRACK', 'track_id is invalid')
        if current['stage'] not in {'intake', 'naskah_approved', 'composition_draft', 'preview', 'final_ready'}:
            raise DomainError('STAGE_ORDER', 'sfx synthesis is only available on the custom composition route')
        from . import soundscape
        from .composition import MAX_AUDIO_TRACKS, validate_audio_library

        job_payload = store.get_revision_payload(job, rev)
        library = validate_audio_library(job_payload.get('audio_library', []))
        if len(library) >= MAX_AUDIO_TRACKS:
            raise DomainError('AUDIO_TRACK_LIMIT_EXCEEDED', 'job audio library is full')
        if any(record['track_id'] == track_id for record in library):
            raise DomainError('AUDIO_TRACK_EXISTS', track_id)
        blob_ref = secrets.token_urlsafe(12)
        audio_root = owned(store.root, Path('jobs') / job / 'audio_blobs')
        audio_root.mkdir(mode=0o700, exist_ok=True)
        blob_path = audio_root / f'{blob_ref}.wav'
        try:
            soundscape.synthesize_sfx_timeline(blob_path, duration_ms=duration_ms, cues=sfx_cues, seed=seed)
        except ValueError as exc:
            blob_path.unlink(missing_ok=True)
            raise DomainError('INVALID_AUDIO_TRACK', str(exc)) from exc
        try:
            os.chmod(blob_path, 0o600)
            data = blob_path.read_bytes()
            probe = _probe_audio_file(blob_path)
            record = {
                'track_id': track_id, 'blob_ref': blob_ref, 'kind': 'sfx',
                'sha256': hashlib.sha256(data).hexdigest(), 'size_bytes': len(data),
                'extension': '.wav', 'source_format': probe['source_format'],
                'media_type': probe['media_type'], 'codec': probe['codec'],
                'duration_ms': probe['duration_ms'], 'sample_rate': probe['sample_rate'],
                'channels': probe['channels'],
                'provenance': f'synthesized locally via ump_core.soundscape (sfx timeline, {len(sfx_cues)} cues, seed={seed}, offline procedural audio)',
                'rights_status': 'unverified',
            }
            updated_library = validate_audio_library([*library, record])
            revised = store.revise(job, rev, {'audio_library': updated_library})
            return {**revised, 'audio_library': updated_library}
        except Exception:
            blob_path.unlink(missing_ok=True)
            raise
    if action == 'write_composition':
        return store.write_composition(job, rev, payload['value'])
    if action == 'attach_storyboard':
        # The storyboard is a reference image the operator drops in after the
        # script is approved; the render targets derive their shot list from it.
        if current['stage'] not in ('naskah_approved', 'storyboard'):
            raise DomainError('STAGE_ORDER',
                              f"attach_storyboard requires naskah_approved (at {current['stage']})")
        if not isinstance(payload['storyboard'], str):
            raise DomainError('INVALID_PAYLOAD', 'storyboard must be an attachment path')
        blob = _image_attachment(store, job, payload['storyboard'])
        try:
            data = store.revise(job, rev, {'storyboard': blob})
            store.set_stage(job, rev, 'storyboard', f'attach storyboard {blob}')
        except Exception:
            owned(store.root, Path('jobs') / job / 'storyboard' / blob).unlink(missing_ok=True)
            raise
        return {**data, 'storyboard': blob, 'stage': store.get(job)['stage']}
    if action == 'annotate':
        return store.annotate(job, rev, payload['t_ms'], payload.get('cue_id'), payload['text'])
    if action == 'approve':
        artifact = _identifier(payload['artifact_id'])
        stage = payload['stage']
        if stage not in STAGE_KIND:
            raise DomainError('INVALID_APPROVAL', 'unknown approval stage')
        _artifact(store, job, artifact)
        recorded = store.recorded_approval(job, rev, stage, artifact)
        if recorded is not None:
            return recorded
        if current['stage'] != APPROVAL_PREVIOUS_STAGE.get(stage):
            raise DomainError('APPROVAL_STAGE', f"{stage} is not awaiting approval at {current['stage']}")
        try:
            _authorization(f'UMP APPROVE {job} {rev} {stage} {artifact}', job, rev)
        except DomainError as exc:
            if exc.code == 'APPROVAL_UNCLEAR':
                _offer_approval(store, job, artifact)
            raise
        key = _event_key()
        evidence = {'message_id': key[3], 'chat_id': key[1]}
        return store.approve(job, rev, stage, artifact, evidence=evidence)
    patch = payload.get('patch')
    if patch is not None:
        patch = _check_patch(store, job, rev, patch)
    if 'import_voice' in payload:
        if payload['import_voice'] is not True:
            raise DomainError('INVALID_PAYLOAD', 'omit import_voice or set it to true')
        source = _authorization(f'UMP VO {job} {rev}', None, None, 'ATTACHMENT_REQUIRED')
        blob = _attachment(store, job, source)
        patch = {**(patch or {}), 'voice_asset': blob, 'voice_words': (patch or {}).get('voice_words')}
        try:
            return store.revise(job, rev, patch)
        except Exception:
            owned(store.root, Path('jobs') / job / 'voice' / blob).unlink(missing_ok=True)
            raise
    if patch is None:
        raise DomainError('INVALID_PAYLOAD', 'provide a revision patch or import_voice')
    return store.revise(job, rev, patch)


def dispatch(name, args, **_):
    try:
        if name == 'ump_styles':
            _check_keys(args, ())
            data = _catalog()
        else:
            store = _store()
            if name == 'ump_job':
                _check_keys(args, ('action', 'payload'))
                data = _job(store, args['action'], args['payload'])
            elif name == 'ump_assets':
                data = _assets(store, args)
            elif name == 'ump_render':
                _check_keys(args, ('job_id', 'rev', 'target'))
                job, rev = _identifier(args['job_id']), _revision(args['rev'])
                current = store.get(job)
                if current['rev'] != rev:
                    raise DomainError('STALE_REVISION', f"expected {current['rev']}")
                target = args['target']
                if target in ('brief', 'research', 'naskah', 'style_decision'):
                    run = store.claim(job, rev, target)
                    data = execute_run(store, run['run_id'])
                    if target in ('brief', 'research', 'naskah') and isinstance(data, dict):
                        art_id = data.get('artifact_id') or (data.get('artifact') or {}).get('id')
                        if isinstance(art_id, str) and art_id:
                            _offer_approval(store, job, art_id)
                else:
                    snapshot = _snapshot(store, job, rev)
                    if not isinstance(snapshot.get('composition'), dict):
                        episode_docs(snapshot)
                    data = submit(store, job, rev, target)
            else:
                _check_keys(args, ('job_id', 'artifact_id'))
                data = _artifact(store, _identifier(args['job_id']), _identifier(args['artifact_id']))
                _offer_approval(store, data['job_id'], data['id'])
        return json.dumps({'ok': True, 'data': data}, ensure_ascii=False)
    except DomainError as exc:
        code, message = exc.code, str(exc)
    except (TypeError, ValueError, KeyError, AttributeError):
        code, message = 'INVALID_PAYLOAD', 'malformed UMP arguments'
    except (Exception, SystemExit):
        logging.getLogger(__name__).exception('UMP handler failed: %s', name)
        code, message = 'INTERNAL_ERROR', 'UMP workspace or runtime unavailable; check the plugin dependencies'
    return json.dumps({'ok': False, 'error': {'code': code, 'message': message}}, ensure_ascii=False)


def _schema(description, properties):
    return {'description': description, 'parameters': {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}}


_identifier_type = {'type': 'string', 'pattern': '^[A-Za-z0-9_-]{16}$'}
_job_payload_schema = {
    'type': 'object',
    'description': 'Action-specific UMP fields; composition values accept no filesystem paths.',
    'properties': {
        'brief': {'type': 'string', 'maxLength': 12000},
        'job_id': _identifier_type,
        'run_id': _identifier_type,
        'rev': {'type': 'integer', 'minimum': 1, 'maximum': 999999999},
        'initial_rev': {'type': 'integer', 'minimum': 1, 'maximum': 999999999},
        'source_rev': {'type': 'integer', 'minimum': 1, 'maximum': 999999999},
        'issue_id': {'type': 'string', 'minLength': 1, 'maxLength': 128},
        'request_id': {'type': 'string', 'minLength': 1, 'maxLength': 128},
        'review': {'type': 'object'},
        'scope': {'type': 'string', 'pattern': '^[a-z][a-z0-9_.-]{0,127}$'},
        'mode': {'type': 'string', 'enum': ['autonomous', 'collaborative', 'directed']},
        'requirements': {'type': 'object'},
        'value': COMPOSITION_SCHEMA,
        'patch': {'type': 'object'},
        'import_voice': {'type': 'boolean', 'const': True},
        'track_id': {'type': 'string', 'pattern': '^[a-z][a-z0-9_-]{0,47}$'},
        'kind': {'type': 'string', 'enum': ['voice', 'music', 'sfx', 'ambience']},
        't_ms': {'type': 'integer', 'minimum': 0},
        'text': {'type': 'string', 'minLength': 1},
        'cue_id': {'type': ['string', 'null']},
        'stage': {'type': 'string', 'enum': list(STAGE_KIND)},
        'artifact_id': _identifier_type,
        'sources': {'type': 'array', 'items': {'type': 'object'}},
        'naskah': {'type': 'object'},
        'cue': {'type': 'object'},
        'origin': {'type': 'string', 'const': 'imported'},
        'style_id': {'type': 'string'},
        'storyboard': {'type': 'string'},
        'duration_ms': {'type': 'integer', 'minimum': 1000, 'maximum': 120000},
        'mood': {'type': 'string', 'enum': ['calm-explainer', 'editorial-warm', 'tech-pulse', 'upbeat-pop', 'cinematic-subtle']},
        'seed': {'type': 'integer'},
        'sfx_cues': {
            'type': 'array', 'minItems': 1, 'maxItems': 64,
            'items': {
                'type': 'object',
                'properties': {
                    'at_ms': {'type': 'integer', 'minimum': 0, 'maximum': 119999},
                    'kind': {'type': 'string', 'enum': ['whoosh', 'pop', 'chime', 'tick', 'thud']},
                    'gain_db': {'type': 'number', 'minimum': -24, 'maximum': 6},
                },
                'required': ['at_ms', 'kind'],
                'additionalProperties': False,
            },
        },
        'configured_providers': {'type': 'array', 'items': {'type': 'string', 'minLength': 1}},
        'beats': {'type': 'array', 'minItems': 1, 'items': {'type': 'object'}},
        'word_timings': {'type': 'array', 'items': {'type': 'object'}},
        'duration_frames': {'type': 'integer', 'minimum': 1, 'maximum': 3600},
        'audio': {'type': 'object'},
        'language': {'type': 'string', 'minLength': 1, 'maxLength': 16},
        'revision_round': {'type': 'integer', 'minimum': 0, 'maximum': 10},
        'revision_feedback': {'type': 'object'},
        'output': {'type': 'object'},
        'composition_meta': {'type': 'object'},
        'holds': {'type': 'array', 'items': {'type': 'object'}},
        'report': {'type': 'object'},
    },
    'additionalProperties': False,
}
SCHEMAS = {
    'ump_styles': _schema('List UMP style presets and their renderability.', {}),
    'ump_assets': {
        'description': 'List, create, or import provenance-aware UMP assets. Load ump:motion-pipeline.',
        'parameters': {
            'type': 'object',
            'properties': {
                'action': {'type': 'string', 'enum': ['list', 'create_svg', 'import_image'],
                           'description': 'Operation; action-specific required fields are validated at runtime.'},
                'asset_id': {'type': 'string', 'pattern': '^[a-z][a-z0-9_-]{0,47}$'},
                'svg': {'type': 'string', 'maxLength': 10485760,
                        'description': 'Self-contained static SVG source, at most 10 MiB when encoded.'},
                'attachment': {'type': 'string',
                               'description': 'Current Telegram image-cache path; only the owned attachment is accepted.'},
                'source': {'type': 'string', 'minLength': 1, 'maxLength': 256,
                           'description': 'Origin or provider, supplied explicitly.'},
                'provenance': {'type': 'string', 'minLength': 1, 'maxLength': 1024},
                'license': {'type': 'string', 'minLength': 1, 'maxLength': 256,
                            'description': 'License or operator-declared rights basis.'},
                'seed': {'type': 'integer'},
                'parameters': {'type': 'object'},
                'locked': {'type': 'boolean'},
            },
            'required': ['action'],
            'additionalProperties': False,
        },
    },
    'ump_job': _schema(
        'Create, read, revise, annotate or record Telegram approval or repair a job. Call action=approve IMMEDIATELY '
        'on the same turn the operator sends a plain reply (setuju, ok, lanjut, gas, sip, go) before asking any follow-up. '
        'NEVER ask the operator to type UMP APPROVE or raw IDs. Follow next_step immediately after approval. Load ump:motion-pipeline.',
        {
            'action': {'type': 'string', 'enum': ['create', 'get', 'set_brief', 'research', 'write_naskah', 'import_naskah', 'select_style', 'revise', 'annotate', 'approve', 'write_composition', 'import_audio', 'synthesize_voice', 'synthesize_bgm', 'synthesize_sfx', 'lock', 'unlock', 'rollback', 'repair', 'check_subagent_config', 'prepare_illustrator_handoff', 'apply_illustrator_output', 'prepare_critic_handoff', 'evaluate_critic_report']},
            'payload': {**_job_payload_schema,
                        'description': 'create: brief [mode, requirements]; write_composition: job_id, rev, value with bounded HTML and pinned metadata; repair: job_id, rev, bound quality review, and optional patch or value; check_subagent_config / prepare_illustrator_handoff / apply_illustrator_output / prepare_critic_handoff / evaluate_critic_report: Opsi A single-profile multimodal subagent orchestration. Never pass filesystem paths for a composition or audio track.'},
        },
    ),
    'ump_render': _schema('Start a nonblocking run for the specified job revision: a document snapshot (brief, research, naskah, style_decision) or a render (style_frame, preview, final).', {
        'job_id': _identifier_type, 'rev': {'type': 'integer', 'minimum': 1},
        'target': {'type': 'string', 'enum': list(MEDIA)},
    }),
    'ump_artifact': _schema(
        'Look up a finished artifact for delivery and bind it for plain-word operator approval (setuju/ok/lanjut/gas). '
        'Before asking for approval in Telegram, use this tool on the artifact you will show; NEVER ask operators to type UMP APPROVE or raw IDs.',
        {
            'job_id': _identifier_type, 'artifact_id': _identifier_type,
        },
    ),
}
