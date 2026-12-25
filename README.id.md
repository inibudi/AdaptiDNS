# AdaptiDNS · Eksperimen 3 | v2.0 RC3

## Validasi enam CSV dan Colab

Model sudah ada di model/. Untuk mengulangi audit offline dari akar repo gunakan Python 3.11 dengan dependensi requirements-server.txt. Tempatkan user_access.csv, penalty_logs.csv, bandwidth_logs.csv, gambling.csv, phishing.csv, porn.csv dalam satu folder data lokal. Jangan ubah urutan input.

~~~sh
python -m scripts.validate_field data output/run01
~~~

Gunakan direktori keluaran baru. Bandingkan hasil dengan validation/ dan baca [VALIDATION.md](VALIDATION.md). Alternatif Google Colab CPU, buka AdaptiDNS_Experiment3.ipynb dan pilih Run all. Unggah hanya enam CSV yang diizinkan untuk diproses di Colab. Notebook menyertakan skor OOF dan kode replay. AdaptiDNS_Colab.ipynb terpisah untuk melatih model. Tidak perlu melakukan training untuk replay.
Implementasi ulang Lampiran G dan Bab 6 disertasi v11.2 Budi Sunaryo. Paket mencakup mesin pemantauan, dashboard, model hasil pelatihan ulang, evaluasi offline, serta konfigurasi lab. Tahap kandidat rilis. Gunakan simulasi terlebih dahulu.

## Mulai di Windows 11

Ekstrak paket ke folder baru. Jalankan PowerShell dari direktori README dengan Python 3.11 x64. Akun dibuat interaktif dengan kata sandi minimal 12 karakter. Gunakan kata sandi berbeda untuk tiap akun. Jalankan migrasi berulang bila perlu, pembuatan akun hanya sekali.

~~~powershell
py -3.11 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-server.txt
& $py -m unittest -v
& $py -m scripts.migrate
& $py -m src.auth admin admin
& $py -m src.auth operator operator
& $py -m src.auth user demo --ip 192.0.2.1
$env:SESSION_KEY = (& $py -c "import secrets;print(secrets.token_hex(32))")
$env:DNS_LOG = "examples/dnsmasq.log"
& $py -m scripts.preflight
& $py -m scripts.demo
& $py -m flask --app wsgi run --host 127.0.0.1 --port 5000
~~~

Buka http://127.0.0.1:5000 dan masuk sebagai admin. Periksa Akses DNS, Penalti, Episode aktif, Bandwidth, Kebijakan, Riwayat kebijakan, dan Status queue. Ubah profil demo lalu bandingkan akses operator dan pengguna. Demo memproses empat kueri sekali saja. Pada Moderate, urutannya whitelist, judi via model, porno via aturan, penipuan via aturan. Satu episode dengan tiga event berakhir pada 9M/9M. Demo tidak memutar jam dan tidak menjalankan scanner latar. Uji otomatis menjalankan scanner dengan jam simulasi. Engine kontinu memerlukan Linux.

## Struktur Lampiran G

| Lokasi | Fungsi |
|---|---|
| src/main_system.py | Proses Linux tunggal, DNSMasq A/AAAA, pemetaan IPv4 terdaftar, rotasi log |
| src/classifier.py, prepare.py, predict.py | Whitelist, regex, halaman lokal atau HTTPS yang diizinkan, TF-IDF dan SVM sigmoid |
| src/policy.py | Strict 0,60, Moderate 0,70, Lenient 0,80 dengan konfirmasi, Monitor Only |
| src/penalty_engine.py, src/penalty_reset.py | Event, pergantian limit berdasarkan deteksi terakhir, episode, timer 600 detik, scanner 60 detik |
| src/mikrotik_client.py | API-SSL 8729, verifikasi sertifikat dan pembacaan ulang queue |
| src/database.py, database/ | MySQL pool, transaksi, skema dan migrasi bertahap, simulasi SQLite |
| src/auth.py, src/security.py | PBKDF2-SHA256, tiga peran, CSRF, cookie, penguncian 5 menit setelah 5 kegagalan |
| src/app.py, src/templates, src/static, wsgi.py | Flask, Gunicorn, SSE /api/stream, /healthz dan /readyz |
| scripts/ | Preflight, migrasi, demo, ekspor trace, replay dan sampling |
| deploy/, .github/workflows/ | systemd, Nginx TLS, CI MySQL dan pelatihan opsional |
| model/ | Data_TFIDF.pkl, SVC.pkl (audit), SVC_Calibrated.pkl, metadata, manifest, OOF, metrik dan checksum |

## Alur eksperimen

1. Baca [DEPLOYMENT.md](DEPLOYMENT.md). Buat akun dan kaitkan satu IPv4 stabil per pengguna. Kueri klien tak terdaftar diabaikan. Waktu internal UTC, berdasarkan saat pemrosesan.
2. Ganti contoh rules.json dengan aturan yang telah ditinjau. Daftar background mencocokkan domain persis, sisanya ditandai direct. Ini pendekatan untuk log baru. Saat replay gunakan origin asli. Aturan .invalid adalah contoh pengujian. Daftar historis 151 domain tidak tersedia dalam paket.
3. Siapkan teks UTF-8 bersih di pages/domain.txt. Bisa memakai python prepare.py example.com --html halaman.html setelah menginstal data NLTK. Untuk demo saja, python -m scripts.import_pages menyalin kolom contents XLSX ke snapshot per host, entri pertama yang tidak kosong. Jangan mengevaluasi generalisasi dari data latih. Tanpa teks atau akses yang diizinkan, hasil unknown dan abstain, tanpa penalti.
4. Grade dikelola admin per akun. Perubahan menaikkan policy_version dan menyimpan audit. Operator hanya membaca lintas akun. User hanya membaca data sendiri. Monitor tidak membuat penalti baru. Episode sebelumnya tetap mengikuti waktu pemulihan.
5. Jalankan python -m scripts.export_trace untuk menulis output/user_access.csv dari database. Simpan secara privat. Eksportir menolak menimpa file. Periksa perbedaan zona waktu sebelum replay.

## Replay empat profil tanpa router

~~~sh
python -m scripts.replay examples/trace.csv output/example --start 2026-08-15T09:00 --end 2026-08-15T17:00
python -m scripts.replay examples/trace.csv output/controlled --controlled --start 2026-08-15T09:00 --end 2026-08-15T17:00
~~~

Gunakan direktori baru tiap run. CSV contoh berisi empat baris buatan. Ganti dengan trace asli berformat sama, timestamp ISO, zona waktu seragam, path rule/svm, label judi/porno/penipuan/whitelist. Opsi --targets domains.txt menerima daftar satu domain per baris. Tanpa --controlled, gunakan confidence aktual dan kolom opsional svm_label/svm_confidence untuk konfirmasi Lenient. Ketiadaan konfirmasi dicatat dan tidak dieksekusi. Mode --controlled mengambil confidence OOF terkalibrasi terstratifikasi per label prediksi tanpa pengembalian menggunakan default_rng(42), urutan label alfabetis dan urutan berkas input. Ini rekonstruksi pemetaan berdasarkan uraian metode. Jalur awal tetap tersimpan. Konfirmasi disimulasikan menggunakan label dan skor sampel. Bandingkan decisions.csv dan summary.json. Scanner mulai pada --start. Pergeseran fase scanner dapat mengubah batas episode.

**Acuan Bab 6, hasil observasi diperiksa dari enam CSV pengguna.** [Zenodo Eksperimen 3](https://doi.org/10.5281/zenodo.23463512). Pengamatan 15 Agustus 2026, 09.00–17.00 WIB, 5 pengguna, 22.458 kueri, 743 event, 36 episode, 31 reset, 5 aktif. Replay terkontrol memiliki 89.832 keputusan. Event Strict 737, Moderate 732, Lenient 674, Monitor 0. Bedakan 743 event observasi dengan 732 keputusan Moderate replay.

