#!/usr/bin/env python3
"""Contoh semenit: hasil agen yang basi ketahuan audit.

Cerita fiktif berlabel contoh. Senin agen diminta cek harga dan
mengembalikan hasil segar. Selasa tugas yang sama diulang dengan
marker baru dari pemberi tugas, tapi agen mengembalikan hasil lama
dan memakai ulang marker Senin. Tanpa receipt, dua laporan itu
kelihatan sama-sama beres. Dengan receipt, audit menunjuk marker
dobelnya. Contoh ini juga menunjukkan isi receipt yang diubah
diam-diam sesudahnya ikut ketahuan.

Jalankan dari akar repo: python3 examples/cerita-basi.py
Kunci di bawah kunci demo, jangan dipakai buat kerja beneran.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_receipt as ar

KEY = "kunci-demo-bukan-rahasia"


def buat(marker, hasil, waktu, previous=None):
    return ar.create_receipt(
        agent_id="agen-riset", task_id="cek-harga", marker=marker,
        brief="cek harga hari ini, sertakan marker di laporan",
        result=hasil,
        evidence=[ar.make_evidence("note", "catatan contoh fiktif")],
        previous=previous, key=KEY, created_at=waktu)


def main():
    senin = buat("HARGA-SENIN-01", "harga senin: 100",
                 "2026-12-07T01:00:00+00:00")
    # Selasa: marker baru diterbitkan, tapi hasil lama dipakai ulang
    # lengkap dengan marker Senin. Inilah pola hasil basi/replay.
    selasa_basi = buat("HARGA-SENIN-01", "harga senin: 100",
                       "2026-12-08T01:00:00+00:00", previous=senin)

    audit = ar.audit_chain([senin, selasa_basi], key=KEY)
    print("1. hasil segar Senin, lalu hasil lama dipakai ulang Selasa:")
    for problem in audit["problems"]:
        print(f"   ketahuan: {problem}")
    assert not audit["ok"]

    # Jalan yang benar: marker Selasa yang baru, hasil yang baru.
    selasa = buat("HARGA-SELASA-02", "harga selasa: 105",
                  "2026-12-08T01:00:00+00:00", previous=senin)
    audit = ar.audit_chain([senin, selasa], key=KEY)
    print(f"2. marker baru + hasil baru: audit ok = {audit['ok']}")
    assert audit["ok"], audit["problems"]

    # Isi receipt diubah diam-diam sesudah diterima.
    diubah = copy.deepcopy(selasa)
    diubah["result_hash"] = ar.hash_text("harga selasa: 999")
    issues = ar.verify_receipt(diubah, key=KEY)
    print("3. hash hasil diubah diam-diam:")
    for issue in issues:
        print(f"   ketahuan: {issue}")
    assert issues

    print("selesai: marker itu nonce sekali pakai dari pemberi tugas, "
          "bukan pilihan agen. marker dobel = sinyal hasil lama "
          "dipakai ulang.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
