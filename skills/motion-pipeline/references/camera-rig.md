# Living World & Camera Rig (`UMPKit.createWorld`)

Panduan ini melengkapi `SKILL.md` untuk komposisi explainer / storytelling yang hidup (anti-slide, bebas kotak PPT berulang).

## Prinsip Inti: Dunia Hidup Full-Bleed + Kamera Eksplisit

Jangan membungkus setiap adegan dengan `.ump-stage-frame` berkotak dan header di setiap beat seolah presentasi PowerPoint. Bangun **satu dunia visual full-bleed `1080×1920`** dengan lapisan parallax, atmosfer latar, dan kamera sinematik yang dipicu secara eksplisit.

**Aturan Keras:**
1. **Tidak ada gerak kamera otomatis** (tanpa breathing/drift palsu — breathing hanya menyamarkan slide statis).
2. **Setiap beat shot WAJIB memilih verb kamera:**
   - `camera.key(atSec, { x, y, zoom, rot }, { ease })` — transisi halus (*move* / dolly / pan / zoom) menuju koordinat world `(x, y)` agar tepat di pusat layar `(540, 960)`.
   - `camera.cut(atSec, { x, y, zoom, rot })` — *hard cut* instan tepat pada `atSec` tanpa interpolasi mundur.
   - `camera.hold(fromSec, toSec, { change: "..." })` — menahan framing kamera **hanya boleh dipakai jika `{ change }` non-kosong** menjelaskan apa yang bergerak/berubah di dalam frame (sinar matahari memanjang, arus angin menggambar panah, titik hujan turun, angka bertumbuh).
3. **`camera.hold` tanpa `{ change }` non-kosong melempar `Error`** secara langsung saat runtime.
4. Di pipeline QA (`ump_core/quality.py:measure_static_seconds`), jeda statis tak dijelaskan (`> 3` detik berturut-turut dengan perubahan piksel `< 2%`) menandai review sebagai `pending_review`.

## API Lengkap `UMPKit.createWorld`

### 1. Inisialisasi Dunia

```js
const world = UMPKit.createWorld({
  style: 'flat-vector', // salah satu dari 20 style di styles/registry.json
  debugZones: false,    // true hanya saat debugging batas zona aman
});
```

Membuat:
- `world.root` (`.ump-canvas`)
- `world.worldEl` (`.ump-world`, `1080×1920`, `z-index: 10`)
- `world.screenLayer` (`.ump-screen-layer`, `1080×1920`, `z-index: 25`, diam terhadap kamera — cocok untuk badge bab kecil di top-safe `y: 44–120` atau judul tipis tanpa menabrak `y >= 1440`)

### 2. Atmosfer Latar (`world.atmosphere`)

Menambahkan layer atmosfer gradien full-bleed (nol URL eksternal, harmonis dengan tema):
- `'space'` — ruang angkasa kontras tinggi (untuk planet, sumbu bumi, orbit)
- `'tropical'` — atmosfer tropis hangat khatulistiwa
- `'rain'` — atmosfer lembap hujan / muson barat
- `'dry'` — atmosfer kering kemarau / angin timur
- `'ocean'` — atmosfer laut siang cerah (matahari lembut ke birunya samudra)
- `'sky'` — atmosfer langit siang terbuka (gradasi biru langit + cahaya cerah)
- **Peringatan `'space'`:** hanya untuk adegan ruang angkasa atau malam hari karena memiliki latar gelap pekat; JANGAN dipakai pada adegan siang/`flat-vector`.

```js
const atmoSky   = world.atmosphere('tropical');
const atmoRain  = world.atmosphere('rain', { opacity: 0 });
```

### 3. Lapisan Parallax (`world.layer`)

Setiap layer menampung SVG/grafis full-bleed dan bergerak mengikuti kamera secara proporsional terhadap `depth`:

```js
const bgGrid   = world.layer({ id: 'bg-grid', depth: 0.25 });   // garis lintang / grid jauh
const heroMap  = world.layer({ id: 'hero-map', depth: 1.0 });   // bumi / peta / primitif utama
const fgClouds = world.layer({ id: 'fg-clouds', depth: 1.35 }); // awan / partikel / pin depan
```

- `depth: 0` = tidak ikut pan/zoom (atmosfer)
- `depth: 0.25–0.5` = latar jauh (grid, garis lintang, halo matahari)
- `depth: 1.0` = objek hero utama
- `depth: 1.25–1.5` = elemen latar depan (awan, partikel angin, label aksen)

### 4. Keyframe Kamera & Beat

```js
world.camera
  .key(0.0,  { x: 540, y: 820, zoom: 1.0, rot: 0 })
  .hold(0.0, 2.2, { change: 'sinar matahari menembak dan bumi miring 23.5 derajat' })
  .key(3.6,  { x: 640, y: 760, zoom: 1.48, rot: -1.5 })
  .cut(4.5,  { x: 540, y: 780, zoom: 1.12, rot: 0 })
  .hold(4.5, 7.2, { change: 'arus angin muson dingin bergerak dari Asia membawa hujan ke Nusantara' });
```

### 5. Beat Callbacks, BeatGroup & Mount Timeline (`world.mountTimeline`)

Untuk mengisolasi node statis/dekoratif yang tersebar di beberapa parallax layer (`bgGrid`, `heroMap`, `fgClouds`) agar otomatis tersembunyi di luar rentang `[start, end)` beat-nya, ikat node tersebut ke `world.beatGroup(id)` lalu kirimkan ke `world.beat({ group })`:

```js
const b1 = world.beatGroup('beat-1');
const b1Badge = b1.add(fgClouds, calloutEl);

world.beat({
  start: 0,
  end: 4.5,
  group: b1,
  onSeek({ localProgress }) {
    atmoSky.style.opacity = '1';
    atmoRain.style.opacity = '0';
    heroMap.replaceChildren(
      UMPKit.science.earthTilt({ tiltDeg: 23.5, progress: localProgress, fit: 'cover' })
    );
  },
});

world.beat({
  start: 4.5,
  end: 10.0,
  onSeek({ localProgress, t }) {
    atmoSky.style.opacity = '0';
    atmoRain.style.opacity = '1';
    heroMap.replaceChildren(
      UMPKit.map.asiaAustralia({ monsoon: 'wet-west', windProgress: localProgress, phase: t * 0.6, frameless: true })
    );
  },
});

// Catatan helper angka: countTo WAJIB 4 argumen numerik (target, t, start, end[, decimals])
const pctLabel = UMPKit.anim.countTo(100, 0.5, 0, 1);

const api = world.mountTimeline({ fps: 30, durationFrames: 300 });
```

`world.mountTimeline(...)` otomatis mendaftarkan `window.UMP`, menghitung pose kamera di setiap frame, menerapkan transform parallax ke semua `layer`, mengelola visibilitas `el` dan `group`, menjalankan beat yang aktif, serta langsung memanggil `api.seek(0)` sehingga **frame 0 tidak pernah kosong**.

## Zona Aman pada Mode Full-Bleed

Meskipun dunia visual full-bleed membentang di `1080×1920`:
- Jangan taruh teks informasi penting di **`y >= 1440`** (zona subtitle karaoke & kontrol OS player) maupun **`y < 60`**.
- Fokus informasi hero idealnya berada di **`y: 160–1380`**.
- Di `world.screenLayer`, gunakan `.ump-zone-top` (progress rail berada di `y: 36–44px`) dan slot `.ump-chapter-badge` (`top: 66px; left: 64px;`) agar badge bab tidak menabrak progress bar; biarkan visual peta/sains berbicara penuh di belakangnya tanpa kartu/kotak putih yang memotong dunia.
