# UMP v2.0.0 — catatan rilis

**Tanggal:** 2026-11-28 · **Dari:** v1.6.2 (`c98abae`) · **Ke:** v2.0.0

## Yang berubah

**Jalur utama sekarang komposisi kustom per revisi.** `write_composition` menyimpan HTML komposisi yang di-pin ke satu revisi; renderer offline membuka scene itu, melakukan seek deterministik per frame, dan meng-encode 1080×1920 sesuai fps yang diminta. Preset v1 (`styles/<id>/ump.html`) tetap tersedia lewat jalur lama — bukan dihapus, bukan ditingkatkan diam-diam.

Empat milestone yang membentuk rilis ini:

- **M1 — inti kreatif.** Komposisi HTML per revisi, renderer seekable, preview MP4, source bundle ber-manifest, halaman player. Semua artifact terikat ke run, bukan ke folder bersama.
- **M2 — aset dan gerak.** Katalog aset reusable (`ump_assets`) dengan provenance, license, seed, parameters, SHA-256, version pinning, dan creative lock. Bytes yang disalin ke source bundle diverifikasi hashe-nya.
- **M3 — audio dan subtitle.** Track audio opsional, timing kata yang terikat ke SHA audio, WhisperX dengan fallback `faster-whisper-small` terpin, anchor ucapan-ke-gambar, subtitle ASS editable atau web-karaoke per kata dengan satu pemilik. Jalur tanpa kebutuhan timing tidak memanggil ASR sama sekali.
- **M4 — QA dan revisi.** Review gerak dari MP4 **terdekode**, bukan dari still: kalibrasi terkunci, kontrol hold, deteksi bug gerak, dan repair loop maksimal tiga percobaan yang terikat job/revisi/run. Revision lock, invalidasi dependen, rollback, cache tervalidasi, recovery capture terputus.
- **M5 — benchmark.** Empat video (opening anime 20 s, explainer Indonesia 30 s dengan VO dan subtitle, cerita 45 s, iklan produk 15 s) dirender lewat jalur job biasa, ditonton operator dua putaran, tiga cacat visual dan VO yang hilang diperbaiki lalu diverifikasi ulang.

## Batasan yang masih terbuka

Jangan baca rilis ini sebagai "semuanya beres":

1. **G10 rantai penuh belum dieksekusi end to end.** `research` butuh `brief_approved` dan `select_style` butuh `research_approved`; approval hanya sah dari pesan masuk operator. Directed lock dan autonomous brief sudah terbukti pada subjek baru (Telaga Warna); rantai brief → research → style → naskah → render belum.
2. **VO explainer benchmark tidak terdaftar di JobStore.** `import_audio` mensyaratkan lampiran audio Telegram sebagai provenance; VO itu dibuat lokal dengan Piper, jadi track audio di-mux di level file. Stream video identik byte-per-byte dengan render senyap, tapi audio-nya tidak ada di store.
3. **Renderer butuh Chrome/Chromium + ffmpeg di host.** Bukan dependensi Python murni.
4. **Preset `spec`** (satu entri registry) belum renderable dan tetap begitu.

## Upgrade

```bash
hermes plugins install kannnnna9/ultimate-motion-workflow --enable --force
```

Job v1 tetap dapat dibuka dan komposisinya lewat jalur preset. Namun klaim awal bahwa data sama sekali tidak dimigrasi **perlu koreksi**: saat store v2 dibuka, tabel baru dibuat dan skema `approvals` dapat bertambah kolom `artifact_sha256`. Tidak ada backfill lock/review untuk job lama. Simpan backup SQLite + `DATA_ROOT` sebelum upgrade karena skema yang bertambah memengaruhi rollback.

**Sebelum upgrade, backup dulu** — lihat `docs/MAINTENANCE.md`. Minimum: bundle repo dan arsip `~/.hermes/ump`.

## Rollback

**Perhatian erratum: jangan jalankan penggantian kode di bawah pada DATA_ROOT v2
sebelum memulihkan backup pra-v2 atau menurunkan skema pada salinan terverifikasi.**
Contoh perintah historis ini *bukan* prosedur rollback yang lengkap:

```bash
hermes plugins install kannnnna9/ultimate-motion-workflow \
  --ref c98abae30ef729ddc77c00911878d108986d9b0f --enable --force
```

**Erratum (diverifikasi saat kandidat v2.0.1): rollback kode saja ke v1.6.2 tidak aman.** Pada salinan database v2 nyata, `approve` v1.6.2 gagal dengan `sqlite3.OperationalError: table approvals has 7 columns but 6 values were supplied`: kode lama melakukan `INSERT INTO approvals VALUES (...)` tanpa daftar kolom, sementara v2 menambah `artifact_sha256`. Gunakan backup data sebelum v2, atau migrasi skema *turun* pada salinan terisolasi yang diverifikasi sebelum mengganti kode produksi. Job komposisi kustom v2 tetap tidak bisa dirender oleh preset v1. Detail prosedur yang teruji ada di catatan v2.0.1; tidak ada tabel produksi yang dijatuhkan di sini.

## Verifikasi rilis

- Suite penuh: 478 tes, OK (2 skip) dengan `UMP_BROWSER=1 UMP_SANDBOX_TESTS=1`.
- `scripts/check.py` READY; `node --check` pada recorder; `py_compile` bersih; `git diff --check` bersih.
- Bukti per milestone: `docs/verification/ump-v2-progress.md`.
- Benchmark dan motion audit: `docs/verification/ump-v2-m5-benchmarks.md`.
- Generalisasi G10: `docs/verification/ump-v2-g10-generalization.md`.
