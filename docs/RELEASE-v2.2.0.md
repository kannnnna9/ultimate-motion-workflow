# UMP v2.2.0 — VO lokal lewat Piper (`synthesize_voice`)

v2.1.0 menulis aturan "dukungan VO ringan lokal" di skill tanpa kode yang menopangnya. Rilis ini menutup celah itu: ada aksi `ump_job` yang benar-benar menghasilkan audio dari teks, offline, dan mendaftarkannya ke job seperti hasil impor.

## Kenapa bukan `import_audio`

`import_audio` mensyaratkan lampiran audio Telegram karena provenance-nya diambil dari pesan masuk. VO hasil TTS lokal tidak punya pesan masuk, jadi di M5 benchmark audio-nya di-mux manual di level file dan tidak pernah terdaftar di JobStore. `synthesize_voice` menyediakan jalur registrasi yang sah untuk kasus itu.

## Arsitektur

- `ump_core/tts.py` — satu modul, dua fungsi publik:
  - `resolve_piper(env)` → `(binary, model)`, atau `PiperUnavailable` dengan pesan yang menyebut path mana yang hilang.
  - `synthesize(text, output, env)` → path WAV, atau `PiperFailed` untuk exit non-nol, output kosong, atau timeout.
- `ump_core/tools.py` — action `synthesize_voice` di `ump_job`. Setelah Piper menulis WAV, jalurnya sama persis dengan `import_audio`: `os.chmod(0o600)` → baca bytes → `_probe_audio_file` → susun record → `validate_audio_library` → `store.revise`. Tidak ada validator baru, tidak ada bentuk record baru.

Satu-satunya pembeda di record adalah `provenance`:
```
synthesized locally with piper (offline TTS, no external service)
```
`rights_status` tetap `unverified` seperti semua track lain — tool mencatat, tidak memberi lisensi.

## Konfigurasi

| Env | Isi di mesin ini |
|---|---|
| `UMP_PIPER_BIN` | `~/.hermes/cache/scratch/piper-venv/bin/piper` |
| `UMP_PIPER_MODEL` | `~/.hermes/cache/scratch/piper-voices/id_ID-news_tts-medium.onnx` |

Tanpa `UMP_PIPER_BIN`, kode jatuh ke `which piper`. Tidak ada jalur unduhan: kalau biner atau model tidak ada, aksi menolak.

## Kontrak perilaku

- Input: `{job_id, rev, track_id, text}`. `track_id` mengikuti pola yang sama dengan `import_audio` (`[a-z][a-z0-9_-]{0,47}`).
- Output: WAV `pcm_s16le`, 22050 Hz mono (native Piper), diterima `_AUDIO_FORMATS[".wav"]` tanpa transcode.
- Teks lewat stdin, tidak pernah dirangkai ke string shell — tanda kutip dan metakarakter dibaca harfiah.
- Batas: 2000 karakter, timeout 120 detik per panggilan.

## Error codes

| Kode | Kapan |
|---|---|
| `TTS_UNAVAILABLE` | biner atau model Piper tidak ada |
| `TTS_FAILED` | exit non-nol, output kosong, atau timeout |
| `AUDIO_TRACK_EXISTS` | `track_id` sudah dipakai di library job |
| `AUDIO_TRACK_LIMIT_EXCEEDED` | library sudah 8 track |
| `STAGE_ORDER` | dipanggil di luar route komposisi kustom |
| `INVALID_AUDIO_TRACK` | `track_id` tidak valid atau teks kosong |

## Bukti

- 9 test unit + integrasi di `tests/test_tts.py`, semuanya lulus.
- End-to-end nyata di mesin ini: teks Indonesia dua kalimat → 4,54 s WAV, 200.236 byte, `pcm_s16le` 22050 Hz mono, blob `0o600`, SHA-256 cocok, terdaftar di `store.get(job)["audio_library"]`.
- Suite penuh: 451 passed, 45 skipped, 0 failed.

## Batas rilis ini

- Belum ada penyelarasan timing otomatis dari hasil TTS. `speech_anchors` dan subtitle tetap memakai jalur M3 (ASR/WhisperX) seperti sebelumnya.
- Suara Piper adalah voice berita Indonesia yang netral, bukan talent VO. Nada wajar, diksi bersih, tapi tidak setara rekaman manusia.
- Model tidak ikut di repo. Setiap mesin perlu menyediakan binernya sendiri.

## Rollback

Kembalikan `plugin.yaml` ke `2.1.0`, hapus `ump_core/tts.py` dan action `synthesize_voice` dari `ump_core/tools.py`, hapus entri `[2.2.0]`. Tidak ada migrasi data: track yang sudah dibuat tetap valid karena bentuk record-nya identik dengan hasil impor.
