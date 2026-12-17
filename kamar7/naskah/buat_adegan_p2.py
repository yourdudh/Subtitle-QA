#!/usr/bin/env python3
"""Tulis adegan_p2.json: Kamar 7 Part 2 (d14-d22). Malam 23.46, hujan, lampu kedip, lentera mati, listrik padam,
tiga ketukan, kursi berhenti, suara Raka sendiri dari kursi, senter HP, gantungan kunci terbaca, gagang macet,
kursi goyang tiba-tiba di belakang punggung Raka di pintu.

Waktu narasi ditulis MUTLAK (detik dari awal video); fungsi `pasang_dialog` menaruh tiap baris di shot tempat baris itu
berakhir dengan t negatif, supaya shot tidak dipanjangkan susun_waktu.
Denah sama dengan Part 1 (lihat buat_adegan_p1.py).
"""
import json, os

PINTU_DEPAN = [1.75, 2.2]       # berdiri menghadap pintu, tangan kanan sampai gagang (1,885 ; 2,65 ; 1,0)
TENGAH = [0.85, 0.85]
MEJA = [-1.5, 0.3]
KURSI = [-2.05, 1.6]
KURSI_AKHIR = [1.75, 1.76]      # kursi pindah: sandaran menempel punggung Raka di pintu


def kam(pos, target, lensa, akhir=None, lacak=None, redam=None, goyang=0.4, fstop=None):
    k = {"jenis": "manual", "posisi": pos, "target": target, "lensa": lensa, "goyang": goyang, "bebas_halangan": False}
    if fstop:
        k["fstop"] = fstop
    if akhir:
        k["posisi_akhir"] = akhir
    if lacak:
        k["lacak"] = lacak
        k["redam"] = redam or 0.3
    return k


def A(jenis, t, **kw):
    return dict(tokoh="RAKA", jenis=jenis, t=t, **kw)


def E(t, eks):
    return {"tokoh": "RAKA", "t": t, "ekspresi": eks}


naskah = dict(json.load(open(os.path.join(os.path.dirname(__file__), "potongan.json"))))
S = []


def shot(sid, kamera, durasi, aksi=None, eks=None, sfx=None, transisi=None):
    s = {"id": sid, "kamera": kamera, "durasi": durasi}
    if aksi:
        s["aksi"] = aksi
    if eks:
        s["ekspresi"] = eks
    if sfx:
        s["sfx"] = sfx
    if transisi:
        s["transisi"] = transisi
    S.append(s)


SFX = "aset/sfx/"
# gantungan kunci terukur (pasca.blend): pusat ~(-1.585, 0.69, 1.17), normal muka ke arah Raka (-0.27, -0.96, 0)
_G = [-1.587, 0.699, 1.185]; _N = [-0.27, -0.96, 0.0]
def _dari(jarak, naik=0.0, geser=0.0):
    jarak = -jarak  # kamera di sisi belakang gantungan: kunci tidak menutupi tulisan (UV belakang dicerminkan)
    return [round(_G[0] + _N[0] * jarak - _N[1] * geser, 3), round(_G[1] + _N[1] * jarak + _N[0] * geser, 3), round(_G[2] + naik, 3)]
KUNCI_KAM = [(_dari(0.34, 0.06, -0.04), [_G[0], _G[1], _G[2] + 0.01]),
             (_dari(0.23, 0.0), [_G[0], _G[1], _G[2] + 0.001], _dari(0.2, 0.0)),
             (_dari(0.19, -0.004), [_G[0], _G[1], _G[2] - 0.004], _dari(0.155, -0.005))]
# ── d14 (mulai 0,3): jam 23.46, hujan, lampu kedip dua kali, lentera dinyalakan, apinya mengecil, mati ──
shot("s01", kam([1.95, -0.25, 1.95], [2.72, -0.6, 2.25], 42, akhir=[2.0, -0.32, 2.0]), 3.0)
shot("s02", kam([-0.9, 1.9, 1.5], [-2.6, 1.0, 1.35], 24, akhir=[-1.0, 1.8, 1.48]), 3.0,
     sfx=[{"t": 1.9, "file": SFX + "petir.mp3", "db": -6}])
shot("s03", kam([-0.7, -1.3, 1.25], [0.1, 0.0, 1.95], 22), 2.4,
     sfx=[{"t": 0.35, "file": SFX + "lampu_kedip.mp3", "db": -6}])
shot("s04", kam([-1.25, -0.95, 1.4], [-2.2, 0.5, 0.95], 28), 3.0,
     aksi=[A("telepon", 0.1, tangan="ka", durasi=0.5, tahan=1.2, tangan_di=[0.12, -0.5, 0.98])],
     eks=[E(0.0, "datar")], sfx=[{"t": 0.45, "file": SFX + "korek_lentera.mp3", "db": -5}])
shot("s05", kam([-1.72, 0.3, 1.08], [-2.3, 0.6, 0.9], 50, akhir=[-1.85, 0.4, 1.02]), 3.8)
shot("s06", kam([-2.0, -0.25, 1.5], "RAKA.mata", 30), 4.6, eks=[E(0.4, "curiga"), E(2.6, "takut")])
# ── d15 (20,0): 23.47 listrik mati, Tok Tok Tok, gue diem ──
shot("s07", kam([1.9, -1.9, 2.1], [-1.6, 0.6, 1.0], 18), 3.4)
shot("s08", kam([0.55, 0.65, 1.4], [1.6, 2.75, 1.1], 28, akhir=[0.75, 0.95, 1.38]), 4.2,
     aksi=[A("hadap", 0.3, ke=[1.6, 2.75], durasi=0.6)],
     sfx=[{"t": 1.3, "file": SFX + "ketuk_pelan.mp3", "db": -2}, {"t": 2.67, "file": SFX + "ketuk_pelan_2.mp3", "db": -2},
          {"t": 3.77, "file": SFX + "ketuk_pelan.mp3", "db": -2}])
shot("s09", kam([-0.95, 0.73, 1.5], "RAKA.mata", 35), 3.2, eks=[E(0.0, "takut")],
     sfx=[{"t": 0.3, "file": SFX + "napas_tahan.wav", "db": -10}])
# ── d16 (30,9): kursi berhenti, sepi ──
shot("s10", kam([-1.0, 0.55, 0.8], KURSI + [0.55], 32, akhir=[-1.15, 0.72, 0.78]), 3.8,
     sfx=[{"t": 0.2, "file": SFX + "kursi.mp3", "db": -10}])
shot("s11", kam([1.2, -1.6, 1.6], [-1.6, 0.6, 1.0], 22, akhir=[0.95, -1.3, 1.55]), 4.2)
# ── d17 (38,9): suara dari arah kursi, suara gue sendiri ──
shot("s12", kam([-1.6, 1.0, 1.5], "RAKA.mata", 30), 4.4,
     aksi=[A("toleh", 0.6, ke=KURSI, durasi=0.8)], eks=[E(0.5, "takut")])
shot("s13", kam([-1.3, 0.55, 1.3], KURSI + [0.7], 30, akhir=[-1.55, 0.95, 1.2]), 5.7)
# ── d18 (49,1): "Rak, makasih ya udah pulang. Sekarang gantian." ──
shot("s14", kam([-1.25, 0.85, 1.1], KURSI + [0.7], 35, akhir=[-1.35, 0.97, 1.05]), 5.5,
     aksi=[A("hadap", 1.0, ke=KURSI, durasi=0.5)])
# ── d19 (54,4): senter HP, kursinya kosong ──
shot("s15", kam([-1.0, -0.2, 1.6], [-2.05, 1.6, 0.8], 24), 3.0,
     aksi=[A("telepon", 0.4, tangan="ka", durasi=0.5, tahan=2.6, tangan_di=[0.12, -0.46, 1.25], lewat_shot=True)],
     sfx=[{"t": 1.9, "file": SFX + "klik_senter.mp3", "db": -4}, {"t": 0.0, "file": SFX + "napas_panik.mp3", "db": -12}])
shot("s16", kam([-1.35, 0.72, 1.2], KURSI + [0.6], 28, akhir=[-1.45, 0.85, 1.15]), 3.0)
# ── d20 (60,4): kantong, kunci, gantungan: 1986, goresan 2026, R miring ──
shot("s17", kam([-1.0, 1.2, 1.4], [-1.5, 0.35, 1.15], 24), 3.6,
     aksi=[A("telepon", 0.1, tangan="ka", durasi=0.4, tahan=1.0, tangan_di=[0.2, -0.08, 0.92]),
           A("telepon", 2.0, tangan="ka", lihat=True, durasi=0.6, tahan=18.0, tangan_di=[0.12, -0.34, 1.22], lewat_shot=True)],
     eks=[E(0.0, "takut")])
shot("s18", kam(KUNCI_KAM[0][0], KUNCI_KAM[0][1], 45, goyang=0.05, fstop=11), 3.4)          # kamera kunci: dari posisi gantungan terukur
shot("s19", kam(KUNCI_KAM[1][0], KUNCI_KAM[1][1], 60, akhir=KUNCI_KAM[1][2], goyang=0.0, fstop=22), 5.8)
shot("s20", kam(KUNCI_KAM[2][0], KUNCI_KAM[2][1], 60, akhir=KUNCI_KAM[2][2], goyang=0.0, fstop=22), 7.6)
shot("s21", kam([-1.0, 0.8, 1.15], "RAKA.mata", 34, akhir=[-1.08, 0.74, 1.18]), 3.8, eks=[E(0.0, "takut")])
shot("s22", kam([-2.45, 1.9, 1.3], "RAKA", 26), 4.2)                           # sudut pandang kursi
# ── d21 (88,9): mundur ke pintu, gagang tidak bisa diputar ──
shot("s23", kam([0.2, -1.2, 1.6], "RAKA", 22, lacak="RAKA", redam=0.2), 3.4,
     aksi=[A("jalan", 0.0, ke=[1.2, 1.3], kecepatan=1.8), A("jalan", 1.95, ke=PINTU_DEPAN, kecepatan=1.8)])
shot("s24", kam([2.4, 2.25, 1.25], [1.85, 2.6, 1.05], 26), 2.8,
     aksi=[A("hadap", 0.15, ke=[1.75, 2.75], durasi=0.25),
           A("telepon", 0.2, tangan="ka", durasi=0.35, tahan=12.0, tangan_di=[0.13, -0.5, 1.02], lewat_shot=True)],
     sfx=[{"t": 0.6, "file": SFX + "gagang_pintu.mp3", "db": -4}, {"t": 1.7, "file": SFX + "gagang_pintu.mp3", "db": -5}])
# ── d22 (94,6): kursi bergerak lagi di belakangnya, sandaran di punggung ──
shot("s25", kam([1.12, 2.55, 1.45], [1.75, 1.8, 1.05], 18), 5.6, eks=[E(0.0, "takut")],
     sfx=[{"t": 2.5, "file": SFX + "kursi.mp3", "db": -6}, {"t": 4.7, "file": SFX + "kursi.mp3", "db": -7}])
shot("s26", kam([1.12, 2.6, 1.6], [1.75, 1.85, 1.15], 15, akhir=[1.18, 2.58, 1.58]), 5.8, eks=[E(0.0, "takut")],
     sfx=[{"t": 0.9, "file": SFX + "kursi.mp3", "db": -6}, {"t": 3.1, "file": SFX + "kursi.mp3", "db": -7},
          {"t": 2.0, "file": SFX + "jantung.mp3", "db": -10}, {"t": 1.0, "file": SFX + "petir.mp3", "db": -9}])

# narasi: waktu mulai mutlak
DIALOG = [("d14", 0.3), ("d15", 20.0), ("d16", 30.9), ("d17", 38.9), ("d18", 49.1), ("d19", 54.4),
          ("d20", 60.4), ("d21", 88.9), ("d22", 95.2)]
DUR = {"d14": 18.99, "d15": 10.03, "d16": 7.24, "d17": 9.40, "d18": 4.6, "d19": 5.33, "d20": 27.72, "d21": 4.75, "d22": 9.87}


def pasang_dialog():
    mulai, t = {}, 0.0
    for s in S:
        s["durasi"] = round(s["durasi"] * 24) / 24
        mulai[s["id"]] = t
        t += s["durasi"]
    for did, t0 in DIALOG:
        t1 = t0 + DUR[did]
        sh = [s for s in S if mulai[s["id"]] <= t1][-1]
        if mulai[sh["id"]] + sh["durasi"] < t1 + 0.35:
            raise SystemExit(f"{did} melewati akhir {sh['id']}")
        sh.setdefault("dialog", []).append({"id": did, "tokoh": "NARATOR", "teks": naskah[did], "t": round(t0 - mulai[sh["id"]], 3)})
    return mulai, t


mulai, total = pasang_dialog()

lama = json.load(open(os.path.join(os.path.dirname(__file__), "..", "adegan.json")))
raka = [t for t in lama["tokoh"] if t["id"] == "RAKA"][0]
raka.update({"posisi": MEJA, "hadap": [-2.75, 0.45], "pose": "berdiri", "ekspresi": "datar",
             "gaya": [{"t": 0, "durasi": 0.1, "sendi": {}}]})

adegan = {
    "judul": "Kamar 7 - Part 2", "format": "9:16", "bahasa": "id", "fps": 24, "mulut_maju": 2,
    "set": lama["set"],
    "tokoh": [raka, {"id": "NARATOR", "nama": "Narator", "narator": True, "warna_sub": "#FFFFFF"}],
    "benda": [], "shot": S,
    "musik": {"file": "kerja/musik/backsound.mp3"},
    "kamar7": {
        "gantungan_tekstur": "gantungan_kayu_p2.png",
        "gantungan_mendatar": True,
        "fill": [{"dari": "s07", "watt": 4.0, "warna": [0.85, 0.9, 1.0]}, {"dari": "s15", "watt": 4.0, "warna": [1.0, 0.9, 0.78]},
                 {"dari": "s23", "watt": 4.0, "warna": [0.85, 0.9, 1.0]}],
        "lampu_ekstra": [{"nama": "isi_kursi_akhir", "pos": [1.1, 1.1, 2.3], "ke": [1.75, 1.76, 0.7], "watt": 60,
                          "warna": [0.62, 0.74, 1.0], "ukuran": 0.8, "jendela": [[["s25", 0.0], ["s26", 5.75]]]},
                         {"nama": "isi_gantungan", "pos": [_G[0] - _N[0] * 0.35 + 0.1, _G[1] - _N[1] * 0.35, _G[2] + 0.25], "ke": _G,
                          "watt": 1.5, "warna": [1.0, 0.85, 0.65], "ukuran": 0.3, "jendela": [[["s18", 0.0], ["s20", 7.55]]]},
                         {"nama": "isi_gagang", "pos": [2.3, 1.9, 1.8], "ke": [1.85, 2.65, 1.0], "watt": 12,
                          "warna": [0.7, 0.8, 1.0], "ukuran": 0.6, "jendela": [[["s24", 0.0], ["s24", 2.75]]]}],
        "jam": "23:46",
        "lilin_padam": True,
        "lampu_ruang": {"kedip": [["s03", 0.45], ["s03", 0.95]], "padam": ["s07", 2.6]},
        "lentera": {"nyala": ["s04", 0.55], "kecil": [["s05", 0.4], ["s06", 0.5]], "mati": ["s06", 0.6]},
        "petir": [["s02", 1.95], ["s14", 4.9], ["s25", 2.4], ["s26", 1.0]],
        "tampil": {
            "hp": [[["s15", 0.4], ["s17", 0.0]]],
            "kunci": [[["s17", 2.1], ["s22", 4.2]]],
        },
        "senter": [[["s15", 1.95], ["s17", 3.4]], [["s21", 0.0], ["s22", 4.2]]],  # mati di close-up kunci: lampu terlalu dekat = bintik
        "gagang": [[["s24", 0.55], ["s24", 2.75]]],
        "pindah_kursi": {"pada": ["s24", 1.4], "ke": KURSI_AKHIR, "rot": 0},
        "goyang": [
            {"dari": ["s01", 0.0], "sampai": ["s10", 2.8], "amp": 3, "periode": 1.9, "naik": 0.1, "turun": 0.08},
            {"dari": ["s25", 2.3], "sampai": ["s26", 5.75], "amp": 4, "periode": 2.1, "naik": 1.2, "turun": 0.05},
        ],
        "label_part": {"teks": "Part 2", "detik": 2.0},
    },
}
out = os.path.join(os.path.dirname(__file__), "..", "adegan_p2.json")
json.dump(adegan, open(out, "w"), ensure_ascii=False, indent=1)
print("->", out, len(S), "shot", f"{total:.2f} dtk")
