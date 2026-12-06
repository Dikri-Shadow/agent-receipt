# Skema Receipt v1

Satu receipt adalah satu objek JSON. Semua hash adalah SHA-256 heksadesimal
huruf kecil. JSON kanonik untuk hashing: kunci terurut, tanpa spasi,
UTF-8, sama seperti `json.dumps(obj, sort_keys=True, separators=(",", ":"))`.

| Field | Jenis | Arti |
|---|---|---|
| `schema_version` | string | Versi skema, saat ini `"1"` |
| `receipt_id` | string | UUID unik receipt |
| `sequence` | integer | Nomor urut dalam rantai, mulai 1 |
| `agent_id` | string | Identitas agen yang mengerjakan |
| `task_id` | string | Identitas tugas |
| `marker` | string | Marker kesegaran unik per tugas, tidak boleh dobel dalam satu rantai |
| `brief_hash` | string | SHA-256 teks brief persis seperti dikirim |
| `result_hash` | string | SHA-256 teks hasil persis seperti diterima |
| `evidence` | array | Daftar bukti, lihat di bawah |
| `status` | string | `success`, `partial`, `failed`, atau `refused` |
| `created_at` | string | Waktu ISO 8601 UTC |
| `previous_hash` | string | `receipt_hash` receipt sebelumnya, atau 64 nol untuk receipt pertama |
| `receipt_hash` | string | SHA-256 JSON kanonik semua field di atas |
| `signature` | string atau null | HMAC-SHA256 dari `receipt_hash` dengan kunci rahasia pemilik |

## Bukti

Tiap bukti: `{"type": "link" | "file" | "note", "value": "..."}`.
Bukti `file` wajib punya `sha256` isi file. Status `success` tanpa bukti
dianggap tidak sah.

## Aturan rantai

- Receipt pertama: `sequence` 1, `previous_hash` 64 nol.
- Receipt berikutnya: `sequence` naik tepat 1, `previous_hash` menunjuk
  `receipt_hash` sebelumnya, waktu tidak mundur.
- Marker tidak boleh muncul dua kali. Marker dobel adalah tanda hasil
  lama dipakai ulang untuk tugas baru.
- Mengubah field apa pun, menghapus receipt di tengah, atau menukar
  urutan akan memutus rantai dan terdeteksi audit.

## Batas yang jujur

- Receipt membuktikan isi tidak berubah sejak dibuat dan urutannya utuh.
  Receipt tidak membuktikan hasil kerjanya benar, itu tetap perlu bukti
  yang bisa dicek manusia.
- HMAC membuktikan receipt dibuat pemegang kunci. Siapa pun yang memegang
  kunci bisa membuat receipt, jadi kunci harus dijaga pemilik, bukan agen.
- Waktu berasal dari jam pembuat receipt. Untuk bukti waktu yang kuat,
  rilis berikutnya merencanakan penjangkaran hash kepala rantai ke tempat
  publik.
