import os, time, math, sqlite3, html
from flask import Flask, request, redirect, url_for

app = Flask(__name__)
DB = "optik_kagawa.db"

def init_db():
    with sqlite3.connect(DB) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS simulasi_lensa(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL,
            nama TEXT, sph REAL, cyl REAL, axis INTEGER,
            box_a REAL, dbl REAL, diag_e REAL, pd REAL, ct REAL,
            p_eff REAL, eff_d REAL, et_150 REAL, et_160 REAL, et_167 REAL, et_174 REAL)""")

def bersihkan_data_24jam():
    batas = time.time() - 86400
    with sqlite3.connect(DB) as conn:
        conn.execute("DELETE FROM simulasi_lensa WHERE created_at < ?", (batas,))

def hitung_optik(sph, cyl, axis, box_a, dbl, diag_e, pd, ct):
    p_eff = sph + cyl * (math.sin(math.radians(axis)) ** 2)
    eff_d = (box_a + dbl - pd) + diag_e
    r = eff_d / 2.0
    hasil_et = []
    for n in (1.50, 1.60, 1.67, 1.74):
        sag = ((r ** 2) * abs(p_eff)) / (2000.0 * (n - 1.0))
        hasil_et.append(ct + sag)
    return p_eff, eff_d, hasil_et[0], hasil_et[1], hasil_et[2], hasil_et[3]

def buat_opsi(mulai, akhir, terpilih):
    opsi = []
    val = mulai
    while val <= akhir + 0.001:
        v = round(val, 2)
        sel = " selected" if abs(v - terpilih) < 0.01 else ""
        label = f"{v:+.2f}" if v != 0 else "0.00"
        opsi.append(f'<option value="{v:.2f}"{sel}>{label}</option>')
        val += 0.25
    return "".join(opsi)

def gambar_lensa_svg(label, p_eff, ct, et_val, warna):
    skala = 2.6
    t_tengah = min(56.0, max(3.5, (ct if p_eff <= 0 else et_val) * skala))
    t_tepi = min(56.0, max(3.5, (et_val if p_eff <= 0 else ct) * skala))
    x_depan = 22.0
    x_belakang_tepi = x_depan + t_tepi
    x_belakang_tengah = x_depan + t_tengah
    x_ctrl = (2.0 * x_belakang_tengah) - x_belakang_tepi
    path = f"M {x_depan:.1f},12 L {x_belakang_tepi:.1f},12 Q {x_ctrl:.1f},65 {x_belakang_tepi:.1f},118 L {x_depan:.1f},118 Z"
    ket = f"ET: {et_val:.2f} mm" if p_eff <= 0 else f"CT: {et_val:.2f} mm"
    return f"""<div style="border:1px solid #e0e4e8;border-radius:6px;padding:8px;text-align:center;background:#fafbfc">
      <div style="font-size:12px;font-weight:bold;color:#333">{label}</div>
      <svg width="110" height="130" viewBox="0 0 110 130">
        <line x1="8" y1="65" x2="102" y2="65" stroke="#bbb" stroke-dasharray="3,3" stroke-width="1"/>
        <path d="{path}" fill="{warna}" fill-opacity="0.35" stroke="{warna}" stroke-width="2"/>
      </svg>
      <div style="font-size:12px;font-weight:bold;color:#0d6efd">{ket}</div>
    </div>"""

@app.route("/", methods=["GET", "POST"])
def index():
    init_db()
    bersihkan_data_24jam()
    if request.method == "POST":
        nama = request.form.get("nama", "Pengunjung").strip() or "Pengunjung"
        sph = float(request.form["sph"])
        cyl = float(request.form["cyl"])
        axis = int(request.form["axis"])
        box_a = float(request.form["box_a"])
        dbl = float(request.form["dbl"])
        diag_e = float(request.form["diag_e"])
        pd = float(request.form["pd"])
        ct = float(request.form["ct"])
        h = hitung_optik(sph, cyl, axis, box_a, dbl, diag_e, pd, ct)
        with sqlite3.connect(DB) as conn:
            cur = conn.execute("""INSERT INTO simulasi_lensa
                (created_at,nama,sph,cyl,axis,box_a,dbl,diag_e,pd,ct,p_eff,eff_d,et_150,et_160,et_167,et_174)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (time.time(), nama, sph, cyl, axis, box_a, dbl, diag_e, pd, ct, *h))
            new_id = cur.lastrowid
        return redirect(url_for("index", pilih=new_id))

    with sqlite3.connect(DB) as conn:
        rows = conn.execute("SELECT * FROM simulasi_lensa ORDER BY id DESC").fetchall()

    pilih_id = request.args.get("pilih", type=int)
    active = next((r for r in rows if r[0] == pilih_id), None) if pilih_id else None
    if not active:
        active = rows[0] if rows else (0, time.time(), "Contoh", -5.50, -2.00, 160, 49, 16, 56, 64, 1.5, -5.73, 59.0, 5.83, 4.86, 4.35, 3.95)

    svg_box = "".join([
        gambar_lensa_svg("Index 1.50 (1.56)", active[11], active[10], active[13], "#6c757d"),
        gambar_lensa_svg("Index 1.60 (1.59)", active[11], active[10], active[14], "#0dcaf0"),
        gambar_lensa_svg("Index 1.67", active[11], active[10], active[15], "#0d6efd"),
        gambar_lensa_svg("Index 1.74", active[11], active[10], active[16], "#198754"),
    ])

    tr_html = "".join([
        f"<tr style='background:{'#e7f1ff' if r[0]==active[0] else '#fff'}'>"
        f"<td><input type='checkbox' {'checked' if r[0]==active[0] else ''} onchange=\"window.location='/?pilih={r[0]}'\"></td>"
        f"<td><b>{html.escape(r[2])}</b></td>"
        f"<td>{r[3]:+.2f}/{r[4]:+.2f}x{r[5]}</td>"
        f"<td>{r[6]:.0f}-{r[7]:.0f} (E:{r[8]:.0f})<br>PD:{r[9]:.0f}</td>"
        f"<td><b>{r[11]:+.2f}D</b></td><td><b>{r[12]:.1f}</b></td>"
        f"<td>{r[13]:.2f}</td><td>{r[14]:.2f}</td><td>{r[15]:.2f}</td><td>{r[16]:.2f}</td></tr>"
        for r in rows
    ])

    return f"""<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Simulasi Ketebalan Lensa</title>
    <style>body{{font-family:sans-serif;margin:12px;background:#f4f6f8}}
    .card{{background:#fff;padding:14px;border-radius:8px;box-shadow:0 2px 5px rgba(0,0,0,0.1);margin-bottom:14px}}
    input[type=text],input[type=number],select{{width:100%;padding:8px;margin:4px 0 10px;box-sizing:border-box;border:1px solid #ccc;border-radius:4px;background:#fff;font-size:14px}}
    input[type=checkbox]{{width:18px;height:18px;cursor:pointer}}
    .grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
    .btn-main{{width:100%;padding:12px;background:#0d6efd;color:#fff;border:none;border-radius:5px;font-size:15px;font-weight:bold;cursor:pointer}}
    .donasi{{background:#e8f4fd;border:1px solid #b6d4fe;border-radius:8px;padding:12px;text-align:center;margin-bottom:14px}}
    .btn-copy{{padding:6px 12px;background:#118eea;color:#fff;border:none;border-radius:4px;font-size:12px;font-weight:bold;cursor:pointer;margin-left:6px}}
    table{{width:100%;border-collapse:collapse;font-size:11px}}th,td{{border:1px solid #ddd;padding:5px;text-align:center}}
    th{{background:#0d6efd;color:#fff}}</style></head><body>
    <div class="card"><h3 style="margin-top:0">Simulasi Ketebalan Lensa</h3>
    <form method="POST">
    <div><label>Nama Pengguna / Pengunjung</label><input type="text" name="nama" placeholder="Masukkan nama Anda..." required></div>
    <div class="grid">
      <div><label>Sph (+/-)</label><select name="sph">{buat_opsi(-20.0, 20.0, active[3])}</select></div>
      <div><label>Cyl (+/-)</label><select name="cyl">{buat_opsi(-8.0, 6.0, active[4])}</select></div>
      <div><label>Axis (0-180)</label><input type="number" name="axis" value="{active[5]}" required></div>
      <div><label>PD Pasien (mm)</label><input type="number" step="0.5" name="pd" value="{active[9]}" required></div>
      <div><label>Box A (mm)</label><input type="number" step="0.5" name="box_a" value="{active[6]}" required></div>
      <div><label>DBL / Bridge (mm)</label><input type="number" step="0.5" name="dbl" value="{active[7]}" required></div>
      <div><label>Diagonal E (mm)</label><input type="number" step="0.5" name="diag_e" value="{active[8]}" required></div>
      <div><label>Min CT/ET (mm)</label><input type="number" step="0.1" name="ct" value="{active[10]}" required></div>
    </div>
    <button type="submit" class="btn-main">Hitung & Simpan Simulasi</button></form></div>
    <div class="card"><h4 style="margin-top:0">Visualisasi Penampang Lensa ({html.escape(active[2])} | P.Eff: {active[11]:+.2f} D | EffD: {active[12]:.1f} mm)</h4>
    <div class="grid">{svg_box}</div></div>
    <div class="donasi">
      <div style="font-size:13px;font-weight:bold;color:#084298;margin-bottom:4px">Dukung Pengembangan Aplikasi (Donasi DANA)</div>
      <div style="font-size:15px;font-weight:bold;color:#118eea">081317636761
        <button type="button" class="btn-copy" onclick="navigator.clipboard.writeText('081317636761');this.innerText='Tersalin!'">Salin Nomor</button>
      </div>
    </div>
    <div class="card" style="overflow-x:auto"><h4 style="margin-top:0">Daftar Simulasi 24 Jam Terakhir <small style="font-weight:normal;color:#666">(Ceklis nama untuk lihat gambar)</small></h4>
    <table><tr><th>Pilih</th><th>Nama</th><th>Resep</th><th>Frame & PD</th><th>P.Eff</th><th>EffD</th>
    <th>n 1.50<br><small>(1.56)</small></th><th>n 1.60<br><small>(1.59)</small></th><th>n 1.67</th><th>n 1.74</th></tr>
    {tr_html}</table></div>
    <div style="text-align:center;font-size:10px;color:#888;margin:10px 0">Tohiri_Kagawa</div></body></html>"""

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
