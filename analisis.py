from io import BytesIO
import numpy as np
import pandas as pd
from scipy import stats


class Analisis:
    def __init__(self, df):
        self.df = df.copy()

    @staticmethod
    def rupiah(nilai):
        return f"Rp {nilai:,.0f}".replace(",", ".")

    # Pandas + NumPy: ringkasan angka dasar
    def ringkasan(self):
        if self.df.empty:
            return 0.0, 0.0, 0.0, 0.0

        masuk = self.df[self.df["Jenis"] == "Pemasukan"]["Jumlah"].to_numpy()
        keluar = self.df[self.df["Jenis"] == "Pengeluaran"]["Jumlah"].to_numpy()

        total_masuk = float(np.sum(masuk)) if masuk.size else 0.0
        total_keluar = float(np.sum(keluar)) if keluar.size else 0.0
        rata_keluar = float(np.mean(keluar)) if keluar.size else 0.0
        saldo = total_masuk - total_keluar

        return total_masuk, total_keluar, saldo, rata_keluar

    # Pandas: data untuk grafik batang per periode
    def data_grafik(self, periode):
        if self.df.empty:
            return pd.DataFrame()

        g = self.df[["Tanggal", "Jenis", "Jumlah"]].copy()
        g["Tanggal"] = pd.to_datetime(g["Tanggal"])

        if periode == "Harian":
            g["Periode"] = g["Tanggal"].dt.strftime("%Y-%m-%d")
        elif periode == "Mingguan":
            g["Periode"] = g["Tanggal"].dt.to_period("W").dt.start_time.dt.strftime("%Y-%m-%d")
        else:
            g["Periode"] = g["Tanggal"].dt.to_period("M").dt.strftime("%Y-%m")

        tabel = g.pivot_table(
            index="Periode", columns="Jenis", values="Jumlah", aggfunc="sum", fill_value=0
        )
        for col in ["Pemasukan", "Pengeluaran"]:
            if col not in tabel.columns:
                tabel[col] = 0.0
        return tabel[["Pemasukan", "Pengeluaran"]].sort_index()

    # Pandas: total & persentase pengeluaran per kategori (untuk Donut Chart)
    def pengeluaran_per_kategori(self):
        keluar = self.df[self.df["Jenis"] == "Pengeluaran"].copy()
        if keluar.empty:
            return pd.DataFrame()

        tabel = keluar.groupby("Kategori", as_index=False)["Jumlah"].sum()
        tabel = tabel.sort_values("Jumlah", ascending=False)
        total = tabel["Jumlah"].sum()
        tabel["Persentase"] = np.round((tabel["Jumlah"] / total) * 100, 1) if total > 0 else 0.0
        return tabel

    # Penjelasan otomatis kondisi keuangan
    def insight_keuangan(self):
        masuk, keluar, saldo, rata_keluar = self.ringkasan()
        persen_terpakai = (keluar / masuk * 100) if masuk > 0 else 0.0
        rasio_hemat = ((masuk - keluar) / masuk * 100) if masuk > 0 else 0.0

        if masuk == 0 and keluar > 0:
            status, warna = "Defisit (belum ada pemasukan)", "error"
        elif saldo < 0:
            status, warna = "Defisit (pengeluaran melebihi pemasukan)", "error"
        elif persen_terpakai >= 80:
            status, warna = "Waspada (pengeluaran sudah ≥ 80% pemasukan)", "warning"
        elif persen_terpakai >= 50:
            status, warna = "Cukup Baik (pengeluaran terkendali)", "info"
        else:
            status, warna = "Sangat Hemat (tabungan masih di atas 50%)", "success"

        kat_df = self.pengeluaran_per_kategori()
        kat_terboros = None
        if not kat_df.empty:
            teratas = kat_df.iloc[0]
            kat_terboros = (teratas["Kategori"], float(teratas["Jumlah"]), float(teratas["Persentase"]))

        return {
            "persen_terpakai": persen_terpakai,
            "rasio_hemat": rasio_hemat,
            "status": status,
            "warna": warna,
            "kat_terboros": kat_terboros,
            "rata_keluar": rata_keluar,
        }

    # SciPy: regresi linear sederhana untuk melihat tren pengeluaran
    def tren_pengeluaran(self):
        keluar = self.df[self.df["Jenis"] == "Pengeluaran"].copy()
        if keluar.empty:
            return None

        harian = keluar.groupby("Tanggal")["Jumlah"].sum().sort_index()
        if len(harian) < 2:
            return None

        x = np.arange(len(harian))
        y = harian.to_numpy(dtype=float)
        hasil = stats.linregress(x, y)

        proyeksi = max(0.0, float(hasil.intercept + hasil.slope * len(harian)))
        return hasil.slope, proyeksi

    # Pandas + NumPy: ringkasan perbandingan antar user
    @staticmethod
    def ringkasan_banding_user(df_banding, daftar_nama_user):
        hasil = []
        for nama in daftar_nama_user:
            sub = df_banding[df_banding["User"] == nama] if not df_banding.empty else pd.DataFrame()
            masuk = float(np.sum(sub[sub["Jenis"] == "Pemasukan"]["Jumlah"].to_numpy())) if not sub.empty else 0.0
            keluar = float(np.sum(sub[sub["Jenis"] == "Pengeluaran"]["Jumlah"].to_numpy())) if not sub.empty else 0.0
            saldo = masuk - keluar
            rasio_hemat = round((saldo / masuk) * 100, 1) if masuk > 0 else 0.0
            hasil.append({
                "User": nama,
                "Pemasukan": masuk,
                "Pengeluaran": keluar,
                "Sisa Saldo": saldo,
                "Rasio Tabungan (%)": rasio_hemat,
            })
        return pd.DataFrame(hasil)

    # Pandas + openpyxl: ekspor Excel
    def buat_excel(self):
        masuk, keluar, saldo, rata_keluar = self.ringkasan()
        output = BytesIO()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            data = self.df.drop(columns=["ID"], errors="ignore").copy()
            data["Tanggal"] = data["Tanggal"].astype(str)
            data.to_excel(writer, sheet_name="Riwayat", index=False)

            ringkas = pd.DataFrame({
                "Keterangan": ["Pemasukan", "Pengeluaran", "Saldo", "Rata-rata Pengeluaran"],
                "Jumlah (Rp)": [masuk, keluar, saldo, rata_keluar],
            })
            ringkas.to_excel(writer, sheet_name="Ringkasan", index=False)

        output.seek(0)
        return output.getvalue()