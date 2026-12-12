import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_receipt as ar

KEY = "kunci-contoh-untuk-tes"


def buat(marker="TES-0001", previous=None, **kw):
    args = dict(agent_id="agen-contoh", task_id="tugas-contoh", marker=marker,
                brief="brief contoh", result="hasil contoh",
                evidence=[ar.make_evidence("link", "https://example.com/bukti")],
                previous=previous, key=KEY,
                created_at=kw.pop("created_at", "2026-12-07T00:00:00+00:00"))
    args.update(kw)
    return ar.create_receipt(**args)


def rantai(n=3):
    receipts, prev = [], None
    for i in range(n):
        r = buat(marker=f"TES-{i:04d}", previous=prev,
                 created_at=f"2026-12-07T0{i}:00:00+00:00")
        receipts.append(r)
        prev = r
    return receipts


class TestReceiptSah(unittest.TestCase):
    def test_receipt_sah_lolos(self):
        self.assertEqual(ar.verify_receipt(buat(), key=KEY), [])

    def test_hash_brief_dan_hasil_terikat(self):
        r = buat()
        self.assertEqual(r["brief_hash"], ar.hash_text("brief contoh"))
        self.assertEqual(r["result_hash"], ar.hash_text("hasil contoh"))

    def test_rantai_sah_lolos_audit(self):
        audit = ar.audit_chain(rantai(4), key=KEY)
        self.assertTrue(audit["ok"], audit["problems"])
        self.assertEqual(audit["total"], 4)

    def test_rantai_kosong_sah(self):
        self.assertTrue(ar.audit_chain([])["ok"])


class TestPerubahan(unittest.TestCase):
    def test_isi_diubah_ketahuan(self):
        r = buat()
        r["result_hash"] = ar.hash_text("hasil palsu")
        issues = ar.verify_receipt(r, key=KEY)
        self.assertTrue(any("berubah" in i for i in issues))

    def test_status_diubah_ketahuan(self):
        r = buat(status="failed", evidence=[])
        r["status"] = "success"
        self.assertTrue(ar.verify_receipt(r, key=KEY))

    def test_kunci_salah_ketahuan(self):
        issues = ar.verify_receipt(buat(), key="kunci-lain")
        self.assertTrue(any("tanda tangan" in i for i in issues))

    def test_tanpa_tanda_tangan_ketahuan_saat_kunci_dicek(self):
        r = buat(key=None)
        self.assertTrue(any("tidak ditandatangani" in i
                            for i in ar.verify_receipt(r, key=KEY)))

    def test_field_hilang_ketahuan(self):
        r = buat()
        del r["marker"]
        self.assertTrue(any("field hilang" in i for i in ar.verify_receipt(r)))


class TestRantai(unittest.TestCase):
    def test_rantai_putus_receipt_hilang(self):
        receipts = rantai(4)
        del receipts[1]
        audit = ar.audit_chain(receipts, key=KEY)
        self.assertFalse(audit["ok"])
        self.assertTrue(any("putus" in p or "melompat" in p
                            for p in audit["problems"]))

    def test_urutan_diubah_ketahuan(self):
        receipts = rantai(3)
        receipts[1], receipts[2] = receipts[2], receipts[1]
        self.assertFalse(ar.audit_chain(receipts, key=KEY)["ok"])

    def test_marker_dobel_ketahuan(self):
        receipts = rantai(2)
        receipts.append(buat(marker="TES-0000", previous=receipts[-1],
                             created_at="2026-12-07T05:00:00+00:00"))
        audit = ar.audit_chain(receipts, key=KEY)
        self.assertTrue(any("marker dobel" in p for p in audit["problems"]))

    def test_waktu_mundur_ketahuan(self):
        receipts = rantai(2)
        receipts.append(buat(marker="TES-9999", previous=receipts[-1],
                             created_at="2026-12-06T00:00:00+00:00"))
        audit = ar.audit_chain(receipts, key=KEY)
        self.assertTrue(any("waktu mundur" in p for p in audit["problems"]))

    def test_receipt_pertama_harus_genesis(self):
        receipts = rantai(2)[1:]
        self.assertFalse(ar.audit_chain(receipts, key=KEY)["ok"])


class TestBukti(unittest.TestCase):
    def test_success_tanpa_bukti_ditolak(self):
        r = buat(evidence=[])
        self.assertTrue(any("tidak ada bukti" in i
                            for i in ar.verify_receipt(r, key=KEY)))

    def test_failed_tanpa_bukti_boleh(self):
        r = buat(status="failed", evidence=[])
        self.assertEqual(ar.verify_receipt(r, key=KEY), [])

    def test_bukti_file_di_hash(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write("isi bukti contoh")
            path = f.name
        try:
            ev = ar.make_evidence("file", path)
            self.assertEqual(ev["sha256"], ar.hash_file(path))
        finally:
            os.unlink(path)

    def test_jenis_bukti_asing_ditolak(self):
        with self.assertRaises(ValueError):
            ar.make_evidence("telepati", "x")


class TestEksporDanCli(unittest.TestCase):
    def test_ekspor_markdown(self):
        receipts = rantai(2)
        md = ar.export_markdown(receipts, ar.audit_chain(receipts, key=KEY))
        self.assertIn("SAH", md)
        self.assertIn("TES-0000", md)

    def test_ekspor_markdown_bermasalah(self):
        receipts = rantai(2)
        receipts[0]["marker"] = "DIUBAH"
        md = ar.export_markdown(receipts, ar.audit_chain(receipts, key=KEY))
        self.assertIn("BERMASALAH", md)

    def test_cli_alur_penuh(self):
        with tempfile.TemporaryDirectory() as store:
            env_key = os.environ.get(ar.KEY_ENV)
            os.environ[ar.KEY_ENV] = KEY
            try:
                self.assertEqual(ar.main(["init", "--store", store]), 0)
                self.assertEqual(ar.main([
                    "add", "--store", store, "--agent", "agen-contoh",
                    "--task", "tugas-1", "--marker", "CLI-0001",
                    "--brief", "brief contoh", "--result", "hasil contoh",
                    "--evidence-link", "https://example.com/bukti"]), 0)
                # marker dobel ditolak cli
                self.assertEqual(ar.main([
                    "add", "--store", store, "--agent", "agen-contoh",
                    "--task", "tugas-2", "--marker", "CLI-0001",
                    "--brief", "b", "--result", "r",
                    "--evidence-note", "contoh"]), 2)
                self.assertEqual(ar.main(["audit", "--store", store]), 0)
                out = str(Path(store) / "laporan.md")
                self.assertEqual(ar.main([
                    "export", "--store", store, "--format", "markdown",
                    "--out", out]), 0)
                self.assertIn("CLI-0001", Path(out).read_text())
                # ubah rantai diam-diam, audit harus gagal
                receipts = ar.load_chain(store)
                receipts[0]["result_hash"] = ar.hash_text("palsu")
                ar.save_chain(store, receipts)
                self.assertEqual(ar.main(["audit", "--store", store]), 1)
            finally:
                if env_key is None:
                    os.environ.pop(ar.KEY_ENV, None)
                else:
                    os.environ[ar.KEY_ENV] = env_key

    def test_cli_verify_satu_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "receipt.json"
            path.write_text(json.dumps(buat()))
            os.environ[ar.KEY_ENV] = KEY
            try:
                self.assertEqual(ar.main(["verify", str(path)]), 0)
                rusak = copy.deepcopy(buat())
                rusak["marker"] = "LAIN"
                path.write_text(json.dumps(rusak))
                self.assertEqual(ar.main(["verify", str(path)]), 1)
            finally:
                os.environ.pop(ar.KEY_ENV, None)


class TestContohCeritaBasi(unittest.TestCase):
    def test_contoh_basi_jalan_dan_mendeteksi(self):
        import subprocess
        root = Path(__file__).resolve().parent.parent
        hasil = subprocess.run(
            [sys.executable, str(root / "examples" / "cerita-basi.py")],
            capture_output=True, text=True, cwd=root)
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertIn("marker dobel 'HARGA-SENIN-01'", hasil.stdout)
        self.assertIn("audit ok = True", hasil.stdout)
        self.assertIn("isi receipt sudah berubah", hasil.stdout)


class TestRantaiNyata(unittest.TestCase):
    def test_rantai_nyata_20261212_audit_sah(self):
        root = Path(__file__).resolve().parent.parent
        chain = json.loads(
            (root / "examples" / "rantai-nyata-2026-12-12.json")
            .read_text(encoding="utf-8"))
        audit = ar.audit_chain(chain, key="kunci-demo-bukan-rahasia")
        self.assertTrue(audit["ok"], audit["problems"])
        self.assertEqual(audit["total"], 2)


if __name__ == "__main__":
    unittest.main()
