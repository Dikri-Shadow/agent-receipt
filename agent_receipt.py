#!/usr/bin/env python3
"""agent-receipt: tanda terima kerja agen AI yang bisa diverifikasi.

Setiap tugas agen menghasilkan receipt yang mengikat hash brief, marker
kesegaran unik, hash hasil, dan daftar bukti, lalu dirantai dengan hash
receipt sebelumnya. Pihak ketiga bisa memeriksa receipt dan rantainya
tanpa percaya omongan agennya.

Stdlib murni, tanpa dependensi. Kunci HMAC diambil dari environment
AGENT_RECEIPT_KEY dan tidak pernah ditulis ke receipt atau repo.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

VERSION = "0.1.0"
SCHEMA_VERSION = "1"
GENESIS_HASH = "0" * 64
KEY_ENV = "AGENT_RECEIPT_KEY"
STATUSES = ("success", "partial", "failed", "refused")


def canonical(obj) -> str:
    """JSON kanonik: kunci urut, tanpa spasi, utf-8. Stabil antar bahasa."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _payload(receipt: dict) -> dict:
    return {k: v for k, v in receipt.items() if k not in ("receipt_hash", "signature")}


def compute_receipt_hash(receipt: dict) -> str:
    return hash_text(canonical(_payload(receipt)))


def sign(receipt_hash: str, key: str) -> str:
    return hmac.new(key.encode("utf-8"), receipt_hash.encode("utf-8"),
                    hashlib.sha256).hexdigest()


def make_evidence(kind: str, value: str, file_path=None) -> dict:
    """Bukti berupa link, file, atau catatan. File ikut di-hash isinya."""
    if kind not in ("link", "file", "note"):
        raise ValueError(f"jenis bukti tidak dikenal: {kind}")
    ev = {"type": kind, "value": value}
    if kind == "file":
        ev["sha256"] = hash_file(file_path or value)
    return ev


def create_receipt(*, agent_id, task_id, marker, brief, result,
                   evidence=None, status="success", previous=None,
                   key=None, created_at=None, receipt_id=None) -> dict:
    """Buat receipt baru. previous adalah receipt terakhir di rantai."""
    if status not in STATUSES:
        raise ValueError(f"status tidak dikenal: {status}")
    if not marker or not str(marker).strip():
        raise ValueError("marker kesegaran wajib ada")
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "receipt_id": receipt_id or str(uuid.uuid4()),
        "sequence": (previous["sequence"] + 1) if previous else 1,
        "agent_id": agent_id,
        "task_id": task_id,
        "marker": marker,
        "brief_hash": hash_text(brief),
        "result_hash": hash_text(result),
        "evidence": list(evidence or []),
        "status": status,
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "previous_hash": previous["receipt_hash"] if previous else GENESIS_HASH,
    }
    receipt["receipt_hash"] = compute_receipt_hash(receipt)
    receipt["signature"] = sign(receipt["receipt_hash"], key) if key else None
    return receipt


def verify_receipt(receipt: dict, key=None) -> list:
    """Periksa satu receipt. Kembalikan daftar masalah, kosong berarti sah."""
    issues = []
    required = ("schema_version", "receipt_id", "sequence", "agent_id",
                "task_id", "marker", "brief_hash", "result_hash", "evidence",
                "status", "created_at", "previous_hash", "receipt_hash")
    for field in required:
        if field not in receipt:
            issues.append(f"field hilang: {field}")
    if issues:
        return issues
    if receipt["schema_version"] != SCHEMA_VERSION:
        issues.append(f"versi skema tidak didukung: {receipt['schema_version']}")
    if receipt["status"] not in STATUSES:
        issues.append(f"status tidak dikenal: {receipt['status']}")
    if not str(receipt["marker"]).strip():
        issues.append("marker kosong")
    for field in ("brief_hash", "result_hash", "previous_hash", "receipt_hash"):
        v = receipt[field]
        if not (isinstance(v, str) and len(v) == 64
                and all(c in "0123456789abcdef" for c in v)):
            issues.append(f"{field} bukan hash sha256 yang sah")
    if compute_receipt_hash(receipt) != receipt["receipt_hash"]:
        issues.append("receipt_hash tidak cocok, isi receipt sudah berubah")
    if receipt["status"] == "success" and not receipt["evidence"]:
        issues.append("status success tapi tidak ada bukti")
    for i, ev in enumerate(receipt["evidence"]):
        if ev.get("type") not in ("link", "file", "note") or not ev.get("value"):
            issues.append(f"bukti ke-{i + 1} tidak sah")
        if ev.get("type") == "file" and not ev.get("sha256"):
            issues.append(f"bukti file ke-{i + 1} tanpa hash isi")
    if key is not None:
        expected = sign(receipt["receipt_hash"], key)
        if not receipt.get("signature"):
            issues.append("receipt tidak ditandatangani")
        elif not hmac.compare_digest(expected, receipt["signature"]):
            issues.append("tanda tangan tidak cocok, kunci salah atau receipt palsu")
    return issues


def audit_chain(receipts: list, key=None) -> dict:
    """Audit satu rantai receipt. Tunjuk persis di mana putus atau berubah."""
    problems = []
    seen_markers = {}
    prev = None
    for idx, receipt in enumerate(receipts):
        label = f"receipt ke-{idx + 1} ({receipt.get('receipt_id', '?')})"
        for issue in verify_receipt(receipt, key=key):
            problems.append(f"{label}: {issue}")
        marker = receipt.get("marker")
        if marker in seen_markers:
            problems.append(
                f"{label}: marker dobel {marker!r}, "
                f"sudah dipakai receipt ke-{seen_markers[marker] + 1}, "
                "hasil lama mungkin dipakai ulang")
        else:
            seen_markers[marker] = idx
        if prev is None:
            if receipt.get("previous_hash") != GENESIS_HASH:
                problems.append(f"{label}: receipt pertama harus menunjuk hash genesis")
            if receipt.get("sequence") != 1:
                problems.append(f"{label}: sequence pertama harus 1")
        else:
            if receipt.get("previous_hash") != prev.get("receipt_hash"):
                problems.append(
                    f"{label}: rantai putus, previous_hash tidak menunjuk "
                    f"receipt ke-{idx}, ada receipt hilang atau urutan diubah")
            if receipt.get("sequence") != prev.get("sequence", 0) + 1:
                problems.append(
                    f"{label}: sequence melompat dari {prev.get('sequence')} "
                    f"ke {receipt.get('sequence')}, ada receipt hilang")
            if receipt.get("created_at", "") < prev.get("created_at", ""):
                problems.append(f"{label}: waktu mundur dari receipt sebelumnya")
        prev = receipt
    return {
        "ok": not problems,
        "total": len(receipts),
        "problems": problems,
        "head_hash": receipts[-1]["receipt_hash"] if receipts else GENESIS_HASH,
        "markers": sorted(seen_markers),
    }


def export_markdown(receipts: list, audit: dict) -> str:
    lines = [
        "# Laporan Audit Receipt Kerja Agen",
        "",
        f"- Total receipt: {audit['total']}",
        f"- Status rantai: {'SAH' if audit['ok'] else 'BERMASALAH'}",
        f"- Hash kepala rantai: `{audit['head_hash']}`",
        "",
        "| # | Waktu | Agen | Tugas | Marker | Status | Bukti | Hash |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in receipts:
        lines.append(
            f"| {r['sequence']} | {r['created_at']} | {r['agent_id']} | "
            f"{r['task_id']} | {r['marker']} | {r['status']} | "
            f"{len(r['evidence'])} | `{r['receipt_hash'][:12]}...` |")
    if audit["problems"]:
        lines += ["", "## Masalah", ""]
        lines += [f"- {p}" for p in audit["problems"]]
    lines.append("")
    return "\n".join(lines)


# ---------- penyimpanan rantai ----------

def chain_path(store) -> Path:
    return Path(store) / "chain.json"


def load_chain(store) -> list:
    p = chain_path(store)
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def save_chain(store, receipts) -> None:
    p = chain_path(store)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(receipts, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(p)


def get_key(args) -> str | None:
    return getattr(args, "key", None) or os.environ.get(KEY_ENV)


# ---------- cli ----------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-receipt",
        description="Tanda terima kerja agen AI yang bisa diverifikasi.")
    parser.add_argument("--version", action="version",
                        version=f"agent-receipt {VERSION}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="siapkan folder penyimpanan rantai")
    p.add_argument("--store", default=".agent-receipt")

    p = sub.add_parser("add", help="buat receipt baru dan sambung ke rantai")
    p.add_argument("--store", default=".agent-receipt")
    p.add_argument("--agent", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--marker", required=True, help="marker kesegaran unik tugas ini")
    p.add_argument("--brief", required=True, help="teks brief, atau @file")
    p.add_argument("--result", required=True, help="teks hasil, atau @file")
    p.add_argument("--status", default="success", choices=STATUSES)
    p.add_argument("--evidence-link", action="append", default=[])
    p.add_argument("--evidence-file", action="append", default=[])
    p.add_argument("--evidence-note", action="append", default=[])

    p = sub.add_parser("verify", help="verifikasi satu file receipt json")
    p.add_argument("file")

    p = sub.add_parser("audit", help="audit seluruh rantai")
    p.add_argument("--store", default=".agent-receipt")

    p = sub.add_parser("export", help="ekspor laporan audit")
    p.add_argument("--store", default=".agent-receipt")
    p.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p.add_argument("--out", default=None)

    args = parser.parse_args(argv)
    key = get_key(args)

    def read_maybe_file(value):
        if value.startswith("@"):
            return Path(value[1:]).read_text(encoding="utf-8")
        return value

    if args.cmd == "init":
        Path(args.store).mkdir(parents=True, exist_ok=True)
        if not chain_path(args.store).exists():
            save_chain(args.store, [])
        print(f"rantai siap di {args.store}")
        if not key:
            print(f"peringatan: {KEY_ENV} belum diset, receipt tidak akan ditandatangani")
        return 0

    if args.cmd == "add":
        receipts = load_chain(args.store)
        if any(r["marker"] == args.marker for r in receipts):
            print(f"marker {args.marker!r} sudah dipakai, pakai marker baru",
                  file=sys.stderr)
            return 2
        evidence = ([make_evidence("link", v) for v in args.evidence_link]
                    + [make_evidence("file", v) for v in args.evidence_file]
                    + [make_evidence("note", v) for v in args.evidence_note])
        receipt = create_receipt(
            agent_id=args.agent, task_id=args.task, marker=args.marker,
            brief=read_maybe_file(args.brief),
            result=read_maybe_file(args.result),
            evidence=evidence, status=args.status,
            previous=receipts[-1] if receipts else None, key=key)
        receipts.append(receipt)
        save_chain(args.store, receipts)
        print(json.dumps(receipt, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "verify":
        receipt = json.loads(Path(args.file).read_text(encoding="utf-8"))
        issues = verify_receipt(receipt, key=key)
        if issues:
            print("TIDAK SAH:")
            for issue in issues:
                print(f"- {issue}")
            return 1
        print("SAH: receipt utuh" + (" dan tanda tangan cocok" if key else
                                     " (tanpa cek tanda tangan, kunci tidak diset)"))
        return 0

    if args.cmd == "audit":
        receipts = load_chain(args.store)
        audit = audit_chain(receipts, key=key)
        print(f"total receipt: {audit['total']}")
        print(f"hash kepala rantai: {audit['head_hash']}")
        if audit["ok"]:
            print("SAH: rantai utuh, tidak ada yang berubah, hilang, atau dobel")
            return 0
        print("BERMASALAH:")
        for problem in audit["problems"]:
            print(f"- {problem}")
        return 1

    if args.cmd == "export":
        receipts = load_chain(args.store)
        audit = audit_chain(receipts, key=key)
        if args.format == "json":
            text = json.dumps({"audit": audit, "receipts": receipts},
                              indent=2, ensure_ascii=False)
        else:
            text = export_markdown(receipts, audit)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"laporan ditulis ke {args.out}")
        else:
            print(text)
        return 0 if audit["ok"] else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
