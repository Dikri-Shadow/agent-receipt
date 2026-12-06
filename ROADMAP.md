# Roadmap

## Berikutnya

- Penjangkaran hash kepala rantai ke tempat publik, biar waktu dan
  urutan bisa dibuktikan ke pihak yang tidak memegang kunci.
- Tanda tangan kunci publik opsional, biar verifikasi tanda tangan bisa
  dilakukan siapa pun tanpa berbagi rahasia.
- Paket pip dan perintah `agent-receipt` sebagai console script.
- Impor receipt dari format log agen lain, dan ekspor ke format audit
  yang umum.
- Verifikator browser untuk audit rantai penuh, bukan satu receipt.
- Contoh integrasi: hook setelah tugas agen selesai, dan laporan audit
  otomatis di CI.

## Prinsip yang tidak berubah

- Nol dependensi untuk inti library.
- Kunci tidak pernah masuk repo atau receipt.
- Dokumentasi jujur soal batas: receipt membuktikan keutuhan dan
  urutan, bukan kebenaran hasil.
