# UMP v2.0.1 — kandidat, BELUM DIRILIS

Tag `v2.0.0` tetap tidak diubah. Dokumen ini adalah catatan kandidat patch;
versi manifest dan tag baru diterbitkan setelah seluruh gate di bawah diverifikasi.

## Perbaikan sejak tag v2.0.0

- Approval Telegram memakai bukti pesan masuk yang tersimpan privat dan bisa dibaca
  lintas-proses. Pencocokan mencakup job, revisi, tahap, artefak, chat, pengguna,
  dan message ID; satu pesan hanya bisa dipakai untuk satu approval yang berhasil.
  Approval yang ambigu, kedaluwarsa, atau dibawa ke artefak lain ditolak.
- Raw isi pesan operator tidak lagi ditulis ke log diagnostik hook atau bukti
  approval baru; bukti persisten hanya menyimpan jenis keputusan, tahap,
  identitas artefak/revisi bila eksplisit, dan timestamp. Bukti format lama
  masih dapat dipakai sekali selama jendela berlaku lalu dihapus.
- VO yang benar-benar dihasilkan lokal dapat diimpor sebagai track ber-hash lewat
  maintenance CLI tanpa menyamar sebagai lampiran Telegram. Source/blob dan
  provenance dipin ke revisi job; renderer memakai `audio_tracks` biasa.
- Perbaikan ASR/trace yang sudah masuk main sesudah tag v2.0.0 ikut dipaketkan;
  lihat diff final terhadap tag untuk rincian tepat.

## Status bukti (isi dari run nyata sebelum rilis)

- [ ] Suite penuh, validator, doctor, clean-clone portability dan legacy fixture:
  catat output final, bukan angka perkiraan.
- [ ] Benchmark explainer rev audio: baca balik run final, hash source bundle,
  ffprobe audio stream, frame MP4 terdekode, dan playback operator. Pendaftaran
  track *tidak otomatis* membuktikan word timing/ASS/anchor atau factual provenance.
- [ ] Benchmark factual baru: brief → research → style → naskah → preview harus
  punya approval operator yang sah pada revisi/artefak yang tepat. Source facts,
  provider word timing, speech anchors, subtitle ownership, dan MP4 akhir dibaca
  balik dari job/run, bukan diklaim dari rencana.
- [ ] Plugin produksi dipasang dari kandidat teruji; gateway baru memuat hook/tool;
  satu pesan masuk sungguhan menyetujui tepat satu artefak tanpa reuse.
- [ ] SHA remote main, peeled tag `v2.0.1`, installed clone dan manifest 2.0.1
  sama; tag v2.0.0 tetap menunjuk commit lama.

## Upgrade / rollback

Setelah gate lolos, upgrade memakai commit `v2.0.1` yang telah dibaca balik dari
remote, lalu pasang ulang plugin dari commit itu dan reload gateway setelah turn
aktif selesai. Backup `DATA_ROOT` + SQLite secara konsisten sebelum mutasi;
jangan menghapus data atau menulis approval sintetis saat upgrade.

**Rollback ke v1.6.2 bukan sekadar mengganti kode.** Database v2 punya kolom
`approvals.artifact_sha256` tambahan; `approve` dari kode v1.6.2 memakai INSERT
posisional enam nilai sehingga gagal pada tabel tujuh kolom. Pulihkan backup
pra-v2 atau verifikasi migrasi turun skema pada **salinan terisolasi**, kemudian
switch kode dan data secara konsisten tanpa render aktif. Job komposisi kustom
v2 memang tidak dapat dirender oleh v1.6.2. **Bukti salinan terisolasi:**
SQLite `approvals` diturunkan menjadi enam kolom; `PRAGMA integrity_check=ok`,
`foreign_key_check=0`, SHA backup asal tetap sama. Kode v1.6.2 membaca job
lama rev4 dan merender fixture `explain-9x16` menjadi H.264 1080×1920/450
frame, SHA-256 `fbed7ac3b2e254df8c0ef3fc9510f3f08f18fd5797221f4dbaa6991ff126608b`.
Approval fixture pada salinan itu adalah data *harness* terisolasi, **bukan**
persetujuan operator untuk job produksi. Tidak ada down-migration pada DATA_ROOT
produksi yang dijalankan dalam proses kandidat ini. Rollback tidak
memindahkan atau menghapus tag yang sudah terbit.
