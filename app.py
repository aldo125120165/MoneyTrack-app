from datetime import date
import altair as alt
import streamlit as st

from database import Database
from analisis import Analisis

st.set_page_config(page_title="MoneyTrack", page_icon="💰", layout="wide")

db = Database()

# Simpan status login di session_state
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "user_nama" not in st.session_state:
    st.session_state.user_nama = None

# =========================================================
# SIDEBAR KIRI: MENU USER (LOGIN / DAFTAR / LOGOUT)
# =========================================================
with st.sidebar:
    st.title("💰 MoneyTrack")
    st.caption("Kelola keuangan pribadi per pengguna")
    st.divider()

    if st.session_state.user_id is not None:
        st.success(f"👤 Login sebagai: **{st.session_state.user_nama}**")
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.user_id = None
            st.session_state.user_nama = None
            st.rerun()
    else:
        menu_user = st.radio("Menu User", ["Login", "Daftar Akun"])

        if menu_user == "Login":
            with st.form("form_login"):
                in_nama = st.text_input("Username")
                in_pw = st.text_input("Password", type="password")
                if st.form_submit_button("Login", use_container_width=True):
                    user = db.login_user(in_nama, in_pw)
                    if user:
                        st.session_state.user_id = user[0]
                        st.session_state.user_nama = user[1]
                        st.rerun()
                    else:
                        st.error("Username atau password salah.")
            st.caption("Akun bawaan: `Utama` | Password: `1234`")
        else:
            with st.form("form_daftar", clear_on_submit=True):
                reg_nama = st.text_input("Username Baru")
                reg_pw = st.text_input("Password Baru", type="password")
                if st.form_submit_button("Daftar", use_container_width=True):
                    ok, pesan = db.daftar_user(reg_nama, reg_pw)
                    if ok:
                        st.success(pesan)
                    else:
                        st.warning(pesan)

# =========================================================
# HALAMAN UTAMA
# =========================================================
if st.session_state.user_id is None:
    st.title("💰 MoneyTrack")
    st.info("Silakan **Login** atau **Daftar Akun** melalui menu di sebelah kiri untuk mulai mencatat keuanganmu.")
    st.stop()

user_id_aktif = st.session_state.user_id
nama_aktif = st.session_state.user_nama

df = db.ambil_semua(user_id_aktif)
an = Analisis(df)
kategori_list = db.ambil_kategori()

st.title("💰 MoneyTrack")
st.caption(f"Catatan Keuangan Pribadi Mahasiswa — User: **{nama_aktif}**")

# Ringkasan Keuangan
masuk, keluar, saldo, rata_keluar = an.ringkasan()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Pemasukan", an.rupiah(masuk))
c2.metric("Pengeluaran", an.rupiah(keluar))
c3.metric("Sisa Saldo", an.rupiah(saldo))
c4.metric("Rata-rata Pengeluaran", an.rupiah(rata_keluar))

st.divider()

tab1, tab2, tab3, tab4 = st.tabs([
    "📝 Tambah",
    "📊 Grafik & Tren",
    "📋 Riwayat & Kelola",
    "👥 Bandingkan User",
])

# TAB 1: Tambah transaksi
with tab1:
    with st.form("form_tambah", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            tgl = st.date_input("Tanggal", value=date.today())
            jenis = st.selectbox("Jenis", ["Pemasukan", "Pengeluaran"])
            kat = st.selectbox("Kategori", kategori_list)
        with col2:
            ket = st.text_input("Keterangan")
            jml = st.number_input("Jumlah (Rp)", min_value=0, step=1000)

        if st.form_submit_button("Simpan", use_container_width=True):
            if jml > 0 and ket.strip():
                db.tambah(tgl, jenis, kat, ket, jml, user_id_aktif)
                st.success(f"Transaksi disimpan untuk user {nama_aktif}!")
                st.rerun()
            else:
                st.warning("Isi keterangan dan jumlah lebih dari 0.")

# TAB 2: Grafik Interaktif, Donut Kategori & Penjelasan Otomatis
with tab2:
    if df.empty:
        st.info(f"Belum ada transaksi untuk user **{nama_aktif}**.")
    else:
        insight = an.insight_keuangan()

        # 1. Status & Penjelasan Ringkas
        kotak_status = getattr(st, insight["warna"])
        kotak_status(
            f"**Status Keuangan: {insight['status']}** — "
            f"Rasio tabungan saat ini **{insight['rasio_hemat']:.1f}%**."
        )

        # Progress bar pemakaian pemasukan
        if masuk > 0:
            nilai_bar = min(max(insight["persen_terpakai"] / 100.0, 0.0), 1.0)
            st.progress(nilai_bar, text=f"Pemakaian dari total pemasukan: {insight['persen_terpakai']:.1f}%")

        st.divider()

        # 2. Dua kolom grafik berdampingan
        kol_kiri, kol_kanan = st.columns([3, 2])

        with kol_kiri:
            st.subheader("Perbandingan Pemasukan vs Pengeluaran")
            periode = st.selectbox("Periode", ["Harian", "Mingguan", "Bulanan"])
            grafik_df = an.data_grafik(periode).reset_index()
            grafik_long = grafik_df.melt(
                id_vars="Periode",
                value_vars=["Pemasukan", "Pengeluaran"],
                var_name="Jenis",
                value_name="Jumlah",
            )

            chart_batang = (
                alt.Chart(grafik_long)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                .encode(
                    x=alt.X("Periode:N", title="Periode", axis=alt.Axis(labelAngle=0)),
                    xOffset="Jenis:N",
                    y=alt.Y("Jumlah:Q", title="Jumlah (Rp)"),
                    color=alt.Color(
                        "Jenis:N",
                        scale=alt.Scale(
                            domain=["Pemasukan", "Pengeluaran"],
                            range=["#2ECC71", "#E74C3C"],
                        ),
                        legend=alt.Legend(orient="top", title=None),
                    ),
                    tooltip=[
                        alt.Tooltip("Periode:N", title="Periode"),
                        alt.Tooltip("Jenis:N", title="Jenis"),
                        alt.Tooltip("Jumlah:Q", title="Jumlah (Rp)", format=",.0f"),
                    ],
                )
                .properties(height=320)
            )
            st.altair_chart(chart_batang, use_container_width=True)

        with kol_kanan:
            st.subheader("Proporsi Pengeluaran per Kategori")
            kat_df = an.pengeluaran_per_kategori()
            if not kat_df.empty:
                chart_donut = (
                    alt.Chart(kat_df)
                    .mark_arc(innerRadius=55, outerRadius=105)
                    .encode(
                        theta=alt.Theta("Jumlah:Q"),
                        color=alt.Color(
                            "Kategori:N",
                            legend=alt.Legend(orient="bottom", title=None),
                        ),
                        tooltip=[
                            alt.Tooltip("Kategori:N", title="Kategori"),
                            alt.Tooltip("Jumlah:Q", title="Total (Rp)", format=",.0f"),
                            alt.Tooltip("Persentase:Q", title="Porsi (%)", format=".1f"),
                        ],
                    )
                    .properties(height=320)
                )
                st.altair_chart(chart_donut, use_container_width=True)
            else:
                st.info("Belum ada data pengeluaran untuk ditampilkan.")

        # 3. Ringkasan Insight & Tren SciPy
        st.divider()
        st.subheader("🧠 Ringkasan Analisis MoneyTrack")
        i1, i2 = st.columns(2)

        with i1:
            if insight["kat_terboros"]:
                nama_k, total_k, persen_k = insight["kat_terboros"]
                st.write(
                    f"• **Kategori Terbesar:** **{nama_k}** "
                    f"({an.rupiah(total_k)} atau **{persen_k:.1f}%** dari total pengeluaran)."
                )
            st.write(
                f"• **Rata-rata Transaksi Keluar:** {an.rupiah(insight['rata_keluar'])} per transaksi."
            )

        with i2:
            tren = an.tren_pengeluaran()
            if tren:
                slope, proyeksi = tren
                arah = "naik 📈" if slope > 0 else "turun 📉" if slope < 0 else "stabil ➖"
                st.write(
                    f"• **Tren Harian (SciPy):** Cenderung **{arah}** "
                    f"({an.rupiah(abs(slope))}/hari)."
                )
                st.write(
                    f"• **Proyeksi Besok:** Perkiraan pengeluaran sekitar **{an.rupiah(proyeksi)}**."
                )
            else:
                st.caption("• **Tren Harian (SciPy):** Tambahkan pengeluaran di minimal 2 tanggal berbeda untuk mengaktifkan proyeksi.")

# TAB 3: Tabel, Edit, Hapus, & Excel
with tab3:
    if df.empty:
        st.info(f"Belum ada data transaksi untuk user **{nama_aktif}**.")
    else:
        tampil = df.drop(columns=["ID"]).copy()
        tampil["Tanggal"] = tampil["Tanggal"].astype(str)
        st.dataframe(tampil, use_container_width=True, hide_index=True)

        st.download_button(
            f"📥 Unduh Laporan Excel ({nama_aktif})",
            data=an.buat_excel(),
            file_name=f"Laporan_MoneyTrack_{nama_aktif}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        st.divider()
        id_pilih = st.selectbox(
            "Pilih transaksi",
            options=df["ID"].tolist(),
            format_func=lambda i: (
                f"ID {i} | {df.loc[df['ID']==i, 'Tanggal'].iloc[0]} | "
                f"{df.loc[df['ID']==i, 'Keterangan'].iloc[0]} | "
                f"{an.rupiah(df.loc[df['ID']==i, 'Jumlah'].iloc[0])}"
            )
        )
        baris = df.loc[df["ID"] == id_pilih].iloc[0]

        with st.expander("✏️ Edit Transaksi"):
            with st.form("form_edit"):
                e_tgl = st.date_input("Tanggal", value=baris["Tanggal"])
                e_jenis = st.selectbox(
                    "Jenis", ["Pemasukan", "Pengeluaran"],
                    index=0 if baris["Jenis"] == "Pemasukan" else 1
                )
                idx_kat = kategori_list.index(baris["Kategori"]) if baris["Kategori"] in kategori_list else 0
                e_kat = st.selectbox("Kategori", kategori_list, index=idx_kat)
                e_ket = st.text_input("Keterangan", value=baris["Keterangan"])
                e_jml = st.number_input("Jumlah (Rp)", min_value=0.0, value=float(baris["Jumlah"]), step=1000.0)

                if st.form_submit_button("Simpan Perubahan"):
                    if e_jml > 0 and e_ket.strip():
                        db.ubah(id_pilih, e_tgl, e_jenis, e_kat, e_ket, e_jml)
                        st.success("Berhasil diubah!")
                        st.rerun()

        with st.expander("🗑️ Hapus Transaksi"):
            yakin = st.checkbox("Saya yakin ingin menghapus transaksi ini")
            if st.button("Hapus"):
                if yakin:
                    db.hapus(id_pilih)
                    st.success("Berhasil dihapus!")
                    st.rerun()
                else:
                    st.warning("Centang konfirmasi dulu.")

# TAB 4: Bandingkan Grafik Antar User
with tab4:
    st.subheader("👥 Perbandingan Keuangan Antar User")

    semua_user = db.ambil_daftar_user()
    dict_user = {nama: uid for uid, nama in semua_user}

    if len(dict_user) < 2:
        st.info("Belum ada user lain untuk dibandingkan. Daftarkan minimal 1 akun lagi dari menu sidebar.")
    else:
        pilihan_user = st.multiselect(
            "Pilih user yang ingin dibandingkan",
            options=list(dict_user.keys()),
            default=list(dict_user.keys()),
        )

        if not pilihan_user:
            st.warning("Pilih minimal 1 user untuk menampilkan grafik.")
        else:
            list_id = [dict_user[nama] for nama in pilihan_user]
            df_banding = db.ambil_transaksi_banyak_user(list_id)
            tabel_banding = Analisis.ringkasan_banding_user(df_banding, pilihan_user)

            kol1, kol2 = st.columns([3, 2])

            with kol1:
                st.write("**Perbandingan Pemasukan, Pengeluaran & Sisa Saldo**")
                data_long = tabel_banding.melt(
                    id_vars="User",
                    value_vars=["Pemasukan", "Pengeluaran", "Sisa Saldo"],
                    var_name="Metrik",
                    value_name="Jumlah",
                )
                chart_banding = (
                    alt.Chart(data_long)
                    .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                    .encode(
                        x=alt.X("User:N", title="User", axis=alt.Axis(labelAngle=0)),
                        xOffset="Metrik:N",
                        y=alt.Y("Jumlah:Q", title="Jumlah (Rp)"),
                        color=alt.Color(
                            "Metrik:N",
                            scale=alt.Scale(
                                domain=["Pemasukan", "Pengeluaran", "Sisa Saldo"],
                                range=["#2ECC71", "#E74C3C", "#3498DB"],
                            ),
                            legend=alt.Legend(orient="top", title=None),
                        ),
                        tooltip=[
                            alt.Tooltip("User:N", title="User"),
                            alt.Tooltip("Metrik:N", title="Metrik"),
                            alt.Tooltip("Jumlah:Q", title="Jumlah (Rp)", format=",.0f"),
                        ],
                    )
                    .properties(height=320)
                )
                st.altair_chart(chart_banding, use_container_width=True)

            with kol2:
                st.write("**Perbandingan Rasio Tabungan (%)**")
                chart_rasio = (
                    alt.Chart(tabel_banding)
                    .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, color="#F39C12")
                    .encode(
                        x=alt.X("User:N", title="User", axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("Rasio Tabungan (%):Q", title="Rasio (%)"),
                        tooltip=[
                            alt.Tooltip("User:N", title="User"),
                            alt.Tooltip("Rasio Tabungan (%):Q", title="Rasio (%)", format=".1f"),
                        ],
                    )
                    .properties(height=320)
                )
                st.altair_chart(chart_rasio, use_container_width=True)

            st.divider()
            st.write("**Tabel Ringkasan Perbandingan**")
            tabel_tampil = tabel_banding.copy()
            for col in ["Pemasukan", "Pengeluaran", "Sisa Saldo"]:
                tabel_tampil[col] = tabel_tampil[col].apply(an.rupiah)
            st.dataframe(tabel_tampil, use_container_width=True, hide_index=True)
