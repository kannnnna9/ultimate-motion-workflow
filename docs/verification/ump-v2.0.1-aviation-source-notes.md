# Sumber primer kandidat — benchmark explainer mengapa pesawat bisa terbang

Status: persiapan untuk job `SLgxFNn2nhjmqC4Y` rev3. **Belum** menjadi artefak research UMP atau persetujuan operator. Rev2 bertopik pesisir tetap immutable tetapi tidak lagi aktif.

| ID | Sumber primer | Klaim yang didukung | Batasan |
| --- | --- | --- | --- |
| `nasa_four_forces` | NASA Glenn Research Center, [Four Forces on an Airplane](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/four-forces-on-an-airplane/) | Berat, gaya angkat, dorong, dan hambat bekerja pada pesawat; dorong melawan hambat dan gerak melalui udara memungkinkan sayap menghasilkan lift. | Keseimbangan gaya bergantung pada fase penerbangan; jangan mengatakan selalu sama di semua manuver. |
| `nasa_lift` | NASA Glenn Research Center, [Lift](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/lift-3/) | Sayap menghasilkan sebagian besar gaya angkat; distribusi tekanan dan pembelokan aliran adalah dua cara konsisten menjelaskan gaya aerodinamis. | Hindari narasi satu sebab ajaib; tidak semua sayap punya bentuk sama. |
| `nasa_factors` | NASA Glenn Research Center, [Factors That Affect Lift](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/factors-that-affect-lift/) | Sudut serang, bentuk, ukuran, kecepatan, dan udara memengaruhi lift; aliran udara dibelokkan oleh sayap. | Tidak menyiratkan menambah sudut serang tanpa batas selalu menambah lift. |
| `nasa_equal_transit` | NASA Glenn Research Center, [Equal Transit Theory Interactive](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/foilw1/) | Teori bahwa dua paket udara yang terpisah di depan sayap wajib bertemu lagi bersamaan di belakang adalah keliru. | Ini mengoreksi salah kaprah, bukan menolak seluruh hubungan kecepatan–tekanan. |
| `faa_aerodynamics` | FAA, [Pilot’s Handbook of Aeronautical Knowledge, Chapter 5: Aerodynamics of Flight](https://www.faa.gov/sites/faa.gov/files/regulations_policies/handbooks_manuals/aviation/phak/07_phak_ch5.pdf) | Empat gaya utama dan pengaruh kendali/kecepatan pada penerbangan. | Handbook penerbangan; untuk video 30 detik pilih inti yang bisa divisualisasikan tanpa klaim angka tak bersumber. |

## Arah enam beat awal (belum disetujui)
1. Pesawat menghadapi empat gaya: berat, angkat, dorong, hambat (`nasa_four_forces`, `faa_aerodynamics`).
2. Mesin mendorong pesawat maju; sayap bergerak relatif terhadap udara (`nasa_four_forces`).
3. Sayap dan sudut serang membelokkan aliran udara; panah visual mengikuti arah aliran (`nasa_factors`).
4. Distribusi tekanan menghasilkan gaya angkat; panah lift muncul pada kata yang disejajarkan (`nasa_lift`).
5. Dalam penerbangan lurus stabil, lift dan berat dapat seimbang, begitu pula dorong dan hambat (`nasa_four_forces`, `faa_aerodynamics`).
6. Ringkas: dorong mempertahankan gerak, sayap menghasilkan lift utama; jangan pakai mitos “udara atas/bawah harus bertemu serentak” (`nasa_four_forces`, `nasa_lift`, `nasa_equal_transit`).

Ini hanya kandidat untuk tahap research setelah brief rev3/artefak `UUaOrytILISHwruT` disetujui dari pesan operator baru. Tidak ada sumber atau approval yang disisipkan ke JobStore di tahap ini.
