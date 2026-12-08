---
name: motion-pipeline
description: Plan, render, and review portrait motion videos with UMP Safe-Zone Shell, Multi-Style Component Kit, Karaoke, and Soundscape.
version: 2.3.0
author: kannnnna9, Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [motion, video, creative, rendering]
    related_skills: []
---

# Motion Pipeline (UMP v2.3.0)

UMP memproduksi motion video portrait `1080×1920` (30 FPS, maks `duration_frames = 3600` / 120 dtk) sesuai brief dan medium yang diminta. Hermes menjalankan peran **director**, **art director**, **storyboard artist**, **illustrator**, **animator**, **cinematographer**, **sound designer**, **editor**, dan **critic** secara adaptif dalam satu alur. Untuk job baru, **custom HTML** composition (`write_composition`) adalah **default** (scope: **no blender**, **ADR-010** deferred).

## 1. Universal 9:16 Safe-Zone Shell + Component Kit (Wajib untuk Explainer)

Selalu muat `./kit/ump-shell.css` dan `./kit/ump-kit.js` di komposisi custom 9:16 agar tata letak, tipografi, peta, panah ber-arrowhead, grafik, dan palet otomatis selaras lintas semua 20 style di `styles/registry.json`:

- **5 Zona Layar Terkunci (`1080×1920`):**
  1. **Top safe (`y: 0–140`)**: kosong / badge konteks kecil + nomor bab (`ump-top-bar`).
  2. **Header (`y: 140–396`, `.ump-header`)**: badge + judul maksimal 2 baris (`clamp(42px, 5vw, 56px)`) + subjudul opsional.
  3. **Main Visual Stage (`y: 400–1420`, `.ump-stage.two-slot`)**: **WAJIB pakai layout 2-slot vertikal** pada adegan explainer agar separuh bawah tidak melompong (`50%+` kosong) dan visual tidak menabrak subtitle:
     - **Slot A (`height: 660px`, `y: 400–1060`)**: visual utama (peta, diagram sains, chart, adegan hero).
     - **Slot B (`height: 340px`, `y: 1080–1420`)**: kartu perbandingan, stepper 3 langkah, KPI callout, atau takeaway terstruktur (`compareCards`, `stepper`, `statCard`).
     - Untuk adegan grafis penuh tanpa kartu bawah, gunakan `.ump-stage.split-vertical` atau `.ump-stage.full-stage` sambil tetap menyebarkan konten sampai `y ≈ 1380`.
  4. **Subtitle Safe Zone (`y: 1440–1720`, `.ump-subtitle-guard`)**: **DILARANG menaruh elemen penting di zona ini.** Overlay karaoke menempati `bottom: 230px` (`~y: 1480–1690`).
  5. **Bottom safe (`y: 1720–1920`)**: margin bawah OS player.

- **Primitif `window.UMPKit` (`kit/ump-kit.js`):**
  - `UMPKit.init(styleId, opts)` — memasang tema `[data-ump-style="<id>"]`, `.ump-backdrop`, `.ump-zone-top`, `.ump-zone-subtitle`, `.ump-zone-bottom` (dan mengembalikan `theme`).
  - `UMPKit.createScene({ id, active, eyebrow, title, titleHtml, layout: 'two-slot', slotA, slotB, footnote })` — membuat `.ump-scene` (`title` text aman; `titleHtml` bila pakai `<span class="hl">`) dan mengembalikan `{ root, header, eyebrow, title, stage, slotA, slotB }`.
  - `UMPKit.createTimeline({ fps: 30, durationFrames, scenes })` — setiap scene `{ el, start, end, onSeek({ t, localProgress, frame, anchor }) }` deterministik (tanpa `Date.now()` / `Math.random()`).
  - **Peta & Sains (mengembalikan SVG node):** `UMPKit.map.indonesia(opts)`, `UMPKit.map.asiaAustralia(opts)`, `UMPKit.map.world(opts)`, `UMPKit.science.earthTilt(opts)` — siluet tajam, khatulistiwa, dan panah angin/callout ber-bounds aman.
  - **Panah & Konektor:** `UMPKit.curvedArrow({ from, to, bend, color, label, progress, headSize })`, `UMPKit.flowBand({ streams, progress, phase, dots })`, `UMPKit.calloutPin({ x, y, dx, dy, label, sub, tone })`.
  - **Ikon, Kartu & Chart:** `UMPKit.icon(name, opts)` (26 ikon), `UMPKit.badge(text, opts)`, `UMPKit.statCard(opts)`, `UMPKit.compareCards(leftObj, rightObj)`, `UMPKit.stepper(items, activeIndex)`, `UMPKit.barChart(opts)`, `UMPKit.donutChart(opts)`, `UMPKit.thermometer(opts)`.
  - **Semantik Warna Baku (`theme.semantic`):** **DINGIN / basah / tekanan tinggi (`H`)** memakai `cold` (biru/teal `#2B2BFF` / `#00E5FF`); **PANAS / kering / tekanan rendah (`L`)** memakai `warm` (merah/oranye `#FF5A4E` / `#FF7A45`). Jangan pernah membalik warna panas/dingin!

## 2. Karaoke Theme-Aware & Batas Durasi 120s

- Gunakan `subtitle_mode: "web"`, `subtitle_effect: "karaoke"` pada `write_composition`. Worker otomatis memilihkan tema frosted pill dari `style_id` (Montserrat + Inter/DejaVu fallback, `pill_bg`, `pill_blur`, `active_scale: 1.1`, `pause_bridge_ms: 220` untuk menjaga pill tetap stabil pada jeda antarfrasa singkat).
- Opsional kirim `karaoke_style` (override tervalidasi atas tema `style_id`) di payload `write_composition`. Jangan menggambar speech subtitle kedua di HTML saat subtitle aktif (`draws_speech_text: false`).
- `duration_frames` maksimal `3600` (120 detik @ 30 FPS).

## 3. Audio Design Offline (`synthesize_bgm`, `synthesize_sfx`, `audio_mix`)

- **VO lokal:** `synthesize_voice` (Piper offline) atau `import_audio` (`UMP AUDIO <job_id> <rev> <track_id> <kind>`).
- **Auto BGM lembut (`synthesize_bgm`):** panggil `ump_job` `{action: "synthesize_bgm", job_id, rev, track_id: "bgm", duration_ms, style_id}` (mood otomatis dipilih sesuai `style_id`, atau set `mood`: `calm-explainer`, `editorial-warm`, `tech-pulse`, `upbeat-pop`, `cinematic-subtle`).
- **SFX Transisi (`synthesize_sfx`):** panggil `ump_job` `{action: "synthesize_sfx", job_id, rev, track_id: "sfx", duration_ms, sfx_cues: [{at_ms: 4800, kind: "whoosh"}, {at_ms: 9200, kind: "pop"}]}` (`whoosh`, `pop`, `chime`, `tick`, `thud`, maks 64 cue dalam satu track agar efisien).
- **Auto-ducking & Loudness (`audio_mix`):** tambahkan `"audio_mix": {"normalize": true, "target_lufs": -14.0, "true_peak_db": -1.5, "duck_bgm_db": -10.0}` di `write_composition` agar BGM mengecil otomatis saat VO berbicara dan volume akhir memenuhi standar mobile (-14 LUFS).

## 4. Few-Shot Contoh Komposisi (`UMPKit` + `write_composition`)

```html
<!doctype html><html lang="id"><head><meta charset="utf-8">
<link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script></head><body>
<div class="ump-canvas"></div><script>
const theme = UMPKit.init('flat-vector');
const sc = UMPKit.createScene({
  id: 's1', active: true, eyebrow: 'IKLIM INDONESIA', titleHtml: 'Satu Iklim, <span class="hl">Dua Musim</span>', layout: 'two-slot',
  slotB: UMPKit.compareCards(
    { icon: 'rain', kicker: 'OKT–MAR', title: 'Musim Hujan', sub: 'Angin basah dari Benua Asia.', tone: 'cold' },
    { icon: 'sun', kicker: 'APR–SEP', title: 'Musim Kemarau', sub: 'Angin kering dari Australia.', tone: 'warm' }
  ),
  footnote: 'Posisi khatulistiwa menjaga suhu hangat sepanjang tahun'
});
function drawMap(prog) {
  sc.slotA.replaceChildren(UMPKit.map.asiaAustralia({ monsoon: 'wet-west', windProgress: prog, theme }));
}
drawMap(0);
UMPKit.createTimeline({ fps: 30, durationFrames: 300, scenes: [{ el: sc.root, start: 0, end: 10, onSeek: ({ localProgress }) => drawMap(localProgress) }] });
</script></body></html>
```

```json
{
  "width": 1080, "height": 1920, "fps": 30, "duration_frames": 300,
  "style_id": "flat-vector", "audio_enabled": true, "subtitles_enabled": true,
  "subtitle_mode": "web", "subtitle_effect": "karaoke", "draws_speech_text": false,
  "audio_tracks": [
    {"track_id": "voice", "blob_ref": "<16-char>", "kind": "voice", "offset_ms": 0, "trim_start_ms": 0, "trim_end_ms": 9800, "gain_db": 0, "fade_in_ms": 0, "fade_out_ms": 80},
    {"track_id": "bgm", "blob_ref": "<16-char>", "kind": "music", "offset_ms": 0, "trim_start_ms": 0, "trim_end_ms": 10000, "gain_db": -14, "fade_in_ms": 300, "fade_out_ms": 600}
  ],
  "audio_mix": {"normalize": true, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": -10.0}
}
```

## 5. Checklist QA Visual 4-Poin (Sebelum Render Final)

Periksa minimal 3–4 keyframe render (awal, puncak visual, transisi, akhir) di ukuran layar ponsel:
1. **Zero Subtitle Collision:** Pastikan tak ada label, kaki peta, atau tepi kartu masuk ke zona subtitle (`y >= 1440`).
2. **2-Slot Vertical Balance:** Slot A (`400–1060`) dan Slot B (`1080–1420`) keduanya terisi seimbang; tidak boleh ada >35% ruang kosong melompong di paruh bawah panggung.
3. **Geometry, Arrowheads & Color Semantics:** Peta memiliki kontur kepulauan tajam (bukan oval polos), setiap panah aliran memiliki ujung arrowhead searah gerak, dan indikator dingin (`H`/hujan) vs panas (`L`/kemarau) memakai palet konsisten.
4. **Karaoke Pill Legibility:** Latar frosted pill berkontras tinggi terhadap background scene, kata aktif terbaca jelas tanpa terpotong di margin kiri/kanan.

## 6. Alur Pipeline, Mode, Aset & Aturan

- **Komponen Opsional & Prinsip:** Jangan memaksakan tahap yang tak diminta brief. **Tanpa riset** untuk materi non-faktual (jangan mengarang sumber); **tanpa VO** maka skip TTS/ASR/subtitle; **tanpa subtitle** maka lewati sidecar subtitle; **storyboard** opsional bila membantu uji shot/continuity. Hormati locks & hak cipta.
- **Job Modes & Approval:**
  - `autonomous`: lanjut otomatis setelah technical & creative review; jangan membuat approval palsu.
  - `collaborative`: preview menunggu persetujuan operator sebelum final; **directed**: ikuti checkpoint yang dideklarasikan (`preview` default, `checkpoints: []` skip rutin).
  - Saat menunggu persetujuan, tampilkan artefak via `ump_artifact` (berdasarkan `artifact_id` aktif); revisi source membatalkan approval dan artefak turunan.
- **Kompatibilitas Pipeline v1 (Legacy):** `STAGE_ORDER` berurutan (`intake` → `brief_approved` → `research_approved` → `style_approved` → `naskah_approved` → `storyboard` → `style_frame` → `preview` → `final_ready`) lewat `set_brief`, `research`, `select_style`, `write_naskah`, dan `import_naskah` hanya untuk job lama / permintaan eksplisit.
- **Reusable Asset Library (`ump_assets`):**
  - `create_svg` (SVG statis mandiri; `seed`, `parameters`, `locked` opsional) dan `import_image` (**PNG** / **JPEG** dari path **Telegram image-cache** percakapan aktif; wajib isi `source`, `provenance`, `license` / **lisensi**).
  - Batas: katalog maks `256` versi / `128 MiB`, satu komposisi maks `40 MiB` ter-pin (`value.assets` hanya `{id, version}` — worker memverifikasi **SHA-256** ke `assets/<id>-v<version>.<ext>`). Versi **immutable**; `locked: true` menolak bytes berbeda dengan error **ASSET_LOCKED**.
- **Sandbox, Audio M3 & Rujukan Selektif:** Worker berjalan di **sandbox** tanpa **network** dan kredensial. Audio M3 memakai WhisperX/faster-whisper lokal tanpa cloud TTS tanpa opt-in. Untuk detail internal M1–M4 lihat `docs/motion-pipeline-internals.md`, gunakan **referensi selektif** di `skills/motion-pipeline/references/` (`anatomi.md`, `benda-kendaraan.md`, `tempat-lingkungan.md`), serta `styles/<id>/STYLE.md` bila memakai style tertentu.

## Verification

Sebelum menyatakan job selesai:
1. Periksa ulang `ump_job get`: pastikan status `finished`, `revision` sesuai, dan output preview/final, source bundle, serta web player mengarah ke **artifact IDs** terdaftar pada run directory yang sama.
2. Buka `source.zip`: pastikan hanya source/kit/aset intended yang terbundel, lalu verifikasi hash di `manifest.json`.
3. Jalankan `ffprobe` dan full decode MP4 lewat terminal (cocokkan dimensi `1080×1920`, FPS `30`, durasi, codec H.264/AAC, audio/subtitle flags).
4. Putar MP4 pada **normal speed** (1×), tinjau **contact sheet** serta keyframe full-res dengan checklist QA 4-poin di atas; jika ada review yang belum terjawab, tandai **pending** (bukan lulus).
5. Kirim MP4 aktual di Telegram dengan satu baris `MEDIA:<absolute-path>`.
