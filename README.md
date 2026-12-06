# agent-receipt

Tanda terima kerja agen AI yang bisa diverifikasi pihak ketiga, tanpa
percaya omongan agennya.

## Masalahnya

Kerja agen AI susah dibuktikan. Hasil bisa basi dan dipakai ulang, bisa
diklaim selesai tanpa bukti, dan catatan kerjanya bisa diubah diam-diam
setelahnya. Kalo kamu mendelegasikan tugas ke agen, manusia, atau tim,
kamu butuh tanda terima yang mengikat apa yang diminta, apa yang
dihasilkan, dan buktinya, dalam urutan yang tidak bisa diutak-atik.

## Cara kerjanya

Setiap tugas menghasilkan satu receipt JSON berisi:

- hash brief persis seperti dikirim, dan hash hasil persis seperti diterima
- marker kesegaran unik per tugas, marker dobel ketahuan di audit
- daftar bukti berupa link, file yang ikut di-hash isinya, atau catatan
- identitas agen, status, dan waktu
- hash receipt sebelumnya, jadi receipt membentuk rantai yang putus kalo
  ada yang diubah, dihapus, atau ditukar urutannya
- tanda tangan HMAC-SHA256 dengan kunci pemilik, dari environment
  `AGENT_RECEIPT_KEY`, tidak pernah ditulis ke receipt atau repo

Audit memeriksa seluruh rantai dan menunjuk persis masalahnya: isi
berubah, rantai putus, sequence melompat, marker dobel, waktu mundur,
bukti hilang, atau kunci salah.

## Pakai

```bash
export AGENT_RECEIPT_KEY="kunci-rahasia-kamu"
python3 agent_receipt.py init
python3 agent_receipt.py add --agent agen-1 --task riset-harga \
  --marker RISET-4821 --brief @brief.txt --result @hasil.txt \
  --evidence-link https://example.com/sumber
python3 agent_receipt.py audit
python3 agent_receipt.py export --format markdown --out laporan.md
python3 agent_receipt.py verify examples/receipt-contoh.json
```

Sebagai library:

```python
import agent_receipt as ar

receipt = ar.create_receipt(
    agent_id="agen-1", task_id="riset-harga", marker="RISET-4821",
    brief="...", result="...",
    evidence=[ar.make_evidence("link", "https://example.com/sumber")],
    previous=None, key="kunci-rahasia")
print(ar.verify_receipt(receipt, key="kunci-rahasia"))  # [] berarti sah
print(ar.audit_chain([receipt], key="kunci-rahasia")["ok"])
```

Ada juga demo halaman statis di `demo/index.html`: tempel receipt,
browser menghitung ulang hashnya tanpa server.

Skema lengkap dan batas jujurnya ada di [docs/SCHEMA.md](docs/SCHEMA.md).
Contoh receipt dan rantai fiktif berlabel contoh ada di `examples/`.

## Ini bukan yang pertama, dan bedanya

Konsep receipt agen sudah ada yang mengerjakan dari arah lain, misalnya
protokol otorisasi tool-call dan compliance yang memakai tanda tangan
Ed25519, Merkle transparency log, dan kredensial W3C. Proyek ini lahir
dari masalah yang lebih sempit dan sehari-hari: membuktikan kerja
delegasi. Bedanya:

- fokus ke ikatan brief, marker kesegaran, hasil, dan bukti, bukan
  otorisasi sebelum aksi atau kepatuhan regulasi
- marker kesegaran sebagai warga kelas satu, hasil basi yang dipakai
  ulang terdeteksi sebagai marker dobel
- stdlib Python murni tanpa dependensi, satu file, bisa diaudit siapa pun
- HMAC sederhana dengan kunci pemilik, bukan infrastruktur kunci publik
- verifikator browser statis dan dokumentasi bahasa Indonesia

## Batas

Receipt membuktikan isi tidak berubah dan urutannya utuh, bukan
membuktikan hasil kerjanya benar. Bukti tetap harus bisa dicek manusia.
Siapa pun yang memegang kunci HMAC bisa membuat receipt, jadi kunci
dipegang pemilik atau pemberi tugas, bukan agennya.

## English summary

agent-receipt is a zero-dependency Python library and CLI that issues
verifiable receipts for delegated AI agent work. Each receipt binds the
hash of the brief, a unique freshness marker, the hash of the result,
and a list of evidence, chained by hash to the previous receipt and
signed with HMAC-SHA256. An audit command pinpoints tampering, missing
receipts, reordering, duplicate markers, and missing evidence. A static
browser demo re-verifies a pasted receipt with no server.

Lisensi MIT.
