# Changelog

## v0.1.0

Rilis pertama.

- Library Python stdlib murni: buat, tandatangani, verifikasi receipt,
  audit rantai.
- Receipt mengikat hash brief, marker kesegaran unik, hash hasil,
  daftar bukti link/file/catatan, status, waktu, dan hash receipt
  sebelumnya.
- Tanda tangan HMAC-SHA256, kunci dari environment `AGENT_RECEIPT_KEY`.
- CLI: `init`, `add`, `verify`, `audit`, `export` JSON dan Markdown.
- Audit mendeteksi isi berubah, rantai putus, sequence melompat,
  urutan ditukar, marker dobel, waktu mundur, bukti hilang, kunci salah.
- Demo verifikator browser statis tanpa server.
- Skema terdokumentasi, contoh receipt dan rantai fiktif, 22 tes,
  CI GitHub Actions.
