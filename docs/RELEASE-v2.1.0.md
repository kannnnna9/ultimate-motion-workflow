# UMP v2.1.0 — Standar Penyutradaraan & Koreografi Kamera

Rilis ini menutup penyebab paling sering dari keluhan "hasilnya masih terasa seperti PPT" pada UMP 2.0.1. Perbaikan 2.0.1 menyentuh cara sistem menangani temuan review; 2.1.0 menyentuh keputusan kreatifnya.

## Diagnosis yang mendasari rilis ini

Empat job 2.0.1 diamati dan gejalanya konsisten:

- **Pesawat di atas awan** — gerak maju terbaca, tetapi baling-baling digambar sebagai lingkaran di bidang layar sementara badan pesawat menghadap kanan. Objek terbaca flat karena tidak ada pemisahan kedalaman.
- **Petualangan sebutir nasi** — alur mulut sampai sel dipahami, tetapi terbaca sebagai rangkaian infografis: judul, penanda tahap, ilustrasi tengah, subtitle. Karakter tidak menjadi jangkar yang membawa penonton.
- **Pesan rahasia di malam hari** — tujuan cerita jelas, tetapi sudut pandang berubah tanpa pola, dan penjelasan cahaya kembali menjadi kotak rumus.
- **Kancil dan buaya** — tanpa bagian explainer sekalipun, kesan PPT muncul karena seluruh cerita diambil dari sudut lebar yang serupa. Gugup, mendapat ide, dan melompat punya bobot visual yang hampir sama.

Kesamaan keempatnya: keputusan POV, framing, aksi, dan ekspresi tidak ditentukan oleh apa yang perlu dilihat penonton pada momen itu.

## Aturan yang sekarang berlaku

1. **Kamera aktif & koreografi per beat.** Setiap job wajib menyatakan urutan ukuran shot per beat sebelum komposisi ditulis. Urutan baku: wide (konteks) → medium / close-up (fokus dan emosi) → dynamic tracking / push-in (aksi penentu). Kamera yang statis sepanjang video, dan tiga shot berturut-turut dengan framing identik, ditolak.
2. **Anti-infografis statis.** Penjelasan, angka, dan rumus tidak boleh tampil sebagai kotak teks yang melayang di atas latar diam. Informasi harus menjadi objek fisik, instrumen yang dipakai, atau aksi yang terlihat di dalam dunia cerita.
3. **Parallax & kontinuitas ruang.** Elemen bergerak wajib punya pemisahan kedalaman (z-index / transformasi 3D) supaya kecepatan latar, objek, dan subjek berbeda. Objek yang arah hadapnya bertentangan dengan arah geraknya adalah cacat, bukan gaya.
4. **Aksi sebelum label.** Perubahan keadaan di dunia (objek berpindah, karakter bereaksi, cahaya berubah) harus membawa cerita tanpa bantuan teks. Label menjelaskan apa yang sudah terlihat, bukan menggantikannya.

## Audio & VO

Alur impor audio dan penyelarasan timing lokal tetap seperti M3. Ditambahkan catatan dukungan TTS offline ringan (Piper, atau wrapper gTTS untuk kasus cepat) supaya job yang butuh VO tidak lagi bergantung pada rekaman manual di mesin tanpa GPU. Teks ke layanan TTS cloud tetap butuh opt-in operator.

## Batas rilis ini

- Aturan penyutradaraan berlaku sebagai panduan wajib di skill dan review; belum ada validator otomatis yang menolak komposisi secara mekanis. Penegakan lewat creative review dan `build_review`.
- Belum ada perubahan pada renderer, schema job, atau format artifact.
- Rollback: kembalikan `plugin.yaml` dan `skills/motion-pipeline/SKILL.md` ke versi 2.0.1, lalu hapus entri `[2.1.0]` dari `CHANGELOG.md`. Tidak ada migrasi data atau state job yang perlu dibatalkan.
