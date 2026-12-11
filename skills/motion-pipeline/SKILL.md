---
name: motion-pipeline
description: Plan, render, and review original portrait motion videos with Living World Camera Rig, 9:16 Safe-Zone Kit, Karaoke, and Soundscape.
version: 2.3.1
author: kannnnna9, Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [motion, video, creative, rendering]
    related_skills: []
---

# Motion Pipeline (UMP v2.3.1)

Produksi motion video UMP (`1080×1920`, 30 FPS, maks `duration_frames = 3600` / 120 dtk) mengikuti brief dan medium yang diminta, bukan satu template genre. Hermes menjalankan peran **director**, **art director**, **storyboard artist**, **illustrator**, **animator**, **cinematographer**, **sound designer**, **editor**, dan **critic** secara adaptif dalam satu alur; tidak perlu agent terpisah. Untuk job baru, **custom HTML** composition (`write_composition`) adalah **default** (scope: **no blender**, **ADR-010** deferred). Preset dan pipeline v1 tetap tersedia sebagai opsi kompatibilitas.

## Pegangan cepat saat menggambar shot

Untuk momen tersulit, ambil kondisi awal dan hasil yang diminta langsung dari brief pengguna. Jika konsep awal sudah menampilkan hasil itu terlalu cepat, kembalikan subjek atau benda ke posisi awalnya sebelum menyusun shot. Isi tiga baris pendek di *shot/action plan* yang sudah ada.

- **Aksi.** “Awalnya ___, lalu ___ bergerak terhadap ___, akhirnya ___.” Bandingkan apa yang terlihat di frame awal dan akhir. Jika tokoh meraih benda, sketsakan kedua pose tubuh utuh sebelum memilih crop. Bila benda di luar jangkauan, majukan tubuh sampai tangan bisa menyentuhnya. Untuk momen hening, perubahan bisa sekecil arah tatapan.
- **Kamera.** “Penonton perlu melihat/merasakan ___, jadi dari posisi ___ mereka bisa melihat ___.” Pilih menggunakan petunjuk di bawah. Sebutkan bagian gambar yang akan membawa informasi itu.
- **Ilustrasi.** “Gaya ___ akan terlihat dari ___ dan ___.” Pilih dua ciri yang bisa ditunjuk pada subjek di layar ponsel, misalnya tepi sapuan dan warna kertas. Bawa ciri yang sama ke pose berikutnya.

Lihat hasil render awal, saat perubahan, dan sesudahnya pada ukuran ponsel. Telusuri dengan mata dari tubuh ke tangan hingga benda yang digerakkan. Apakah tumpuannya terlihat? Jika jalur itu hilang di balik latar atau dua bidang sewarna, pindahkan lapisan penghalang, ubah siluet, atau perkuat kontras pada garis temu. Untuk sebuah pengungkapan, tunjuk detail yang membuktikan apa yang baru diketahui dari sudut akhir. Jika ciri gaya hilang saat gambar diperkecil, benahi garis, bentuk, atau sapuan pada subjek. Render ulang bagian yang gagal dan periksa frame yang sama.

## Standar Penyutradaraan

Ambil peran sutradara dari brief pengguna. Pilih sendiri POV, framing, aksi, ekspresi, gerak kamera, dan ritme. Hormati batas yang ditetapkan pengguna dan langsung lanjutkan dengan keputusan artistikmu dalam ruang yang diberikan brief.

Di *shot/action plan* internal, pakai satu pertanyaan untuk tiap momen penting. **Apa yang berubah bagi penonton di sini, dan apa yang membuat perubahan itu terbaca?**

**Gerbang wajib setiap beat:** Setiap beat di shot plan wajib menyebut verb kamera (`cut`, `move`, atau `hold`). `hold(from, to, { change })` **hanya sah kalau ada yang benar-benar berubah di dalam frame** (mis. sinar matahari memanjang, arus angin mengalir, angka bertumbuh). Jeda statis tak dijelaskan `> 3` detik di check static-seconds ditolak (`pending_review`).

1. **Atur apa yang penonton tahu.** Tentukan apa yang perlu mereka lihat, pahami, atau rasakan. Pilih POV, jarak, dan sudut berdasarkan informasi yang ingin kamu tunjukkan, tahan, atau ungkap pada momen itu.
2. **Sutradarai aksi di dalam frame.** Arahkan perhatian lewat tatapan, pose, ekspresi, aksi, dan reaksi. Dalam adegan yang juga menjelaskan sesuatu, perlihatkan kejadian atau akibatnya, lalu gunakan narasi atau label untuk memberi makna bila perlu.
3. **Pilih kamera sesuai fungsi.** Gunakan petunjuk berikut saat satu pilihan terasa sulit. Pertahankan framing selama perubahan di dalamnya masih melayani momen.

   | Yang perlu dialami penonton | Pilihan kamera yang bisa dicoba | Yang harus terbaca |
   | --- | --- | --- |
   | Mengerti cara dua benda berinteraksi | Cari sudut yang memperlihatkan keduanya. Dekatkan kamera jika titik kontak hilang di layar kecil. | Benda yang bergerak, tumpuan, dan saat keduanya bertemu. |
   | Menemukan sesuatu bersama tokoh | Tunjukkan pemicu tatapan, lalu ungkap yang dilihat lewat cut atau perubahan sudut. Jika isi semula tersembunyi, cari sudut yang memperlihatkan bagian dalam. | Bandingkan dua kemungkinan dalam cerita. Detail apa di frame ini yang membuat penonton tahu mana yang terjadi? |
   | Mengikuti arah dan jarak | Ikuti subjek melewati penanda ruang. Pakai parallax bila lapisan dekat dan jauh membantu. | Posisi subjek berubah terhadap penanda itu. |
   | Merasakan ragu, takut, atau lega | Pilih jarak yang memperlihatkan gestur lalu tahan selama reaksi berkembang. | Perubahan pada mata, postur, atau napas. |

4. **Jaga kontinuitas ruang dan bentuk.** Bandingkan frame terakhir sebelum cut dan frame pertama sesudahnya. Lacak arah tatapan, lintasan, orientasi benda, dan ukurannya terhadap acuan di kedalaman yang sama, misalnya telapak yang memegangnya. Saat kamera mendekat, keduanya ikut membesar. Pada ukuran ponsel, periksa apakah tumpang tindih mengubah arti aksi. Jika ujung bambu terlihat masuk ke mulut padahal tokoh memegangnya, geser tangan atau sudut pandang hingga genggamannya terbaca.
5. **Periksa dampaknya di preview.** Cari perubahan yang bisa ditunjuk pada aksi, informasi, atau emosi. Kalau beberapa momen terasa sama, cari penyebabnya dan revisi satu pilihan yang paling berpengaruh pada aksi, POV, framing, atau durasi shot.

Misalnya, saat Nara melihat kunang-kunang berkedip, tahan cukup lama agar penonton menangkap jedanya. Ungkap kedipan balasan dari bagian lain frame, lalu beri waktu untuk melihat perubahan ekspresi Nara. Jeda dan reaksi membuat hubungan kedua kedipan terbaca sebelum narasi menamainya.

### Jaga aksi dari brief sampai ke layar

Jika brief meminta aksi yang menentukan makna adegan, catat satu kalimat di *shot/action plan* sebelum menulis naskah. Sebutkan siapa melakukan apa, apa yang bergerak terhadap apa, dan perubahan yang perlu terlihat. Misalnya, “Berang-berang mengangkat kerang dengan kedua kaki depan, lalu memukulkannya ke batu yang bertumpu di dada hingga cangkang retak.” Saat menulis atau merevisi VO, cocokkan maknanya dengan kalimat itu sebelum merekam suara. Gaya dan pilihan shot tetap mengikuti brief.

Dalam studi pose, telusuri benda yang sama sebelum, saat, dan sesudah aksi. Untuk pengambilan kerang, perlihatkan peralihan dari pasir ke genggaman. Untuk pukulan, pertahankan genggaman sepanjang ayunan dan gunakan saat kerang menyentuh batu sebagai acuan bunyi ketuk dan awal retak. Bila cerita menghendaki akibat yang tertunda, tampilkan petunjuk yang menghubungkannya dengan penyebab.

Misalnya, Ayu menggeser bilah bambu agar bayangan belalang mengecil. Dalam satu kemungkinan shot, lampu, tangan dan kelir terlihat dari samping. Siku Ayu membuka dan bahunya maju. Telapak dan kedua ujung bilah berpindah bersama, belalang mendekati kelir, lalu bayangannya mengecil. Saat memeriksa render, bandingkan posisi genggaman, kedua ujung bilah, dan bayangan di awal, tengah, dan akhir gerakan.

Di preview, lihat momen itu tanpa suara pada ukuran ponsel. **Apa yang benar-benar bergerak dan apa akibatnya?** Untuk adegan bersuara, putar kembali dengan audio pada kecepatan normal untuk memeriksa waktu aksi, bunyi, dan VO yang dipakai. Catat aksi dari brief di `intent`, kejadian yang terlihat di `actual`, dan waktu buktinya di `time_ms`. Jika kaki mengetuk sementara kerang tetap diam di atas batu, beri observasi `fail` dan perbaiki gerak kerangnya. Bila gambar sudah tepat tetapi narasi menukar aksi, perbaiki naskah dan VO. Bila bukti untuk menilai aksi belum tersedia, gunakan `pending_review`.

## Prinsip kreatif

- Pertahankan **hard requirements** dan **locks** dari operator: isi, rasio, durasi, teks, aset, tone, audio, dan batas penggunaan. Jangan menukar atau melemahkannya diam-diam.
- Tentukan apa yang harus menjadi focal point, apa yang berubah, dan apa makna perubahan visualnya. Pilih framing, staging, kamera, pencahayaan, material, ritme, transisi, dan hold yang melayani intent.
- Rancang primary motion, secondary motion, dan ambient motion sebagai hierarki perhatian bila relevan. Gunakan anticipation, easing, follow-through, dan continuity untuk memperjelas aksi—bukan untuk mengejar motion score.
- Hard cut, montage, satu dunia kontinu, minimalisme, stillness, typography, anime-inspired artwork, atau visual eksperimental sama-sama sah bila sesuai brief. Anti-PPT adalah alat diagnosis kontekstual, bukan larangan terhadap gaya tertentu.
- Tentukan defaults yang tidak mengubah makna brief. Tanyakan satu hal hanya bila jawabannya mengubah output secara material; tawarkan beberapa konsep hanya bila pilihan kreatif memang penting.

## Panduan ilustrasi

Gunakan gaya ilustrasi yang dipilih pengguna, baik nama preset, deskripsi bebas seperti “cat air dengan garis tinta tipis”, maupun gambar yang ditunjuk sebagai acuan gaya. Bawa ciri yang diminta ke adegan yang dicakupnya dan pertahankan saat merevisi pose atau kamera. Jika pengguna meminta opsi, tawarkan beberapa gaya untuk dipilih. Jika pengguna menyerahkan pilihan atau brief tidak menyebut gaya, pilih sendiri gaya yang mendukung cerita dan lanjutkan.

Bangun proporsi dan siluet di dalam gaya tersebut. **Dari sudut kamera ini, bagian mana yang membuat subjek dikenali dan aksinya masuk akal?**

Terjemahkan nama gaya ke keputusan menggambar. Untuk **cat air dengan tinta tipis**, misalnya, biarkan warna kertas tampak di sela sapuan bulu, kumpulkan pigmen di sebagian tepi, dan putuskan garis tinta di sisi yang kena cahaya. Untuk **guntingan kertas dua warna**, bentuk tokoh dari siluet potongan yang bertumpuk dan pakai warna kedua untuk memisahkan tangan dari benda yang dipegang. Pilih ciri lain bila pengguna memberi acuan yang lebih spesifik. Uji pada tokoh atau benda utama dari frame aktual.

1. **Bangun bentuk sebelum merinci.** Sketsakan massa utama, ukuran relatif, dan tempat bagian-bagiannya bertemu. Pilih ciri yang harus bertahan saat subjek berputar. Kepala besar atau kaki pendek bisa menjadi ciri desain. Pertahankan perbandingan itu saat pose berubah, dengan memperhitungkan perspektif.
2. **Buka rujukan sesuai subjek.** Gunakan [anatomi manusia dan hewan](references/anatomi.md) untuk pose dan tumpuan, [benda dan kendaraan](references/benda-kendaraan.md) untuk fungsi dan sambungan, serta [tempat dan lingkungan](references/tempat-lingkungan.md) untuk skala, perspektif, dan pantulan. Gabungkan rujukan ketika subjek bersentuhan, misalnya tangan dengan setang. Jika bentuk asli belum kamu pahami, pelajari referensi visual tepercaya untuk bagian atau sudut itu. Jika referensi sulit diperoleh, sederhanakan detail sambil mempertahankan ciri subjek, aksi, dan framing yang ditentukan brief.
3. **Uji bagian tersulit di komposisi.** Pilih pose yang paling mudah keliru. Lihat hasilnya pada ukuran ponsel dari kamera shot tersebut. Telusuri sambungan atau titik kontak yang menentukan aksi. Saat subjek bergerak, bandingkan dengan frame sebelum dan sesudahnya. Jika tangan terlepas dari pegangan atau dua bentuk menyatu, benahi pose, proporsi, atau urutan bagian yang saling menutupi, lalu lihat lagi frame yang sama sebelum menambah detail.

**Coba baca gambarnya tanpa membocorkan brief.** Saat menguji pose tersulit, kirim frame utuh dari render ke vision dengan pertanyaan singkat, “Siapa atau apa yang tampak? Apa yang sedang terjadi? Bentuk atau bagian mana yang membuatmu berpikir begitu?” Bandingkan jawabannya dengan brief sesudahnya.

Jika benda terbaca keliru, cari ciri pembeda yang hilang. Misalnya ember terbaca sebagai gelas pada tali. Periksa dulu ujung talinya di gambar. Jika terlihat langsung menempel pada bibir wadah, gambar gagang melengkung yang bertumpu di kedua sisi ember. Jika tangan terlihat melayang, telusuri lengannya dari bahu sampai genggaman dan perbaiki garis atau tumpang tindih di tempat sambungannya hilang. Pertahankan gaya pilihan pengguna, render ulang, lalu uji waktu yang sama dengan pertanyaan netral tadi.

### Saat vision timeout

Jika `vision_analyze` gagal membaca contact sheet atau gambar besar, ambil **satu frame utuh** pada waktu pose tersulit dari MP4 preview revisi itu. Perkecil ke ukuran ponsel (misalnya lebar 360 piksel untuk video vertikal), simpan sebagai JPEG, lalu coba sekali dengan pertanyaan di atas. Pertahankan konteks tubuh, benda, dan lingkungan di dalam frame.

- **Frame terbaca.** Catat waktu dan ciri yang benar-benar terlihat. Bila salah bentuknya terlihat, catat `fail`, perbaiki sendiri, lalu periksa hasil render ulang. Untuk menilai pergerakan, lanjutkan dengan frame sebelum dan sesudahnya serta playback 1× untuk tempo. Satu pose hanya memberi bukti tentang saat itu.
- **Frame juga timeout.** Pertahankan temuan yang sudah punya bukti dan tandai pemeriksaan yang belum terjawab `pending_review`. Sampaikan apa yang masih terbuka, misalnya “Preview sudah dirender. Pemeriksaan gambar timeout, jadi bentuk tangan saat menarik tali belum terverifikasi.” Lanjutkan review ketika gambar bisa dibaca.

## Living World, Camera Rig, Kit 9:16 & Audio (v2.3.0)

Hindari mengubah explainer menjadi tumpukan slide kotak putih (`.ump-stage-frame`). Untuk storytelling & explainer kontinu, bangun **satu dunia visual full-bleed (`1080×1920`)** memakai [`UMPKit.createWorld`](references/camera-rig.md) dan primitif tema 20-style di [`references/kit-9x16.md`](references/kit-9x16.md).

- **Camera Rig & Parallax (`references/camera-rig.md`):** `UMPKit.createWorld({ style })` -> `world.atmosphere('tropical'|'ocean'|'sky'|'rain'|'dry'|'space')` (`'space'` gelap khusus malam/antariksa; hindari di adegan siang/`flat-vector`), `world.layer({ id, depth })`, `world.beatGroup(id)` + `.add(layer, node)` (isolasi lintas layer), `world.camera.{key, cut, hold}` (eksplisit tanpa auto-breathing), `world.beat({ start, end, group, onSeek })`, `world.mountTimeline({ fps: 30, durationFrames })`, serta `.ump-chapter-badge` (`top: 66px` di `world.screenLayer`) agar aman di bawah progress bar.
- **Safe-Zone & Primitif SVG (`references/kit-9x16.md`):** Zona aman `y: 0–140` (top), `y: 152–1380` (dunia/stage), **larang taruh konten di `y >= 1440`** (zona subtitle & kontrol bottom). Primitif `map.{indonesia, asiaAustralia, world}` & `science.earthTilt` mendukung `frameless: true` dan `fit: 'cover'|'contain'`; `theme.semantic.cold` (biru/teal = dingin/basah/H) vs `warm` (merah/oranye = panas/kering/L) terkunci; `createScene` tetap ada untuk beat kartu berstruktur (`header: false`, `frameless: true`).
- **Karaoke & Audio Offline:** Gunakan `subtitle_mode: "web"`, `subtitle_effect: "karaoke"`, `draws_speech_text: false` (opsional `karaoke_style`), maks `duration_frames = 3600`. Audio offline memakai `synthesize_bgm`, `synthesize_sfx` (maks 64 cue), dan `"audio_mix": {"normalize": true, "target_lufs": -14.0, "true_peak_db": -1.5, "duck_bgm_db": -10.0}`.

```html
<!doctype html><html lang="id"><head><meta charset="utf-8">
<link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script></head><body>
<div class="ump-canvas"></div><script>
const w = UMPKit.createWorld({ style: 'flat-vector' });
const bg = w.atmosphere('tropical'); // hindari 'space' di adegan siang/cerah
const hero = w.layer({ id: 'hero', depth: 1.0 });
const fg = w.layer({ id: 'fg', depth: 1.25 });
const b1 = w.beatGroup('b1'); // isolasi elemen lintas layer per beat
b1.add(fg, badgeNode);
w.camera.key(0, { x: 540, y: 800, zoom: 1.0 }).hold(0, 2.2, { change: 'sinar dan kemiringan bumi animasi masuk' })
  .cut(2.5, { x: 540, y: 780, zoom: 1.15 }).hold(2.5, 6.0, { change: 'angin muson menggambar panah ke Nusantara' });
w.beat({ start: 0, end: 2.5, group: b1, onSeek: ({ localProgress }) => { bg.style.opacity = '1'; hero.replaceChildren(UMPKit.science.earthTilt({ progress: localProgress, fit: 'cover' })); } });
w.beat({ start: 2.5, end: 6.0, onSeek: ({ localProgress, t }) => { hero.replaceChildren(UMPKit.map.asiaAustralia({ monsoon: 'wet-west', windProgress: localProgress, phase: t * 0.6, frameless: true })); } });
w.mountTimeline({ fps: 30, durationFrames: 180 });
</script></body></html>
```

**Checklist QA Visual 4-Poin (sebelum render final):**
1. **Zero Subtitle Collision:** Tak ada teks, kaki peta, atau tepi kartu masuk ke `y >= 1440`.
2. **Full-Bleed & Frame 0 Non-Blank:** Frame 0 langsung menampilkan subjek utama penuh (`opacity: 1`); hindari kotak putih slide dan paruh bawah melompong.
3. **Geometry, Arrowheads & Semantik Warna:** Kontur kepulauan tajam, setiap panah ber-arrowhead searah gerak, dingin (`cold`) vs panas (`warm`) konsisten dan tidak tumpang tindih label.
4. **No Unexplained Static Hold & Karaoke Legible:** Tidak ada jeda statis tak dijelaskan `> 3s`; pill karaoke terbaca kontras.

## Memilih Komponen Pipeline, Job Modes, Aset & Verification

- **Persetujuan Natural & Job Modes:** Panggil `ump_artifact` sesuai `artifact_id` aktif sebelum meminta persetujuan (atau andalkan auto-offer pasca `ump_render` / `ump_job(get)`), dan catat `ump_job(action='approve')` **langsung pada giliran yang sama** saat operator membalas biasa (`setuju`, `ok`, `oke`, `lanjut`, `gas`, `sip`, `go`). **Dilarang keras meminta operator mengetik `UMP APPROVE` atau ID acak** (format perintah hanya untuk skrip). Jangan memaksakan tahap yang tak diminta brief (**tanpa riset** non-faktual; **tanpa VO** skip TTS/ASR/subtitle; **tanpa subtitle** skip sidecar); `autonomous` lanjut otomatis, `collaborative` menunggu operator, `directed` ikuti checkpoint terdaftar; revisi source membatalkan approval hilir.
- **Kompatibilitas v1 (`STAGE_ORDER`):** Urutan tahapan legacy `intake` → `brief_approved` → `research_approved` → `style_approved` → `naskah_approved` → `storyboard` → `style_frame` → `preview` → `final_ready` melalui `set_brief`, `research`, `select_style`, `write_naskah`, dan `import_naskah`.
- **Reusable Asset Library (`ump_assets`):** `create_svg` (mandiri; opsional `seed`, `parameters`, `locked`) dan `import_image` (**PNG** / **JPEG** dari **Telegram image-cache** aktif; wajib `source`, `provenance`, `license` / **lisensi**). Batas: maks `256` versi / `128 MiB`, komposisi maks `40 MiB` ter-pin (`value.assets`: `{id, version}` diverifikasi **SHA-256** ke `assets/<id>-v<version>.<ext>`). Versi **immutable**; `locked: true` menolak bytes berbeda dengan **ASSET_LOCKED**.
- **Sub-Agent Visual Opsi A ([`references/subagent-visual.md`](references/subagent-visual.md)):** Bila memakai delegasi visual, isi sendiri `delegation.provider` + `delegation.model` multimodal (coding+vision) di `config.yaml` (dilarang hardcode/auto-tebak; kosong -> `SUBAGENT_MODEL_UNSET`). Alur via `ump_job`: `check_subagent_config` → `prepare_illustrator_handoff` (mengunci `language`, `word_timings[]` sync `<=400ms`, maks `4` label `>=22px`, dan progresi atmosfer) → `delegate_task` (tanpa `provider`/`model`/`web_search`) → `apply_illustrator_output` → `ump_render(preview)` → `prepare_critic_handoff` (menyertakan `expected_language`, `beats`, `sheet_timestamps_ms`, `suspect_dead_zones`/`camera_only_seconds`, + gambar) → `evaluate_critic_report` (guard `CRITIC_VISION_UNAVAILABLE`, Critic bebas HTML dan cek `language_mismatches`/`sync_issues`/`legibility_issues`, revisi maks 2×).
- **Sandbox, Audio M3 & Rujukan:** Worker berjalan di **sandbox** tanpa **network**/kredensial; audio M3 memakai WhisperX/faster-whisper lokal tanpa cloud TTS tanpa opt-in. Rujuk `docs/motion-pipeline-internals.md` (detail M1–M4), gunakan **referensi selektif** di `skills/motion-pipeline/references/` (`anatomi.md`, `benda-kendaraan.md`, `tempat-lingkungan.md`, `camera-rig.md`, `kit-9x16.md`, `subagent-visual.md`), serta `styles/<id>/STYLE.md`.

## Verification

Sebelum menyatakan job selesai:
1. Periksa ulang `ump_job get`: status `finished`, `revision` cocok, dan preview/final/source/web mengarah ke **artifact IDs** terdaftar pada run directory yang sama.
2. Buka `source.zip`: pastikan hanya source/kit/aset intended yang terbundel, lalu verifikasi hash di `manifest.json`.
3. Jalankan `ffprobe` dan full decode MP4 lewat terminal (`1080×1920`, 30 FPS, durasi, H.264/AAC, audio/subtitle flags).
4. Putar MP4 pada **normal speed** (1×), tinjau **contact sheet** serta keyframe full-res dengan QA 4-poin; yang belum terjawab tandai **pending** (bukan lulus).
5. Kirim MP4 aktual di Telegram dengan satu baris `MEDIA:<absolute-path>`.

