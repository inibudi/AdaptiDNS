# Eksperimen 3 · Hasil rekonsiliasi RC3

Sesi 15 Agustus 2026, 09.00–17.00 WIB. Input berasal dari enam CSV pengguna. Hash SHA-256 ada di validation/inputs.json. Paket GitHub hanya memuat angka agregat. File input dan rincian per pengguna tetap terpisah.

## Observasi

| Pemeriksaan | Hasil |
|---|---:|
| Pengguna dan kueri | 5 dan 22.458 |
| Direct dan background | 2.805 dan 19.653 |
| Whitelist, judi, porno, penipuan | 21.715 / 646 / 52 / 45 |
| Kueri negatif direct dan background | 160 dan 583 |
| Akses negatif cocok dengan penalti | 743/743 |
| Penalti cocok dengan perubahan bandwidth | 743/743 |
| Reset cocok dengan perubahan bandwidth | 31/31 |
| Total perubahan bandwidth | 774 |
| Event digantikan, reset, masih aktif | 707 / 31 / 5 |
| Rantai terputus atau batas kategori salah | 0 |
| Episode | 36 |
| Jeda reset minimum, rerata, maksimum | 600,976 / 632,173 / 658,145 detik |
| Domain daftar, diakses, terdeteksi, kategori tepat | 151 / 101 / 96 / 94 |

Pencocokan memakai multiset pengguna, timestamp milidetik dan bandwidth sebelum/sesudah, ditambah kategori untuk pasangan akses dan penalti. Ini memeriksa konsistensi log aplikasi. Tidak ada capture perangkat independen. Domain dihitung unik dengan kecocokan nama persis setelah normalisasi huruf dan titik akhir. Dari 101 domain uji terakses, 95,05% terdeteksi dan 93,07% benar kategori. Ini bukan akurasi pada seluruh trafik.

## Replay kebijakan

CSV tidak memiliki kolom classification_path. Inferensi confidence sama dengan 1 untuk rule, selain itu svm, menghasilkan 702 dan 41 kandidat negatif. Status dipakai sebagai origin. Skor lapangan dipertahankan untuk pemetaan jalur sebelum skor kandidat diganti dengan sampel OOF. Empat profil menggunakan penugasan yang sama, sampling tanpa pengembalian per kelas prediksi dalam urutan alfabetis dengan NumPy default_rng(42). Pemilihan generator dilakukan setelah membandingkan hasil agregat dengan naskah. Tidak ada klaim kesamaan setiap keputusan dengan skrip asli atau klasifikasi ulang halaman 2026.

| Profil | Judi | Porno | Penipuan | Event | Episode | Reset | Aktif | Perubahan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Strict |646|52|39|737|36|31|5|768|
| Moderate |646|52|34|732|36|31|5|763|
| Lenient · tepat 600 detik |614|37|23|674|38|33|5|707|
| Lenient · scanner per menit |614|37|23|674|37|32|5|706|
| Monitor |0|0|0|0|0|0|0|0|

Kedua simulasi memproses 89.832 keputusan masing-masing. Jumlah event sama. Skenario controlled/ menutup episode tepat saat jatuh tempo dan mereproduksi angka Bab 6. Skenario scanner/ memeriksa setiap menit penuh mulai 09.00 dan mengikuti prinsip engine. Pada Lenient, deteksi pukul 11.31.10,228 jatuh tempo 11.41.10,228. Deteksi berikutnya pukul 11.41.16,652 mendahului pemindaian 11.42.00. Scanner mempertahankan episode yang sama. Profil lain tidak berubah. Ini penjelasan berdasarkan rekonstruksi. Konfirmasi semantik replay asli diperlukan sebelum menyatakan algoritma identik. Angka observasi 743 tetap terpisah dari 732 pada replay Moderate.

## Batas pengujian

Uji lokal SQLite dan simulasi, tanpa menjalankan perubahan pada perangkat nyata. Jalankan python -m unittest -v. Belum diuji pada MySQL, RouterOS fisik, trafik DNSMasq aktual, Nginx/Gunicorn produksi, GitHub Actions atau layanan Google Colab. Daftar target merupakan bahan evaluasi dan tidak dijadikan aturan pemblokiran otomatis.
