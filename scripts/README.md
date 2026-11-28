# scripts/

Alat baris perintah untuk satu episode. Semua path dihitung dari lokasi script, jadi repo boleh dipindah.

| Script | Guna | Butuh jaringan |
|---|---|---|
| `setup.py` | Buat `.venv`, pasang `requirements.txt`, cek prasyarat, panaskan cache HyperFrames | ya (unduh paket) |
| `check.py` | Verifikasi prasyarat: node, npm, ffmpeg, ffprobe, Chrome, python3, jsonschema, edge-tts, HyperFrames `0.9.72` | ya (npx) |
| `caption.py` | Naskah → VO `mp3` + caption per kata + batas beat | ya untuk `edge` |
| `subs.py` | `captions.json` → subtitle ASS memakai font dan kotak aman dari `brand.json` | tidak |
| `render.py` | Validasi → HyperFrames check/render → bakar caption + audio → verifikasi ffprobe | ya (npx) |
| `verify_portability.py` | Ekspor HEAD ke clone sementara, cek aset/path lokal, validasi dan syntax; `--render` menguji render ulang | ya dengan `--render` |
| `import_local_audio.py` | Pin VO/audio hasil generator lokal sebagai track ber-hash dan provenance pada revisi job UMP; alat maintenance, bukan lampiran chat | tidak |

## Urutan satu episode

```bash
python3 scripts/setup.py                                    # sekali per clone
python3 templates/episode/validate.py demo/explain-9x16     # data episode
python3 scripts/caption.py demo/explain-9x16                # VO + caption
python3 scripts/render.py demo/explain-9x16 --project demo/hyperframes
```

Hasil: `out/<episode>/<episode>.mp4` (di-ignore Git).

## Audio lokal untuk job UMP

Saat VO dibuat oleh generator lokal dan bukan dikirim sebagai lampiran Telegram, jangan
menyebutnya `Telegram DM audio attachment`. Simpan audio sendiri di
`<DATA_ROOT>/imports/<nama>.m4a` (direktori mode 700, file mode 600), catat SHA-256 dan
generator/model sebenarnya, lalu jalankan dari root repo:

```bash
PYTHONPATH=. python3 -m scripts.import_local_audio \
  --root "$HOME/.hermes/ump" --job-id '<job-id>' --rev '<rev>' \
  --source-name '<nama>.m4a' --track-id voice --kind voice \
  --sha256 '<sha256-file>' --provenance 'Piper <voice-id>, local generation'
```

Hasilnya adalah **revisi baru** dengan `audio_library`, bukan video yang sudah dimux.
`write_composition` harus mem-pin `blob_ref` itu dalam `audio_tracks`, mengaktifkan
`audio_enabled`, dan render ulang lewat `ump_render`. Buktikan audio stream dan hash
source bundle pada run tersebut; jangan menyatakan word timing/ASS/speech anchor lulus
jika naskah yang disetujui dan timeline provider belum ada.

## Opsi penting

- `caption.py --force` menimpa VO/caption yang sudah ada. Tanpa flag ini, keluaran lama dipertahankan.
- `render.py --preview` membuat MP4 540×960 CRF 23. Validasi resolusi dilewati karena bukan master.
- `render.py --snapshot 1,4,8` hanya mengambil PNG di detik tersebut — cara termurah memeriksa frame kunci.
- `render.py --keep-frames` menyimpan `frames.mp4` (hasil HyperFrames sebelum caption dan audio).
- `render.py --skip-check` melewati `hyperframes check` bila sudah dijalankan sendiri.

## Hal yang tidak boleh diubah tanpa alasan

- **HyperFrames dipatok `0.9.72`** di `render.py`, `setup.py`, dan `package.json` demo. Naikkan versi di ketiga tempat sekaligus lalu render ulang demo.
- **`HYPERFRAMES_CACHE_DIR`** diarahkan ke `~/.hermes/hyperframes-cache` (mode 700). HyperFrames menolak menjalankan Chrome dari `~/.cache` yang group-writable; `render.py` sudah mengurus ini sendiri.
- **`apad` pada jalur audio.** VO lebih pendek dari komposisi; tanpa `apad` lalu `-shortest`, kartu sumber ikut terpotong.
- **`data-duration` di root komposisi.** Tanpa atribut itu HyperFrames memotong video di cue terakhir, bukan di akhir timeline.

## Kode keluar

`0` sukses, `1` ada masalah (validasi, prasyarat, atau verifikasi ffprobe), `2` pemakaian salah. `render.py` berhenti pada kegagalan pertama dan mencetak perintah yang gagal.
