# Demo Healthcare Dashboard R04.1 Final di Render

Repo ini berisi aplikasi Streamlit dan CSV bersih sintetis dari Healthcare Dataset v2. Referensi data tersedia di README. Render menjalankan app.py dengan Python 3.12.16 dan port yang disediakan oleh layanan. Data dibaca dari repo saat aplikasi mulai. Demo tidak membutuhkan database.

## Unggah ke GitHub

Buat repositori privat baru dengan nama `healthcare-uas-r041-demo`. Pilih repositori kosong tanpa README, .gitignore, atau lisensi bawaan. Buka PowerShell di folder hasil ekstrak yang berisi `app.py` dan `render.yaml`. Jalankan sekali, dengan mengganti `USERNAME` sesuai nama akun GitHub.

```powershell
git init -b main
git add .
git commit -m "Prepare Healthcare Dashboard R04.1 Final for Render"
git remote add origin https://github.com/USERNAME/healthcare-uas-r041-demo.git
git push -u origin main
```

## Pasang di Render

1. Buka [dashboard Render](https://dashboard.render.com/) dan hubungkan GitHub. Beri Render akses pada repo demo.
2. Pilih **New → Blueprint**, lalu pilih repo demo pada cabang `main`. Render akan membaca `render.yaml` di akar repo.
3. Periksa ringkasan. Konfigurasi membuat satu **Web Service** di Singapura dengan paket **Free**. Buat Blueprint dan tunggu status **Live**.
4. Buka halaman layanan dan salin URL HTTPS `*.onrender.com`. Buka URL itu di jendela privat. Pastikan judul **Penerimaan Pasien di Rumah Sakit** dan **54.966** catatan terlihat. Uji satu filter dan **Reset filter**.

Jika memakai formulir **New → Web Service** secara manual, pilih runtime **Python 3**, instance **Free**, dan isi perintah serta variabel berikut.

| Isian | Nilai |
|---|---|
| Build Command | `python -m pip install -r requirements.txt` |
| Start Command | `python -m streamlit run app.py --server.address 0.0.0.0 --server.port "$PORT" --server.fileWatcherType none` |
| Health Check Path | `/_stcore/health` |
| Environment Variable | `PYTHON_VERSION=3.12.16` |

## Bagikan link demo

Dosen dapat membuka URL Render tanpa akses ke akun GitHub. Setelah 15 menit tanpa trafik, layanan gratis berhenti sementara. Kunjungan berikutnya memulainya otomatis dan pembuka pertama biasanya melihat layar pemuatan sekitar satu menit. Kuota gratis 750 jam per bulan dibagi antar layanan gratis di workspace.

Gunakan keterangan berikut saat mengumpulkan tugas.

> Buka demo Healthcare Dashboard R04.1 Final melalui [URL dari Render]. Jika muncul layar pemuatan pada kunjungan pertama, tunggu sekitar satu menit hingga dashboard terbuka.

Sertakan PDF laporan yang sudah memuat tangkapan layar sebagai cadangan. Simpan link demo di samping PDF dan uji link publik sebelum tenggat 21 Desember 2026.

Dokumentasi [paket gratis Render](https://render.com/docs/free) dan [Blueprint](https://render.com/docs/infrastructure-as-code).
