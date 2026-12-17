import hashlib
import sqlite3
import pandas as pd

KATEGORI_AWAL = [
    "Uang Bulanan", "Beasiswa", "Makanan",
    "Transportasi", "Kebutuhan Kuliah", "Hiburan", "Lainnya"
]


class Database:
    def __init__(self, nama_file="moneytrack.db"):
        self.nama_file = nama_file
        self.siapkan_tabel()

    def koneksi(self):
        conn = sqlite3.connect(self.nama_file)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @staticmethod
    def hash_password(password):
        return hashlib.sha256(password.encode()).hexdigest()

    def siapkan_tabel(self):
        with self.koneksi() as conn:
            # Tabel users (induk)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nama TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )
            """)

            # Migrasi otomatis jika tabel users lama belum punya kolom password
            kolom_user = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
            if "password" not in kolom_user:
                default_pw = self.hash_password("1234")
                conn.execute(f"ALTER TABLE users ADD COLUMN password TEXT NOT NULL DEFAULT '{default_pw}'")

            # Buat akun default 'Utama' (password: 1234) jika belum ada
            conn.execute(
                "INSERT OR IGNORE INTO users (nama, password) VALUES (?, ?)",
                ("Utama", self.hash_password("1234"))
            )
            id_utama = conn.execute("SELECT id FROM users WHERE nama = 'Utama'").fetchone()[0]

            # Tabel kategori (induk)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kategori (
                    nama TEXT PRIMARY KEY
                )
            """)

            # Tabel transaksi (anak, berelasi ke users & kategori)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transaksi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tanggal TEXT NOT NULL,
                    jenis TEXT NOT NULL,
                    kategori TEXT NOT NULL,
                    keterangan TEXT NOT NULL,
                    jumlah REAL NOT NULL,
                    user_id INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (kategori) REFERENCES kategori(nama),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)

            # Migrasi otomatis jika tabel transaksi lama belum punya kolom user_id
            kolom_tr = [r[1] for r in conn.execute("PRAGMA table_info(transaksi)").fetchall()]
            if "user_id" not in kolom_tr:
                conn.execute(f"ALTER TABLE transaksi ADD COLUMN user_id INTEGER NOT NULL DEFAULT {id_utama}")

            for k in KATEGORI_AWAL:
                conn.execute("INSERT OR IGNORE INTO kategori (nama) VALUES (?)", (k,))

            conn.execute("""
                INSERT OR IGNORE INTO kategori (nama)
                SELECT DISTINCT kategori FROM transaksi
            """)

    # --- AUTENTIKASI USER ---
    def daftar_user(self, nama, password):
        nama_bersih = nama.strip()
        if not nama_bersih or not password:
            return False, "Username dan password wajib diisi."
        try:
            with self.koneksi() as conn:
                conn.execute(
                    "INSERT INTO users (nama, password) VALUES (?, ?)",
                    (nama_bersih, self.hash_password(password))
                )
            return True, f"Akun '{nama_bersih}' berhasil dibuat! Silakan login."
        except sqlite3.IntegrityError:
            return False, f"Username '{nama_bersih}' sudah digunakan."

    def login_user(self, nama, password):
        nama_bersih = nama.strip()
        with self.koneksi() as conn:
            row = conn.execute(
                "SELECT id, nama FROM users WHERE nama = ? AND password = ?",
                (nama_bersih, self.hash_password(password))
            ).fetchone()
        return row  # mengembalikan (id, nama) jika cocok, atau None jika salah

    # --- AMBIL DAFTAR USER UNTUK PERBANDINGAN ---
    def ambil_daftar_user(self):
        with self.koneksi() as conn:
            rows = conn.execute("SELECT id, nama FROM users ORDER BY nama").fetchall()
        return rows  # list berisi (id, nama)

    def ambil_transaksi_banyak_user(self, list_user_id):
        if not list_user_id:
            return pd.DataFrame()
        tanda_tanya = ",".join("?" for _ in list_user_id)
        query = f"""
            SELECT u.nama AS User, t.tanggal AS Tanggal, t.jenis AS Jenis,
                   t.kategori AS Kategori, t.jumlah AS Jumlah
            FROM transaksi t
            JOIN users u ON t.user_id = u.id
            WHERE t.user_id IN ({tanda_tanya})
            ORDER BY t.tanggal DESC
        """
        with self.koneksi() as conn:
            df = pd.read_sql_query(query, conn, params=tuple(int(i) for i in list_user_id))
        return df

    # --- KATEGORI ---
    def ambil_kategori(self):
        with self.koneksi() as conn:
            rows = conn.execute("SELECT nama FROM kategori ORDER BY nama").fetchall()
        return [r[0] for r in rows]

    # --- CRUD TRANSAKSI ---
    def tambah(self, tanggal, jenis, kategori, keterangan, jumlah, user_id):
        with self.koneksi() as conn:
            conn.execute("INSERT OR IGNORE INTO kategori (nama) VALUES (?)", (kategori,))
            conn.execute(
                """INSERT INTO transaksi
                   (tanggal, jenis, kategori, keterangan, jumlah, user_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (str(tanggal), jenis, kategori, keterangan.strip(), float(jumlah), int(user_id))
            )

    def ambil_semua(self, user_id):
        with self.koneksi() as conn:
            df = pd.read_sql_query("""
                SELECT id AS ID, tanggal AS Tanggal, jenis AS Jenis,
                       kategori AS Kategori, keterangan AS Keterangan, jumlah AS Jumlah
                FROM transaksi
                WHERE user_id = ?
                ORDER BY tanggal DESC, id DESC
            """, conn, params=(int(user_id),))
        if not df.empty:
            df["Tanggal"] = pd.to_datetime(df["Tanggal"]).dt.date
        return df

    def ubah(self, id_data, tanggal, jenis, kategori, keterangan, jumlah):
        with self.koneksi() as conn:
            conn.execute(
                """UPDATE transaksi
                   SET tanggal=?, jenis=?, kategori=?, keterangan=?, jumlah=?
                   WHERE id=?""",
                (str(tanggal), jenis, kategori, keterangan.strip(), float(jumlah), int(id_data))
            )

    def hapus(self, id_data):
        with self.koneksi() as conn:
            conn.execute("DELETE FROM transaksi WHERE id=?", (int(id_data),))