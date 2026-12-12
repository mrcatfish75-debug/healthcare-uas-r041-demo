# Healthcare Dashboard R05

Dashboard UAS Visualisasi Data untuk menjelajahi jumlah catatan masuk, sebaran tagihan, serta komposisi usia dan gender. Sumbernya adalah [Healthcare Dataset v2 di Kaggle](https://www.kaggle.com/datasets/prasad22/healthcare-dataset/data). Dataset bersifat sintetis. Dashboard memakai CSV bersih yang sudah disertakan.

R05 memakai Noto Serif untuk judul dan Noto Sans untuk kontrol, angka, tabel, serta grafik. Kedua font disertakan dalam folder `static/`. Header lebih ringkas dan pembatas antarbab menggantikan bingkai per grafik. Pratinjau memakai dataset dan perhitungan R04.1 Final. Tren dibuka dalam **Catatan per hari** dan komposisi kondisi medis tetap berupa grafik titik.

## Jalankan di Windows

1. Ekstrak seluruh ZIP ke folder baru, misalnya `D:\healthcare-dashboard-uas-r05`.
2. Buka PowerShell dan jalankan perintah berikut. Skrip membuat lingkungan Python 3.13 dan memasang dependensi pada eksekusi pertama.

    ```powershell
    Set-Location 'D:\healthcare-dashboard-uas-r05'
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Jalankan-R05.ps1
    ```

3. Buka [http://127.0.0.1:8509](http://127.0.0.1:8509). Tekan Ctrl+C di PowerShell untuk menghentikan dashboard.

Untuk menjalankan pengujian, tambahkan `-Test`. Gunakan `-Install` jika instalasi dependensi sebelumnya terputus dan `-Port 8510` jika port bawaan sedang dipakai.

Perintah manual tersedia untuk PowerShell yang membatasi eksekusi skrip.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8509
```

## Cara membaca dashboard

| Bagian | Perilaku |
|---|---|
| Tren | **Catatan per hari** dan **Total pilihan** menjadi tampilan awal. Pilih **Jumlah catatan** untuk melihat jumlah bulanan. Saat memilih dua atau tiga kondisi, gunakan **Bandingkan kondisi** untuk menampilkan satu seri per kondisi pada skala yang sama. Warna dan pola garis membedakan seri. Penanda berongga menunjukkan bulan parsial. |
| Catatan per hari | Jumlah catatan dibagi hari kalender dalam cakupan sumber. Penyebut tetap sama untuk semua kondisi pada bulan yang sama. Tabel tren mencantumkan jumlah, hari, catatan per hari, dan cakupan tanggal. |
| Tagihan | Kartu menampilkan total nilai sebagai angka utama. Jumlah dan persentase tagihan valid serta jumlah tagihan negatif tersedia di bawahnya. **Lihat nilai persis** membuka angka lengkap pada layar sempit. |
| Box plot | Median tampil di daftar yang bisa dibaca langsung. Jumlah pencilan dihitung menurut aturan 1,5 × IQR per kondisi pada pilihan aktif. Gunakan **Tabel lengkap tagihan** untuk membaca kuartil, ujung garis, dan jumlah pencilan. Tabel dapat digeser pada ponsel. |
| Komposisi | **Persentase dalam gender** membagi catatan pada tiap kelompok usia dengan seluruh catatan gender yang sama pada filter aktif. Pangsa kondisi memakai seluruh catatan aktif. |
| Pangsa kondisi | Titik menunjukkan persentase catatan tiap kondisi. Jumlah catatan berada di bawah nama kondisi. Garis titik-titik menandai acuan 100% dibagi jumlah kondisi terpilih, termasuk kondisi dengan nol catatan. Jika hanya satu kondisi dipilih, panel menampilkan ringkasan jumlah dan pangsa 100%. |
| Reset | Kembali ke periode penuh, enam kondisi, tren gabungan dalam catatan per hari, serta demografi dalam jumlah catatan. |

Satu baris bersih mewakili satu kejadian masuk. Satu orang dapat tercatat lebih dari sekali. Periode tanggal masuk mencakup 8 Mei 2019 sampai 7 Mei 2024. Setelah 534 duplikat identik dikeluarkan dari 55.500 baris mentah, ada 54.966 catatan bersih. Sebanyak 106 catatan bertagihan negatif tetap masuk perhitungan tren serta demografi. Statistik tagihan memakai 54.860 nilai nonnegatif pada periode penuh. Sumber tidak menyebutkan mata uang.

## Skenario demo

| Skenario | Yang perlu terlihat |
|---|---|
| Tampilan awal atau reset | 54.966 catatan masuk. Total tagihan persis 1.404.121.601,31 satuan dataset. 54.860 tagihan valid (99,81%) dan 106 dikeluarkan. Pangsa kondisi berkisar 16,55%–16,77%, dengan acuan 16,67%. |
| Asma dan Diabetes, Januari–Desember 2023 | Aktifkan **Bandingkan kondisi**. Asma dan Diabetes masing-masing unggul pada enam bulan penuh. Di November, Asma memiliki 119 catatan dan Diabetes memiliki 164. |
| Mei 2024 | Pada mode awal **Catatan per hari**, terlihat 212 catatan dari 1 sampai 7 Mei, atau 30,29 catatan per hari. |
| Diabetes, Januari–Desember 2023 | Ada 1.838 catatan, 1.834 tagihan valid, 4 dikeluarkan, median tagihan 25.028,04, dan median usia 51 tahun. |
| Persentase demografi | Jumlah persentase kelompok usia bagi setiap gender yang mempunyai data adalah 100% sebelum pembulatan tampilan. |

## Reproduksi

`prepare_healthcare_data.py` menyiapkan data bersih dari snapshot Kaggle v2 yang diletakkan di `data/data.csv`. Aplikasi dapat langsung dijalankan dari `data/processed/healthcare_clean.csv`. `analyze_healthcare_data.py` menghasilkan tabel analisis, sementara logika kalender dan agregasi dipakai oleh aplikasi. Folder `tests/` berisi pengujian filter, angka, warna, dan ukuran R04.
