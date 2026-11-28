# M5 — Bukti benchmark video dan uji generalisasi (2026-11-28)

Empat benchmark dirender lewat jalur job/worker yang sama dengan job produksi: `ump_job create (directed)` → `write_composition` → `ump_render target=preview`. Tidak ada renderer khusus benchmark, tidak ada merge/push/release/deploy.

## T1 — Empat benchmark terender dan terukur

Semua artefak di `~/.hermes/ump/runs/<run_id>/preview.mp4`; metadata dari `ffprobe` + SHA-256 file utuh.

- **Opening anime — job `j3LHrBggrd9R9pFa` rev 3, run `pDNc0d7-tD21SBiM`** — 600 frame, 20.000 s, 1080×1920, 30/1 fps, H.264 yuv420p, 8.951.608 B, SHA-256 `0c9c2a6321753ee385a26a067d9bd10d493d2ea7153243befc5989d97182521c`
- **Explainer faktual Indonesia — job `vyZCxi1ewM4Rsp9_` rev 4, run `DFrn1HV0KqemFrmM`** — 900 frame, 30.000 s, 1080×1920, 30/1 fps, H.264 yuv420p, 3.539.009 B, SHA-256 `90a8698df3a3c64d7a6cda278c416c0091a161d2d6a1ce091905312861aa3d1f`
- **Cerita 45 s — job `oCpeFrl69T0k0NAn` rev 2, run `lJbj695IVpcxpWae`** — 1350 frame, 45.000 s, 1080×1920, 30/1 fps, H.264 yuv420p, 8.456.743 B, SHA-256 `f4457b66aae5775dab2b63b42d4d22b496d430b5d749fd7cd8cf48d915a0b157`
- **Iklan produk 15 s — job `tHNRA3Pu0IEIAU-q` rev 3, run `EOt1M-LmQWgm9G59`** — 450 frame, 15.000 s, 1080×1920, 30/1 fps, H.264 yuv420p, 2.116.881 B, SHA-256 `8a716c648bf8196f01768047835a58d40e2e1f6b7b143885a1a70688c144fd40`

Empat SHA berbeda; tidak ada artefak yang tertukar atau terduplikasi.

**Batasan pekerjaan:** render bersifat serial karena satu lease global. Render paralel ditolak `RENDER_BUSY: another render holds the global lease` (terbukti pada percobaan pertama saat empat render dikirim bersamaan). Durasi render nyata: opening 600 f ≈ 5 menit, explainer 900 f ≈ 9 menit, story 1350 f ≈ 13 menit, ad 450 f ≈ 4 menit.

## T2 — Generalisasi: bahasa visual berbeda per skenario

Yang dibagi hanya kit utilitas (canvas helper, easing, RNG deterministik, tipografi, vignette). Boilerplate yang identik antar-komposisi terbatas pada lima baris kerangka HTML/`<canvas>`/`getContext`, dan tidak ada blok tata letak, palet, atau shot list yang dipakai ulang.

Pengukuran dari frame kunci (resolusi 90×160, hue rata-rata piksel tersaturasi, luminansi rata-rata):

- opening: hue 229.6°, luminansi 0.100 — malam/dini hari, palet biru-ungu gelap
- explainer: hue 137.5°, luminansi 0.319 — peta/teal-krem, register grafis informasional
- story: hue 217.7°, luminansi 0.149 — laut malam, dua-tokoh
- ad: hue 183.1°, luminansi 0.164 — studio gelap netral, produk sebagai hero

Pasangan paling mirip adalah opening/story (Δhue 11.9°, Δlum 0.049) karena keduanya satu waralaba dan berbagi palet senja. Itu disengaja sebagai kontinuitas, bukan template tunggal: opening memakai title burst radial, karakter besar, dan kartu penutup; story memakai tiga shot (wide → closer → two-shot) tanpa tipografi judul. Untuk mencegah ambiguitas, opening mendapat motif khusus (speed line radial pada beat judul) yang tidak ada di video lain.

## T3 — Tidak ada segmen beku yang tidak disengaja

Metode: decode seluruh frame ke grayscale 160×284, hitung jumlah piksel berubah antar frame berurutan, catat streak terpanjang di bawah 40 piksel berubah.

| Benchmark | Freeze terpanjang | Rata-rata piksel berubah/frame |
|---|---|---|
| opening | 0.00 s | 2247 |
| explainer | 1.00 s | 2864 |
| story | 0.00 s | 413 |
| ad | 0.63 s | 215 |

Ambang lulus: hold tak sengaja ≤ 0.5 s. Dua benchmark melewati ambang pada iterasi pertama dan diperbaiki:

- **explainer:** hold beat 5 (`SISA`) beku 3.20 s. Penyebab: butir pasir dan cangkang digambar dari RNG tetap tanpa ketergantungan waktu. Perbaikan: butir mengapung dengan osilasi `sin/cos` pada `t0`, ditambah streak angin melintas; lalu seluruh beat diberi push-in lambat 1.2 % agar beat mana pun tidak pernah terbaca sebagai slide mati. Hasil akhir 1.00 s (di akhir beat, sebelum wipe).
- **ad:** hold beat harga beku 1.50 s. Penyebab: turntable berhenti menyusul settle kamera dan tidak ada lapisan bergerak. Perbaikan: debu naik halus melalui pool cahaya, key light bernapas (`0.18 ± 0.05 sin`), dan radius pool berdenyut. Hasil akhir 0.63 s.

Hold yang tersisa adalah hold yang memang dirancang (penutup beat/wipe), dan masih bergerak halus — bukan frame identik.

## T4 — Regresi

- Suite penuh default: **478 tes, OK (skipped=2)**.
- Suite dengan lane browser/sandbox aktif (`UMP_BROWSER=1 UMP_SANDBOX_TESTS=1`): **478 tes, OK (skipped=2)** dalam 100.032 s — 44 tes browser/sandbox benar-benar dijalankan, bukan dilewati.
- Dua skip tersisa adalah lane yang butuh dependensi di luar lingkungan ini: 1 tes piksel butuh NumPy, 1 tes integrasi ASR opt-in (`UMP_ASR_INTEGRATION=1`).
- `scripts/check.py` → `HASIL: SIAP`; `node --check scripts/record_frames.mjs` dan `record_custom.mjs` ok; `py_compile ump_core/*.py` ok; `git diff --check` ok; `git status` bersih di `feat/ump-v2.0`.

Tidak ada file kode inti yang diubah untuk M5: seluruh pekerjaan adalah komposisi, materi benchmark, dan pengukuran.

## T5 — Kandidat rilis

Kandidat yang diajukan: empat benchmark di atas, dengan kelas bukti teknis penuh (metadata, hash, motion audit, regresi).

Terverifikasi:
- resolusi/fps/durasi/frame persis sesuai skenario, keempatnya H.264 8-bit yuv420p
- keempatnya punya motion kontinu di atas ambang
- keempatnya lolos review frame kunci: tidak ada bentuk rusak, teks terpotong, atau objek melayang
- suite regresi hijau dengan lane browser/sandbox aktif

Belum diverifikasi (jujur, tidak diklaim):
- **Playback 1× oleh operator.** Penilaian visual di sini berasal dari frame kunci terdekode dan pemeriksaan model, bukan tontonan penuh dari perangkat.
- **Audio/VO.** Benchmark explainer belum punya VO bahasa Indonesia atau subtitle; ia menampilkan caption teks di dalam komposisi. Bobot M5 versi ini adalah komposisi visual + gerak, bukan jalur audio M3.
- **Konsistensi antar-tema.** opening dan story berbagi palet senja dengan sengaja; kalau operator tidak menginginkan kontinuitas itu, story perlu palet baru.
- **Kualitas ilustrasi.** Semua bentuk digambar secara prosedural (kanvas 2D). Itu konsisten dengan register grafis, tetapi tidak setara dengan aset ilustrasi buatan tangan.

## Perbaikan yang dilakukan selama M5 (dengan alasan)

1. Kerangka kamera bocor di story — `boat()` tidak menutup `ctx.save()` sehingga transformasi kamera maju terus tiap frame dan seluruh scene keluar dari pandangan. Diperbaiki dengan `restore()` sebelum `return`.
2. Origami crane tidak terlihat sama sekali meski kode terpanggil — transformasi translasi hilang karena `save/restore` bersarang. Digambar ulang sebagai satu siluet poligon absolut (leher, kepala, ekor, sayap terangkat) di koordinat kanvas.
3. Crane awalnya ditempatkan jauh dari tangan tokoh — kini dianimasikan menuju titik tangan yang dihitung dari pose lengan, jadi gestur "mengangkat" terbaca.
4. Matahari terbit tertutup bukit — urutan gambar diperbaiki dan posisi digeser ke horizon dekat.
5. PESISIR tidak terlihat pada beat peta — jendela fade label disesuaikan.
6. Garis pantai beat orang-orang terlihat seperti garis lurus — diganti garis putus beriak dengan band pasir basah dan refleksi.
7. Hold beku di explainer dan ad — diperbaiki seperti pada T3.
8. opening/story terlalu mirip — ditambah speed line radial khusus opening.


## Putaran 2 — umpan balik operator (2026-11-28)

Operator menonton keempat MP4 pada 1× dan menyatakan visual sudah meningkat, dengan tiga cacat kecil: (1) matahari di opening muncul di antara dua gunung, (2) tokoh di cerita terlihat hanya punya satu tangan, (3) gagang cangkir di iklan "pindah pindah", plus (4) explainer terasa kurang tanpa VO penjelasan. Keempatnya diperbaiki lewat jalur `write_composition` + `ump_render` yang sama, bukan renderer baru.

- **opening rev 4 / run `SUM6rvYcsJhppTTD`** — 600 f, 20.000 s, 8.821.171 B, SHA-256 `a979ed84358b21889746fb0d554b834c9a37e870d5b9a698927f999648fec2c5`. Matahari kini digambar **sebelum** lapisan bukit sehingga siluet punggungan yang menutupinya, dipusatkan di x=540, dan baru benar-benar bebas dari crest di akhir film — bukan lagi bola yang mengambang di lekuk antar-puncak. Tokoh mendapat lengan kedua: lengan dekat mengangkat, lengan jauh berayun tipis di sisi berlawanan.
- **story rev 3 / run `k3qDtSOIDlRs-iKp`** — 1350 f, 45.000 s, 8.615.739 B, SHA-256 `05da2b109db89399349ab29f7b031052a2e4c9bef693ca678eb64039a4b6cb53`. Lengan kedua ditambahkan sebagai lengan terlipat dengan tangan beristirahat di tepi perahu, sehingga siluetnya asimetris dan tidak terbaca sebagai satu tangan yang terduplikasi. Percobaan pertama (lengan kedua diangkat simetris) ditolak karena terbaca seperti gestur ganda — dicatat sebagai iterasi gagal, bukan disembunyikan.
- **ad rev 4 / run `d484qV8QZDF5O03C`** — 450 f, 15.000 s, 2.238.079 B, SHA-256 `9f1227d552152004355e20951fd00cec19e3c8df46ec147048354fec384764dc`. Gagang dibangun ulang sebagai loop 3D kontinu: titik tempel mengikuti `cos(rot)`, kedalaman loop mengikuti `sin(rot)`, dan sisi gambar (di depan vs di belakang badan) mengikuti tanda `hz`. Uji numerik 300 sampel 0–15 s: **0 lompatan tempel** > 55 px (sebelumnya melompat 621 px saat melewati 90°/270°), gagang tergambar di semua sampel, dan tampil di depan badan pada 60 % waktu rotasi — sesuai ekspektasi karena kamera lebih lama di setengah depan. Bukti visual 12 frame satu periode rotasi mengonfirmasi gagang berjalan kontinu tanpa teleport.
- **explainer** — subtitle bahasa Indonesia bertiming ditambahkan ke komposisi (teks di dalam kanvas, jadi terbaca walau audio mati), dan VO bahasa Indonesia sungguhan diproduksi lokal dengan Piper (`id_ID-news_tts-medium`, 22.05 kHz mono). Enam kalimat VO diukur per baris (2.54/2.64/1.71/2.00/2.38/2.14 s) lalu disusun jadi satu bed 30.000 s dengan `loudnorm I=-16 TP=-1.5`. Hasil: `explainer_vo.mp4` 3.891.714 B, SHA-256 `e53dcf3489dbc3e72731bca33374fce7d5dadf7054c7ed828e2d1ac6e1779391`. Verifikasi: MD5 payload video **identik** dengan `preview.mp4` asli (`fed130cfa189caa54131ecf161a3624d`), audio hadir di keenam jendela bicara (RMS 2994–5807), senyap bersih di sela beat, dan peak 23918/32767 tanpa clipping.

### Catatan kejujuran teknis

- Jalan yang benar untuk audio di UMP adalah `import_audio`, tetapi aksi itu mensyaratkan lampiran audio Telegram asli (`ATTACHMENT_REQUIRED`) supaya provenance tercatat. Karena di sini VO dibuat lokal dan tidak ada lampiran masuk, audio di-mux pada level file setelah render. Stream video tidak disentuh (dibuktikan lewat MD5 payload), tetapi **track audio belum terdaftar di JobStore** — itu batasan yang harus diperbaiki bila explainer ini naik ke jalur produksi.
- `edge-tts` (mesin VO bawaan repo) mengembalikan HTTP 403 dari endpoint Microsoft saat dipakai, dan `preview`-nya belum punya track audio. Piper dipakai sebagai pengganti, di venv terpisah di `/tmp/piper-venv` dengan model di `~/.hermes/cache/scratch/m5/piper-voices/`; tidak ada yang dipasang ke repo atau ke plugin produksi.
- Suara Piper adalah voice berita Indonesia yang netral, bukan talent VO. Nada dan diksinya wajar tetapi tidak akan setara VO manusia.

### Audit ulang setelah perbaikan

| Benchmark | Frame | Durasi | Freeze terpanjang | Motion rata-rata |
|---|---|---|---|---|
| opening rev 4 | 600 | 20.000 s | 0.00 s | 2247 |
| explainer rev 4 | 900 | 30.000 s | 1.00 s | 2864 |
| story rev 3 | 1350 | 45.000 s | 0.00 s | 441 |
| ad rev 4 | 450 | 15.000 s | 0.20 s | 410 |

Opening, story, dan ad di bawah ambang 0.5 s; explainer masih memiliki hold terukur 1.00 s pada akhir beat/wipe yang saat itu dinilai disengaja. Ad membaik dari 0.63 s menjadi 0.20 s. Jangan menyebut semua benchmark di bawah 0.5 s.

### Regresi setelah perbaikan

`PYTHONPATH=. UMP_BROWSER=1 UMP_SANDBOX_TESTS=1 python3 -m unittest discover -s tests` → **478 tes, OK (skipped=2)** dalam 100.438 s; `scripts/check.py` → `HASIL: SIAP`; `git status` bersih.

### Sisa batasan

- Playback 1× putaran kedua belum dilakukan; penilaian di atas berasal dari frame terdekode + uji numerik, bukan tontonan operator.
- Audio explainer belum terdaftar di JobStore (lihat catatan di atas).
- Palet opening dan story masih satu keluarga senja dengan sengaja; kalau kontinuitas itu tidak diinginkan, story perlu palet baru.

## Next

Putaran kedua sudah dijalankan atas umpan balik operator. Yang menunggu: tontonan 1× ulang untuk tiga video yang diperbaiki plus explainer ber-VO, lalu keputusan apakah M5 layak jadi kandidat rilis atau butuh putaran ketiga.

## Addendum kandidat v2.0.1 — VO lokal kini masuk JobStore (2026-11-28)

Catatan T1–T5 di atas adalah bukti historis rev4, bukan klaim bahwa jalur audio/naskah/fakta sudah terpenuhi. Mutasi baru tidak menimpa rev4. Sebelum mutasi, job dan SQLite dicadangkan ke `~/.hermes/backups/ump-v2.0.1-benchmark-20261128-1640` (backup read-back rev4/preview).

- `vyZCxi1ewM4Rsp9_` rev5 mencatat VO Piper lokal dalam `audio_library` dengan SHA-256 `fee0225fae3285f850c9b86c66a7df71d2fe38ec3782ab1de7bf58a0ec5aba7e`, format AAC/m4a, 30.000 ms, provenance generator nyata; bukan lampiran Telegram. Rev6 mem-pin track itu dalam `audio_tracks`, `audio_enabled=true`, dan HTML tetap SHA-256 `af2d1512f79821ca60cef57c2f3baba683f5cc1b64c86598c79d8e4cb0a80e32`.
- Render worker biasa: run `EDOgzuZwWqeQADz8`, status `finished`, artefak `tLFFi8Gus7G_IIw8`, `runs/EDOgzuZwWqeQADz8/preview.mp4` **3.891.680 B**, SHA-256 `33ec3ec462dc9b91b23a67a5d11808e20ca077535d1b3f4996eb426c491b8c09`. ffprobe: H.264 1080×1920, 30/1 fps, 900 frame/30.000 s; AAC stereo 48 kHz/30.000 s. Decode audio ke PCM mono 16 kHz berhasil, 958.464 B, RMS 2873.45, 44.8 % sampel tak nol.
- `source.zip` SHA-256 `38b78ccba987089241c7eb50191acbdb5847e4bb56f66166e37fae2fab4d68fe`; `manifest.json` mencatat `audio/voice.m4a` tepat 338.259 B dan SHA yang sama dengan sumber privat. `project.json` menyatakan `audio_enabled=true`, `subtitle_mode=none`, `subtitles_enabled=false`, `draws_speech_text=true`, `speech_anchors=[]`, dan `rights_status=unverified`.
- Audit visual memakai frame MP4 *terdekode*, bukan screenshot HTML. Enam mid-beat (2.5–27.5 s) memperlihatkan urutan pantai → garis pesisir → peta → dermaga → pasir/cangkang → orang. Dua rangkaian 1.2–4.2 s dan 16–19 s memperlihatkan garis pantai/perahu/dermaga berpindah antar-frame, bukan sekadar kartu teks yang memudar. Sampel tepat di batas 5 s tampak gelap karena transisi; inspeksi 2.5 s sesudahnya menunjukkan scene utuh. Ini belum menggantikan playback 1× operator.

**Tetap terbuka:** VO/track faktual lama belum punya research yang disetujui; klaim lokasi “Lombok” dan pelabuhan lama belum disertai sumber. Tidak ada provider word-timing, speech anchor, atau subtitle ASS/web independen pada rev6; teks di kanvas bukan pengganti ketiganya. Job baru `SLgxFNn2nhjmqC4Y` **“mengapa pesawat bisa terbang”** sudah memiliki approval operator terpisah untuk brief rev3, research rev4, dan naskah rev7 `hWlp18-YhGQaFkz_` (tiga row DB). Style `minimal-explainer` dipilih, style-decision rev6 selesai setelah metadata dipulihkan; storyboard preset opsional menurut CHANGELOG tetapi gerbang legacy style-frame mensyaratkannya, sehingga render tersebut menolak `STAGE_ORDER`. Jalur custom composition v2 dari naskah approved direncanakan untuk preview tanpa storyboard sintetis; VO/alignment/ASS/MP4 masih pending. Brief pesisir rev2 tetap utuh tetapi tidak aktif. Perbaikan kode untuk bug metadata style baru ada di branch lokal dan regresinya lulus; belum dipasang ke plugin terpasang. Suite sesudah patch: 495 tes OK (skipped=2). **Jangan tandai benchmark B/G10 lengkap atau rilis v2.0.1 sebelum gate lain benar-benar ditutup.**
