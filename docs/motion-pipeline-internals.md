# UMP Motion Pipeline Internals & Reference Notes

Dokumen ini menyimpan catatan arsitektur internal M1–M4, aturan pose/ilustrasi lanjutan, fallback model ASR, dan catatan bukti dev branch yang dipindahkan dari `skills/motion-pipeline/SKILL.md` agar skill utama tetap ringan saat di-load oleh model.

## M1 Composition & Worker Sandbox Contract
- Canvas portrait default: `1080×1920`, `30 FPS`, durasi maksimal `MAX_DURATION_FRAMES = 3600` (120 detik).
- Frame `n` dievaluasi pada `t = n / fps` dengan rentang frame end-exclusive `[0, duration_frames)`.
- `window.UMP = {width, height, fps, durationFrames, ready(), seek(t)}` (plus `setTimeline(timeline)` bila audio speech timing aktif). `ready()` menunggu font & aset; `seek(t)` bersifat deterministik dari waktu absolut.
- Browser render berjalan offline dalam sandbox terisolasi (`network` diblokir kecuali `file:`/`data:`/`blob:` dalam workspace per-run), tanpa akses ke path luar atau credentials. Jika halaman memakai `kit/ump-shell.css` atau `kit/ump-kit.js`, worker otomatis menyalin file kit terverifikasi ke `composition/kit/` dan menyertakannya dalam `source.zip` + capture cache key.

## M2 Asset Library Rules
- Katalog tersimpan di `DATA_ROOT` lewat `ump_assets` (`list`, `create_svg`, `import_image`).
- Batas: maksimal `10 MiB` per aset, SVG statis maksimal `4096×4096` (tanpa `<script>`, `foreignObject`, animasi eksternal, atau network URL), raster (`PNG`/`JPEG`) maksimal 16 juta piksel, katalog maksimal `256` versi / `128 MiB`, serta maksimal `40 MiB` aset ter-pin per komposisi.
- `locked: true` menolak perubahan bytes (`ASSET_LOCKED`); revisi konten unlocked selalu membuat versi immutable baru.
- `ADR-010` (Series Continuity Engine) tetap deferred.

## M3 Audio, Speech Alignment & Offline Soundscape
- `synthesize_voice`: memanggil Piper TTS offline via stdin jika `UMP_PIPER_BIN` dan `UMP_PIPER_MODEL` tersedia; menolak `TTS_UNAVAILABLE` jika belum terpasang. Jangan mengirim teks ke layanan cloud TTS tanpa opt-in eksplisit.
- `synthesize_bgm` & `synthesize_sfx`: sintesis audio prosedural deterministik murni via Python stdlib (`ump_core/soundscape.py`, stereo 16-bit PCM WAV 32 kHz), langsung didaftarkan ke `audio_library` job.
- `audio_mix`: konfigurasi mux FFmpeg per komposisi (`normalize`, `target_lufs`, `true_peak_db`, `lra`, `duck_bgm_db`) yang menerapkan `sidechaincompress` pada track `music` ketika track `voice` aktif, lalu `loudnorm` + `alimiter`.
- ASR fallback: WhisperX lokal terlebih dahulu; fallback `faster-whisper-small` (revisi `536b0662742c02347bc0e980a01041f333bce120`, MIT, 486.212.372 B) hanya jika WhisperX `unresolved`, tetap memakai naskah disetujui sebagai prompt tanpa menulis ulang teks.

## M4 Motion QA, Cache & Bounded Repair
- `ump_core.revision.impact` memetakan diff revisi secara deterministik: perubahan `karaoke_style` atau `style_id` (mode `web`) meng-invalidate `caption`, `sidecar`, `composition`, `visual_qa`, `mux`, `subtitle_qa`, `review` sembari mempertahankan `voice_bytes`, `alignment`, dan `anchor`. Perubahan `audio_mix` hanya meng-invalidate `mux`, `audio_qa`, dan `review`.
- Maksimal 3 siklus `repair` per `(job_id, initial_rev, issue_id)`. Render cache hanya reuse bila manifest, checksum, kode renderer, kit, dan runtime browser cocok persis.
- Bukti benchmark M4 dev branch dihasilkan via `scripts/verify_m4.py --root ~/.hermes/ump-v2 --out <dir>` (lihat `docs/verification/ump-v2-progress.md`). M4 demo `DM2aeqi9Vf-JyPSf` (`evidence/m4/operator-review-20261128T042857155190.json`) berlaku khusus demo tersebut.

## Referensi Selektif Lanjutan
- `docs/ultra/specs/2026-11-25-ump-v2.0-master-blueprint.md` — batas arsitektur v2.
- `docs/research/ump/v2-adoption.md` — peta adopsi teknik & lisensi.
- `vendor/bang-motion/references/explainer.md` & `anti-ppt.md` — heuristik explainer & pacing.
- `styles/<id>/STYLE.md` — aturan tipografi, warna, dan tata gerak lengkap per style preset.
- `skills/motion-pipeline/references/` (`anatomi.md`, `benda-kendaraan.md`, `tempat-lingkungan.md`) — rujukan pose, proporsi, dan perspektif ilustrasi manual.
