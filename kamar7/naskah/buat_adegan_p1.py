#!/usr/bin/env python3
"""Tulis adegan_p1.json: Kamar 7 Part 1 (d01-d13), blocking penuh Raka di kamar kos.

Denah (meter, lantai z=0, dinding +-2,75):
  pintu (1,6 ; 2,75) dinding belakang · lemari x -0,96..0,76 y 1,62..2,74 · ranjang x 0,73..2,77 y -1,65..-0,15 (kepala di dinding kanan)
  kursi goyang (-2,05 ; 1,6) menghadap ranjang · meja + lentera + tempat lilin di bawah jendela kiri (x -2,6..-1,95, y -0,1..0,8)
Semua kamera manual supaya tidak masuk ke perabot Poly Haven yang dipasang pasca_kamar7.py.
"""
import json, os

PINTU = [1.6, 2.15]
TENGAH = [0.85, 0.85]
JENDELA = [-1.2, 0.8]
MEJA = [-1.5, 0.3]
DEPAN_RANJANG = [1.6, 0.4]
DUDUK_RANJANG = [1.6, -0.08]
LEMARI = [-0.1, 1.15]
DEKAT_KURSI = [-1.25, 0.95]
KURSI = [-2.05, 1.6]


def kam(pos, target, lensa, akhir=None, lacak=None, redam=None, goyang=0.4):
    k = {"jenis": "manual", "posisi": pos, "target": target, "lensa": lensa, "goyang": goyang, "bebas_halangan": False}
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


def N(did, teks, t=None, jeda=None):
    d = {"id": did, "tokoh": "NARATOR", "teks": teks}
    if t is not None:
        d["t"] = t
    if jeda is not None:
        d["jeda"] = jeda
    return d


naskah = dict(json.load(open(os.path.join(os.path.dirname(__file__), "potongan.json"))))
S = []

def shot(sid, kamera, durasi=None, dialog=None, aksi=None, eks=None, sfx=None, transisi=None):
    s = {"id": sid, "kamera": kamera}
    if durasi:
        s["durasi"] = durasi
    if dialog:
        s["dialog"] = dialog
    if aksi:
        s["aksi"] = aksi
    if eks:
        s["ekspresi"] = eks
    if sfx:
        s["sfx"] = sfx
    if transisi:
        s["transisi"] = transisi
    S.append(s)

# ── d01: hook kursi bergerak sendiri, kamar lebar, Raka masuk ──
shot("s01", kam([-1.0, 0.55, 0.8], KURSI + [0.55], 32, akhir=[-1.2, 0.78, 0.76]), 3.0,
     sfx=[{"t": 0.4, "file": "aset/sfx/kursi.mp3", "db": -9}])
shot("s02", kam([2.35, -2.35, 2.5], [0.3, 1.6, 0.8], 16, akhir=[2.2, -2.2, 2.35]), 3.0)
shot("s03", kam([0.35, -0.55, 1.3], "RAKA", 26, lacak="RAKA"),
     dialog=[N("d01", naskah["d01"], t=-6.0)],
     aksi=[A("jalan", 0.0, ke=TENGAH, kecepatan=1.0), A("hadap", 1.7, ke=[0.4, -1.0], durasi=0.5)],
     eks=[E(0.0, "senyum")])
# ── d02: perkenalan, harga kamar, jendela, sinyal ──
shot("s04", kam([0.67, 0.12, 1.48], "RAKA.mata", 35), 2.3, eks=[E(0.0, "datar")])
shot("s05", kam([0.55, -0.45, 1.35], [0.85, 0.85, 1.25], 26), 3.3,
     aksi=[A("toleh", 0.3, ke=[-1.6, -1.4], durasi=0.5), A("toleh", 1.8, ke=[2.4, -0.6], durasi=0.6)])
shot("s06", kam([1.75, 0.55, 1.62], [-2.0, 0.9, 1.1], 20), 2.6,
     aksi=[A("berbalik", 0.0, ke=[-2.7, 1.0], durasi=0.7)])
shot("s07", kam([-0.3, -1.2, 1.45], "RAKA", 22, lacak="RAKA"), 2.0,
     aksi=[A("jalan", 0.0, ke=JENDELA)])
shot("s08", kam([-2.3, 0.25, 1.55], "RAKA.mata", 26), 2.0,
     aksi=[A("hadap", 0.0, ke=[-2.75, 1.1], durasi=0.4)])
shot("s09", kam([-0.6, 1.25, 1.7], [-1.75, 0.95, 1.3], 28),
     dialog=[N("d02", naskah["d02"], t=-12.2)],
     aksi=[A("telepon", 0.0, tangan="ka", lihat=True, durasi=0.4, tahan=1.9, tangan_di=[0.28, -0.5, 1.36])],
     eks=[E(0.6, "curiga")])
# ── d03: kursi goyang? paling lantainya miring ──
shot("s10", kam([-2.3, -0.3, 1.5], [-1.6, 1.15, 1.0], 22),
     dialog=[N("d03", naskah["d03"], jeda=0.6)],
     aksi=[A("toleh", 0.1, ke=KURSI, durasi=0.5), A("angkat_bahu", 2.0)],
     eks=[E(0.0, "curiga"), E(1.8, "senyum")],
     sfx=[{"t": 0.1, "file": "aset/sfx/kursi.mp3", "db": -12}])
# ── d04: ibu kos, kunci, gantungan kayu, hujan ──
shot("s11", kam([2.4, 2.1, 1.75], "RAKA", 20, lacak="RAKA"), 4.4,
     aksi=[A("jalan", 0.0, ke=DEPAN_RANJANG), A("duduk", 3.2, di=DUDUK_RANJANG, hadap=[1.6, 2.5], durasi=0.9)],
     eks=[E(0.0, "datar")], sfx=[{"t": 3.8, "file": "aset/sfx/kasur.mp3", "db": -10}])
shot("s12", kam([1.5, 1.15, 1.25], [1.65, -0.05, 1.08], 28), 3.0,
     aksi=[A("telepon", 0.3, tangan="ka", lihat=True, durasi=0.5, tahan=6.2, tangan_di=[0.12, -0.34, 1.22], lewat_shot=True)])
shot("s13", kam([1.67, 0.62, 1.16], [1.68, 0.32, 1.115], 55, akhir=[1.672, 0.55, 1.14]), 3.5)
shot("s14", kam([-1.2, 1.75, 1.55], [1.6, -0.08, 1.0], 22),
     dialog=[N("d04", naskah["d04"], t=-10.1)],
     aksi=[A("toleh", 1.3, ke=[-2.7, 1.2], durasi=0.7)],
     sfx=[{"t": 1.0, "file": "aset/sfx/angin_tipis.mp3", "db": -10}])
# ── d05: barang jadul, ranjang kayu item, ukiran ──
shot("s15", kam([2.45, -2.45, 2.6], [-0.3, 1.0, 0.8], 16, akhir=[2.3, -2.0, 2.6]), 2.4,
     aksi=[A("berdiri", 0.0, durasi=0.8, antisipasi=0.2), A("jalan", 0.9, ke=LEMARI)])
shot("s16", kam([1.6, 0.1, 1.25], [2.7, -0.9, 1.2], 32, akhir=[1.75, -0.1, 1.2]),
     dialog=[N("d05", naskah["d05"], t=-2.4)])
# ── d06: lemari terkunci ──
shot("s17", kam([0.95, 1.4, 1.5], [-0.1, 1.55, 1.15], 24),
     dialog=[N("d06", naskah["d06"])],
     aksi=[A("hadap", 0.0, ke=[-0.1, 2.5], durasi=0.4),
           A("telepon", 1.4, tangan="ka", durasi=0.4, tahan=1.6, tangan_di=[0.02, -0.45, 1.05]),
           A("angkat_bahu", 3.7)],
     eks=[E(2.6, "curiga")], sfx=[{"t": 1.8, "file": "aset/sfx/lemari_derit.mp3", "db": -8}])
# ── d07: tempat lilin cabang empat, lilin tinggal tiga ──
shot("s18", kam([-1.75, -0.3, 1.1], [-2.3, 0.08, 0.95], 40), 2.9,
     aksi=[A("jalan", 0.2, ke=MEJA), A("hadap", 2.45, ke=[-2.75, 0.3], durasi=0.4)])
shot("s19", kam([-2.35, -0.55, 1.45], "RAKA.mata", 28),
     dialog=[N("d07", naskah["d07"], t=-2.9)],
     aksi=[A("lihat", 0.2, arah="bawah")], eks=[E(0.6, "curiga")])
# ── d08: kursi goyang di pojok, menghadap ranjang ──
shot("s20", kam([-1.2, 1.6, 1.5], "RAKA.mata", 30), 2.6,
     aksi=[A("toleh", 0.3, ke=KURSI, durasi=0.6)])
shot("s21", kam([-2.5, 2.4, 1.25], [1.4, -0.7, 0.6], 24),
     dialog=[N("d08", naskah["d08"], t=-2.6)])
# ── d09: tiga aturan ──
shot("s22", kam([0.2, -2.3, 1.7], "RAKA", 20, lacak="RAKA"), 2.6,
     aksi=[A("jalan", 0.0, ke=DEPAN_RANJANG)])
shot("s23", kam([-1.85, 0.95, 1.05], [-2.3, 0.6, 0.92], 45, akhir=[-1.95, 0.85, 1.02]), 4.2,
     aksi=[A("duduk", 0.9, di=DUDUK_RANJANG, hadap=[1.6, 2.5], durasi=0.9)])
shot("s24", kam([-1.15, 0.75, 0.5], KURSI + [0.5], 30), 2.4)
shot("s25", kam([1.25, 0.75, 1.5], [1.6, 2.75, 1.1], 28, akhir=[1.4, 1.35, 1.4]),
     dialog=[N("d09", naskah["d09"], t=-9.2)])
# ── d10: seminggu pertama, ketukan, tikus ──
shot("s26", kam([-2.5, 2.4, 1.2], [1.5, 0.0, 0.85], 22, akhir=[-2.45, 2.3, 1.18]), 5.6,
     aksi=[A("telepon", 0.3, tangan="ka", lihat=True, durasi=0.5, tahan=4.4, tangan_di=[0.12, -0.34, 1.02])])
shot("s27", kam([0.55, 1.35, 1.35], [1.95, -0.35, 0.9], 24), 3.8,
     aksi=[A("toleh", 0.6, ke=[2.75, -0.6], durasi=0.4, kaget=True)], eks=[E(0.6, "kaget")],
     sfx=[{"t": 0.3, "file": "aset/sfx/ketuk_pelan.mp3", "db": -4}, {"t": 1.4, "file": "aset/sfx/ketuk_pelan_2.mp3", "db": -4}])
shot("s28", kam([1.6, 0.75, 1.1], "RAKA.mata", 32), 1.9,
     aksi=[A("angkat_bahu", 0.4)], eks=[E(0.3, "senyum")])
shot("s29", kam([0.35, -0.5, 1.15], [0.1, 0.0, 2.25], 30), 3.9,
     dialog=[N("d10", naskah["d10"], t=-11.3)],
     aksi=[A("berdiri", 0.6, durasi=0.8), A("jalan", 1.5, ke=DEKAT_KURSI)], eks=[E(0.4, "datar")])
# ── d11: hari kedelapan, nyapu kolong kursi ──
shot("s30", kam([-1.08, 2.35, 0.75], [-1.52, 1.2, 0.65], 16),
     dialog=[N("d11", naskah["d11"])],
     aksi=[A("hadap", 1.1, ke=KURSI, durasi=0.4)])
# ── d12: kartu mahasiswa ──
shot("s31", kam([-0.3, 0.3, 1.35], [-1.05, 0.88, 1.28], 28), 3.4,
     aksi=[A("hadap", 0.3, ke=[1.0, 0.95], durasi=0.6),
           A("telepon", 0.6, tangan="ka", lihat=True, durasi=0.5, tahan=24.7, tangan_di=[0.16, -0.30, 1.22], lewat_shot=True)],
     eks=[E(0.5, "curiga")])
shot("s32", kam([-0.5, 1.2, 1.4], "RAKA.mata", 40), 2.7, eks=[E(1.9, "kaget")])
shot("s33", kam([-1.04, 0.85, 1.34], [-0.878, 0.81, 1.165], 35, akhir=[-1.0, 0.84, 1.296]), 4.6)
shot("s34", kam([-0.936, 0.858, 1.259], [-0.862, 0.84, 1.18], 35), 3.4)
shot("s35", kam([-0.4, 1.3, 1.5], "RAKA.mata", 30, akhir=[-0.55, 1.22, 1.5]),
     dialog=[N("d12", naskah["d12"], t=-14.1)], eks=[E(0.0, "takut")],
     sfx=[{"t": 0.2, "file": "aset/sfx/jantung.mp3", "db": -10}])
# ── d13: bokap? umpetin di laci; kursi goyang lagi ──
shot("s36", kam([-0.35, 1.3, 1.45], "RAKA.mata", 28), 4.8, eks=[E(0.2, "senyum"), E(4.0, "takut")])
shot("s37", kam([-0.4, -0.6, 1.5], [-1.85, 0.45, 1.0], 24), 5.4,
     aksi=[A("jalan", 0.3, ke=MEJA), A("hadap", 2.0, ke=[-2.75, 0.3], durasi=0.4),
           A("telepon", 3.6, tangan="ka", durasi=0.5, tahan=0.8, tangan_di=[0.15, -0.42, 0.82])],
     sfx=[{"t": 4.0, "file": "aset/sfx/kertas_tarik.mp3", "db": -8}])
shot("s38", kam([-1.15, 2.5, 1.4], [-1.95, 1.2, 0.75], 18), 6.0,
     dialog=[N("d13", naskah["d13"], t=-10.2)],
     sfx=[{"t": 2.2, "file": "aset/sfx/kursi.mp3", "db": -8}, {"t": 4.0, "file": "aset/sfx/kursi.mp3", "db": -9}])

lama = json.load(open(os.path.join(os.path.dirname(__file__), "..", "adegan.json")))
raka = [t for t in lama["tokoh"] if t["id"] == "RAKA"][0]
raka.update({"posisi": PINTU, "hadap": [1.6, -2.0], "pose": "berdiri", "ekspresi": "datar",
             "gaya": [{"t": 0, "durasi": 0.1, "sendi": {}},
                      {"shot": "s30", "t": 1.5, "durasi": 0.6, "sendi": {"dada": {"bungkuk": 55}, "kepala": {"angguk": 30}}},
                      {"shot": "s31", "t": 0.0, "durasi": 0.5, "sendi": {}}]})

adegan = {
    "judul": "Kamar 7 - Part 1", "format": "9:16", "bahasa": "id", "fps": 24, "mulut_maju": 2,
    "set": lama["set"],
    "tokoh": [raka, {"id": "NARATOR", "nama": "Narator", "narator": True, "warna_sub": "#FFFFFF"}],
    "benda": [], "shot": S,
    "musik": {"file": "kerja/musik/backsound.mp3"},
    "kamar7": {
        "gantungan_tekstur": "gantungan_kayu_kabur.png",
        "tampil": {
            "hp": [[["s09", 0.0], ["s09", 2.3]], [["s26", 0.3], ["s26", 5.4]]],
            "kunci": [[["s12", 0.3], ["s14", 0.6]]],
            "kartu": [[["s31", 0.6], ["s37", 4.3]]],
        },
        "senter": [],
        "goyang": [
            {"dari": ["s01", 0.0], "sampai": ["s02", 3.0], "amp": 6, "periode": 1.7, "naik": 0.1},
            {"dari": ["s10", 0.0], "sampai": ["s10", 2.2], "amp": 3, "periode": 1.8},
            {"dari": ["s26", 0.5], "sampai": ["s26", 5.6], "amp": 4, "periode": 1.9},
            {"dari": ["s38", 2.0], "sampai": ["s38", 6.0], "amp": 5, "periode": 1.8, "naik": 1.5, "turun": 0.05},
        ],
    },
}
out = os.path.join(os.path.dirname(__file__), "..", "adegan_p1.json")
json.dump(adegan, open(out, "w"), ensure_ascii=False, indent=1)
print("->", out, len(S), "shot")
