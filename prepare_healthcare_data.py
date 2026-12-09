"""Siapkan Healthcare Dataset Kaggle versi 2 untuk dashboard UAS.

Simpan skrip di root proyek, sejajar dengan folder data, lalu jalankan
py -3.13 prepare_healthcare_data.py. Skrip memakai pustaka standar Python.
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import quantiles
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
SOURCE = "https://www.kaggle.com/datasets/prasad22/healthcare-dataset/data"
SOURCE_HASH = "d8c23c7dddaf0e1f5daf26182eb908c219d28a63bb574377c3ba6cb09be8a342"
SOURCE_COLUMNS = [
    "Name", "Age", "Gender", "Blood Type", "Medical Condition",
    "Date of Admission", "Doctor", "Hospital", "Insurance Provider",
    "Billing Amount", "Room Number", "Admission Type", "Discharge Date",
    "Medication", "Test Results",
]


def read_snapshot(raw_path: Path) -> tuple[int, list[dict[str, str]]]:
    data = raw_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_HASH:
        raise ValueError("SHA-256 data/data.csv berbeda dari snapshot Kaggle versi 2 yang diaudit.")

    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != SOURCE_COLUMNS:
        raise ValueError("Header CSV berbeda dari skema Kaggle versi 2.")

    seen: set[tuple[str, ...]] = set()
    records: list[dict[str, str]] = []
    empty_cells: Counter[str] = Counter()
    raw_count = 0
    for values in reader:
        raw_count += 1
        if len(values) != len(SOURCE_COLUMNS):
            raise ValueError(f"Jumlah kolom tidak sesuai pada baris CSV {reader.line_num}.")
        empty_cells.update(col for col, value in zip(SOURCE_COLUMNS, values) if not value.strip())
        key = tuple(values)
        if key not in seen:
            seen.add(key)
            records.append(dict(zip(SOURCE_COLUMNS, (value.strip() for value in values))))
    if empty_cells:
        raise ValueError(f"Ditemukan sel kosong menurut kolom: {dict(empty_cells)}.")
    return raw_count, records


def prepare_rows(records: list[dict[str, str]]) -> list[dict]:
    clean = []
    for record in records:
        age = int(record["Age"])
        arrival = date.fromisoformat(record["Date of Admission"])
        departure = date.fromisoformat(record["Discharge Date"])
        amount = Decimal(record["Billing Amount"])
        if not amount.is_finite() or age < 0 or departure < arrival:
            raise ValueError("Ditemukan angka tidak valid, usia negatif, atau tanggal keluar sebelum masuk.")

        clean.append({
            "admission_date": arrival,
            "admission_month": arrival.strftime("%Y-%m"),
            "discharge_date": departure,
            "length_of_stay_days": (departure - arrival).days,
            "age": age,
            "gender": record["Gender"],
            "medical_condition": record["Medical Condition"],
            "admission_type": record["Admission Type"],
            "billing_amount": format(amount, "f") if amount >= 0 else "",
            "billing_status": "eligible" if amount >= 0 else "negative",
        })
    return clean


def write_outputs(raw_count: int, clean: list[dict], output_dir: Path) -> tuple[int, list[str]]:
    first = min(row["admission_date"] for row in clean)
    last = max(row["admission_date"] for row in clean)
    partial_months = set()
    if first.day != 1:
        partial_months.add(first.strftime("%Y-%m"))
    if last.day != calendar.monthrange(last.year, last.month)[1]:
        partial_months.add(last.strftime("%Y-%m"))
    for row in clean:
        row["admission_month_partial"] = str(row["admission_month"] in partial_months).lower()

    eligible = [Decimal(row["billing_amount"]) for row in clean if row["billing_status"] == "eligible"]
    q1, _, q3 = quantiles(eligible, n=4, method="inclusive")
    margin = Decimal("1.5") * (q3 - q1)
    lower, upper = q1 - margin, q3 + margin
    outliers = sum(amount < lower or amount > upper for amount in eligible)
    condition_counts = Counter(row["medical_condition"] for row in clean)
    gender_counts = Counter(row["gender"] for row in clean)
    type_counts = Counter(row["admission_type"] for row in clean)
    ages = [row["age"] for row in clean]
    stays = [row["length_of_stay_days"] for row in clean]
    partial_list = ", ".join(sorted(partial_months)) or "Tidak ada"

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir, prefix="prepare-") as staging:
        csv_path = Path(staging) / "healthcare_clean.csv"
        report_path = Path(staging) / "quality_report.md"
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(clean[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(clean)
        clean_hash = hashlib.sha256(csv_path.read_bytes()).hexdigest()
        report = [
            "# Audit Healthcare Dataset",
            "",
            f"Sumber [Healthcare Dataset v2]({SOURCE}) oleh prasad22. Data bersifat sintetis.",
            "Satu baris bersih mewakili satu catatan masuk. Kolom nama tidak digunakan sebagai ID pasien.",
            "",
            "| Pemeriksaan | Hasil |",
            "|---|---:|",
            f"| Baris mentah | {raw_count} |",
            f"| Kolom mentah | {len(SOURCE_COLUMNS)} |",
            "| Sel kosong | 0 |",
            f"| Duplikat semua kolom yang dikeluarkan | {raw_count - len(clean)} |",
            f"| Catatan bersih untuk tren dan demografi | {len(clean)} |",
            f"| Tagihan negatif yang ditandai | {len(clean) - len(eligible)} |",
            f"| Catatan untuk statistik tagihan | {len(eligible)} |",
            f"| Outlier tagihan nonnegatif dengan pagar 1,5 × IQR | {outliers} |",
            f"| Pagar bawah dan atas IQR, dalam satuan dataset | {lower:.2f} sampai {upper:.2f} |",
            f"| Tanggal masuk minimum dan maksimum | {first} sampai {last} |",
            f"| Bulan masuk dengan cakupan sebagian | {partial_list} |",
            f"| Rentang usia | {min(ages)} sampai {max(ages)} tahun |",
            f"| Rentang lama rawat | {min(stays)} sampai {max(stays)} hari |",
            f"| Tanggal keluar mendahului tanggal masuk | {sum(days < 0 for days in stays)} |",
            "",
            "Duplikat persis diperiksa sebelum kolom dipilih. Salinan pertama tiap baris dipertahankan.",
            "Tagihan negatif tetap memiliki catatan masuk, dengan `billing_status=negative` dan nilai `billing_amount` kosong.",
            "Seluruh tagihan nonnegatif dipertahankan. IQR dipakai untuk pemeriksaan, tanpa penghapusan tambahan.",
            "Lama rawat dihitung sebagai tanggal keluar dikurangi tanggal masuk.",
            "Bulan awal dan akhir ditandai ketika tanggal pertama atau terakhir jatuh di tengah bulan.",
            "Ringkasan tagihan memakai satuan dataset karena deskripsi sumber tidak menetapkan mata uang.",
            "",
            f"- Kondisi medis ({len(condition_counts)}) — " + ", ".join(sorted(condition_counts)),
            f"- Gender ({len(gender_counts)}) — " + ", ".join(sorted(gender_counts)),
            f"- Jenis masuk ({len(type_counts)}) — " + ", ".join(sorted(type_counts)),
            f"- SHA-256 data mentah — `{SOURCE_HASH}`",
            f"- SHA-256 CSV bersih — `{clean_hash}`",
        ]
        report_path.write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
        csv_path.replace(output_dir / csv_path.name)
        report_path.replace(output_dir / report_path.name)

    return len(eligible), sorted(partial_months)


def main() -> int:
    try:
        raw_count, records = read_snapshot(ROOT / "data" / "data.csv")
        clean = prepare_rows(records)
        if not clean:
            raise ValueError("Tidak ada catatan yang bisa diproses.")
        output_dir = ROOT / "data" / "processed"
        eligible_count, partial_months = write_outputs(raw_count, clean, output_dir)
    except (OSError, ValueError, InvalidOperation, csv.Error) as exc:
        print(f"GAGAL | {exc}")
        return 1

    print("TAHAP 02 PASS | Healthcare Dataset v2")
    print(f"Baris mentah: {raw_count} | Duplikat persis: {raw_count - len(clean)}")
    print(f"Catatan bersih: {len(clean)} | Tagihan layak analisis: {eligible_count}")
    print(f"Tagihan negatif ditandai: {len(clean) - eligible_count}")
    print(f"Bulan parsial: {', '.join(partial_months)}")
    print(f"CSV: {output_dir / 'healthcare_clean.csv'}")
    print(f"Laporan: {output_dir / 'quality_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
