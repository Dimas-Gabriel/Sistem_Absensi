from flask import Flask, render_template, request, redirect, session, url_for, send_from_directory
from datetime import datetime
import os
import pandas as pd

app = Flask(__name__)
app.secret_key = "absensi-secret"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ================= USER =================
users = {
    "mahasiswa": {
        "andi": {"password": "123", "nama": "Andi"},
        "budi": {"password": "123", "nama": "Budi"},
        "citra": {"password": "123", "nama": "Citra"}
    },
    "dosen": {
        "dosenweb": {"password": "123", "nama": "Dosen Web", "matkul": ["pw"]},
        "dosenbd": {"password": "123", "nama": "Dosen Basis Data", "matkul": ["bd"]},
        "dosenjk": {"password": "123", "nama": "Dosen Jaringan", "matkul": ["jk"]}
    }
}

# ================= MATA KULIAH =================
matkul_list = {
    "pw": "Pemrograman Web",
    "bd": "Basis Data",
    "jk": "Jaringan Komputer"
}

# ================= DATA ABSENSI =================
absensi = {
    k: {
        "Andi": [],
        "Budi": [],
        "Citra": []
    } for k in matkul_list
}

# ================= RULE BASED =================
def cek_status(waktu):
    hadir = waktu.replace(hour=8, minute=0, second=0)
    telat = waktu.replace(hour=8, minute=30, second=0)
    if waktu <= hadir:
        return "Hadir"
    elif waktu <= telat:
        return "Telat"
    return "Tidak Hadir"

def sudah_absen_hari_ini(riwayat, tanggal):
    return any(r["tanggal"] == tanggal for r in riwayat)

def statistik(riwayat):
    return {
        "Hadir": sum(1 for r in riwayat if r["status"] == "Hadir"),
        "Telat": sum(1 for r in riwayat if r["status"] == "Telat"),
        "Tidak Hadir": sum(1 for r in riwayat if r["status"] == "Tidak Hadir")
    }

# ================= ROUTES =================
@app.route("/", methods=["GET", "POST"])
def index():
    error = None

    if request.method == "POST" and "login" in request.form:
        role = request.form["role"]
        user = request.form["username"]
        pwd = request.form["password"]

        if user in users.get(role, {}) and users[role][user]["password"] == pwd:
            session["role"] = role
            session["username"] = user
        else:
            error = "Login gagal"

    if session.get("role") == "mahasiswa":
        nama = users["mahasiswa"][session["username"]]["nama"]
        return render_template("index.html", role="mahasiswa", nama=nama, matkul_list=matkul_list)

    if session.get("role") == "dosen":
        dosen = users["dosen"][session["username"]]
        rekap = {}

        for kode in dosen["matkul"]:
            rekap[kode] = {}
            for nama, riwayat in absensi[kode].items():
                rekap[kode][nama] = {
                    "stat": statistik(riwayat),
                    "records": riwayat
                }

        return render_template(
            "index.html",
            role="dosen",
            nama=dosen["nama"],
            matkul_list=matkul_list,
            rekap=rekap
        )

    return render_template("index.html", error=error)

# ===== ABSEN =====
@app.route("/absen/<kode>", methods=["GET", "POST"])
def absen(kode):
    if session.get("role") != "mahasiswa" or kode not in absensi:
        return redirect(url_for("index"))

    nama = users["mahasiswa"][session["username"]]["nama"]
    riwayat = absensi[kode][nama]
    pesan = None

    if request.method == "POST":
        tanggal = datetime.now().strftime("%Y-%m-%d")

        if sudah_absen_hari_ini(riwayat, tanggal):
            pesan = "Anda sudah absen hari ini."
        else:
            waktu = datetime.now()
            foto = request.files["foto"]
            filename = f"{nama}_{kode}_{tanggal}_{waktu.strftime('%H%M%S')}.jpg"
            foto.save(os.path.join(UPLOAD_FOLDER, filename))

            riwayat.append({
                "tanggal": tanggal,
                "jam": waktu.strftime("%H:%M:%S"),
                "status": cek_status(waktu),
                "foto": filename
            })
            pesan = "Absensi berhasil."

    return render_template(
        "index.html",
        role="absen",
        nama=nama,
        kode=kode,
        matkul_list=matkul_list,
        data=riwayat,
        pesan=pesan
    )

# ===== EXPORT EXCEL =====
@app.route("/export/<kode>")
def export_excel(kode):
    if session.get("role") != "dosen":
        return redirect(url_for("index"))

    dosen = users["dosen"][session["username"]]
    if kode not in dosen["matkul"]:
        return "Akses ditolak", 403

    rows = []
    for nama, riwayat in absensi[kode].items():
        stat = statistik(riwayat)
        rows.append({
            "Mahasiswa": nama,
            "Hadir": stat["Hadir"],
            "Telat": stat["Telat"],
            "Tidak Hadir": stat["Tidak Hadir"]
        })

    df = pd.DataFrame(rows)
    filename = f"rekap_{kode}.xlsx"
    df.to_excel(filename, index=False)

    return send_from_directory(".", filename, as_attachment=True)

@app.route("/uploads/<filename>")
def uploads(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)