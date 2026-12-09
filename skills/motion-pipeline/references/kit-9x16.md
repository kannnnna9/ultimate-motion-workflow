# Universal 9:16 Safe-Zone Kit, Karaoke & Audio Offline (`kit/ump-kit.js`)

Gunakan rujukan ini untuk seluruh primitif visual 20-style, layout terstruktur opsional (`createScene`), subtitle karaoke frosted-pill, dan desain audio offline.

## 1. Muat Kit & Tema (`20 Styles`)

Muat di `<head>`:
```html
<link rel="stylesheet" href="kit/ump-shell.css">
<script src="kit/ump-kit.js"></script>
```
Worker otomatis me-stage folder `kit/` ke direktori render dan ikut meng-hash `kit/` pada render cache key ketika HTML mereferensikan `kit/ump-shell.css` atau `kit/ump-kit.js`.

Semua 20 style di `styles/registry.json` tersedia via `UMPKit.init(styleId)` / `UMPKit.createWorld({ style: styleId })` dan mengekspos `theme.semantic`:
- **`cold`** (biru/teal `#2B2BFF` / `#00E5FF`) -> **DINGIN / basah / tekanan tinggi (`H`)**
- **`warm`** (merah/oranye `#FF5A4E` / `#FF7A45`) -> **PANAS / kering / tekanan rendah (`L`)**
Jangan pernah membalik warna panas/dingin.

## 2. 5 Zona Layar Terkunci (`1080×1920`)

1. **Top safe (`y: 0–140`)**: progress bar tipis (`ump-zone-top`) atau badge konteks mini.
2. **Header (`y: 140–396`)**: opsional — untuk adegan full-bleed tanpa judul atas, lewatkan atau gunakan `header: false`.
3. **Stage (`y: 400–1420`, atau `y: 152–1420` saat `.ump-no-header`)**: area utama aksi visual.
4. **Subtitle Safe Zone (`y: 1440–1720`)**: **DILARANG menaruh elemen informasi atau tepi kartu di sini.** Karaoke pill menempati `bottom: 230px` (`~y: 1480–1690`).
5. **Bottom safe (`y: 1720–1920`)**: clearance kontrol player mobile.

## 3. Tata Letak Terstruktur Opsional (`UMPKit.createScene`)

Untuk beat penutup berbasis kartu perbandingan, statistik, atau ringkasan 3 langkah (bukan seluruh video):
```js
const sc = UMPKit.createScene({
  id: 'summary',
  header: false,     // true/eyebrow/title bila butuh header; false -> stage naik ke y: 152
  frameless: true,   // menghilangkan bingkai kotak .ump-stage-frame di slotA
  layout: 'two-slot', // 'two-slot' | 'split-vertical' | 'full-stage'
  slotB: UMPKit.compareCards(
    { icon: 'rain', kicker: 'OKT–MAR', title: 'Musim Hujan', sub: 'Angin basah dari Asia.', tone: 'cold' },
    { icon: 'sun', kicker: 'APR–SEP', title: 'Musim Kemarau', sub: 'Angin kering dari Australia.', tone: 'warm' }
  ),
  footnote: '0° Khatulistiwa menjaga suhu hangat sepanjang tahun', // dirender tepat di bawah slotB
});
```
Pada `UMPKit.createTimeline({ fps, durationFrames, scenes })`, scene dengan `start === 0` otomatis memakai `fadeIn = 0` (frame 0 langsung tampil utuh) dan `createTimeline` langsung memanggil `seek(0)` saat inisialisasi.

## 4. Primitif SVG, Peta, Konektor & Kartu

Semua primitif peta/sains menerima `frameless: true` (tanpa background kotak laut opak — menempel mulus di atas `world.atmosphere(...)`) serta `fit: 'contain' | 'cover'`:

- **Peta & Sains (SVG DOM Node):**
  - `UMPKit.map.asiaAustralia({ monsoon: 'none'|'overview'|'wet-west'|'dry-east', windProgress, phase, frameless, fit, theme })`
  - `UMPKit.map.indonesia({ showOcean, equator, highlight, progress, frameless, fit, theme })`
  - `UMPKit.map.world({ highlightEquator, frameless, fit, theme })`
  - `UMPKit.science.earthTilt({ tiltDeg: 23.5, showRays: true, highlightEquator, progress, fit, theme })`
- **Panah & Callout Geometri:**
  - `UMPKit.curvedArrow({ from, to, bend, control, color, width, headSize, progress, label, theme })`
  - `UMPKit.flowBand({ streams, color, progress, phase, dots, dotColor, theme })`
  - `UMPKit.calloutPin({ id, x, y, dx, dy, width, height, label, sub, tone, theme })` (`data-callout` otomatis diset)
- **Ikon, Kartu & Chart:**
  - `UMPKit.icon(name, { size, color, strokeWidth })` (26 ikon: `sun`, `rain`, `wind`, `globe`, `compass`, `cloud`, `cloudRain`, `thermometer`, `droplet`, `mountain`, `leaf`, `wave`, `arrowRight`, `arrowUp`, `arrowDown`, `clock`, `calendar`, `spark`, `check`, `warning`, `info`, `target`, `layers`, `chart`, `mapPin`, `bolt`)
  - `UMPKit.badge(text, { tone })`, `UMPKit.statCard({ icon, value, label, sub, tone, barProgress })`
  - `UMPKit.compareCards(leftObj, rightObj)`, `UMPKit.stepper(items, activeIndex)`
  - `UMPKit.barChart({ items, progress })`, `UMPKit.donutChart({ segments, centerValue, centerSub, progress })`, `UMPKit.thermometer({ value, min, max, label, tone, progress })`

Semua utilitas animasi `UMPKit.anim.*` (`clamp`, `lerp`, `invLerp`, `smoothstep`, `easeOutCubic`, `easeInOutCubic`, `easeOutBack`, `stagger`, `stepTime`, `sceneEnvelope`, `countTo`, `seededRand`) murni deterministik (tanpa `Math.random()` / `Date.now()`).

## 5. Karaoke Frosted Pill & Batas Durasi `3600` Frame

- `duration_frames` maksimal `3600` (`120` detik @ `30 FPS`).
- Timeout render pada `ump_core/worker.py` otomatis diskalakan di atas `1800` frame (`ceil(600 + 0.17 * duration_frames)` detik; ~`1212` detik pada `3600` frame).
- Karaoke web (`subtitle_mode: "web"`, `subtitle_effect: "karaoke"`, `draws_speech_text: false`) otomatis membaca tema dari `style_id` (Montserrat + Inter/DejaVu fallback, frosted pill kontras tinggi, `active_scale: 1.1`, `pause_bridge_ms: 220`), opsional dapat di-override via `karaoke_style` di payload `write_composition`.

## 6. Audio Offline (`synthesize_bgm`, `synthesize_sfx`, `audio_mix`)

- **Auto BGM stdlib-only:** panggil `ump_job` `{action: "synthesize_bgm", job_id, rev, track_id: "bgm", duration_ms, style_id, mood}` (mood opsional: `calm-explainer`, `editorial-warm`, `tech-pulse`, `upbeat-pop`, `cinematic-subtle`).
- **SFX Transisi (`<= 64` cues):** panggil `ump_job` `{action: "synthesize_sfx", job_id, rev, track_id: "sfx", duration_ms, sfx_cues: [{at_ms, kind}]}` (`whoosh`, `pop`, `chime`, `tick`, `thud`).
- **Auto-ducking & Loudnorm (`audio_mix`):** sertakan di `write_composition`:
  ```json
  "audio_mix": {"normalize": true, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": -10.0}
  ```
