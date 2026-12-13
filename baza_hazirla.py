#!/usr/bin/env python3
"""
akt-baza-v3.json (məs. 155 MB) faylını sıxıb kiçik hissələrə bölür ki:
  1) GitHub Pages-ə brauzerdən rahat yüklənsin (hər hissə ~0.5 - 2 MB);
  2) iPhone və Android telefonlarda RAM aşımı olmadan sürətlə oflayn yaddaşa yazılsın.

İstifadə:
  Bu faylı akt-baza-v3.json ilə eyni qovluğa qoyun və işə salın:
    python baza_hazirla.py
"""

import gzip
import hashlib
import json
import os
import re
import shutil
from datetime import datetime

INPUT_FILE = "akt-baza-v3.json"
OUT_DIR = "data"
# Hər hissənin açılmış maksimum ölçüsü (bayt) — telefonda RAM təhlükəsizliyi üçün ~5 MB
MAX_UNCOMPRESSED_CHUNK_BYTES = 5 * 1024 * 1024


def compact_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    s = raw_html
    s = re.sub(r">\s+<", "><", s)
    s = re.sub(r"<p[^>]*>(?:\s|&nbsp;|&#160;|<br\s*/?>)*</p>", "", s, flags=re.I)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def compact_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    return re.sub(r"\s+", " ", raw_text).strip()


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"XƏTA: '{INPUT_FILE}' faylı bu qovluqda tapılmadı.")
        print("Bu skripti akt-baza-v3.json faylının yanında işə salın.")
        return

    orig_size = os.path.getsize(INPUT_FILE)
    print(f"Oxunur: {INPUT_FILE} ({orig_size / (1024 * 1024):.1f} MB)...")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        payload = json.load(f)

    docs = payload if isinstance(payload, list) else payload.get("documents", [])
    if not docs:
        print("XƏTA: JSON faylında 'documents' siyahısı tapılmadı.")
        return

    if os.path.exists(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR, exist_ok=True)

    chunks_meta = []
    current_batch = []
    current_bytes = 0
    total_gz_bytes = 0
    total_raw_bytes = 0

    def flush_batch():
        nonlocal current_batch, current_bytes, total_gz_bytes, total_raw_bytes
        if not current_batch:
            return
        idx = len(chunks_meta) + 1
        fname = f"chunk-{idx:03d}.json.gz"
        fpath = os.path.join(OUT_DIR, fname)

        raw_bytes = json.dumps(current_batch, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        gz_bytes = gzip.compress(raw_bytes, compresslevel=9)

        with open(fpath, "wb") as out_f:
            out_f.write(gz_bytes)

        total_raw_bytes += len(raw_bytes)
        total_gz_bytes += len(gz_bytes)

        chunks_meta.append({
            "file": f"data/{fname}",
            "count": len(current_batch),
            "gzBytes": len(gz_bytes),
            "rawBytes": len(raw_bytes),
            "sha256": hashlib.sha256(gz_bytes).hexdigest()[:16],
        })
        print(
            f"  [{idx:02d}] {fname}: {len(current_batch)} sənəd | "
            f"açılmış: {len(raw_bytes)/(1024*1024):.2f} MB -> sıxılmış: {len(gz_bytes)/(1024*1024):.2f} MB"
        )
        current_batch = []
        current_bytes = 0

    for doc in docs:
        if not isinstance(doc, dict):
            continue
        cleaned = dict(doc)
        if "html" in cleaned:
            cleaned["html"] = compact_html(cleaned.get("html") or "")
        if "text" in cleaned:
            cleaned["text"] = compact_text(cleaned.get("text") or "")

        est_size = len(json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

        if current_batch and (current_bytes + est_size > MAX_UNCOMPRESSED_CHUNK_BYTES):
            flush_batch()

        current_batch.append(cleaned)
        current_bytes += est_size

        if current_bytes >= MAX_UNCOMPRESSED_CHUNK_BYTES:
            flush_batch()

    flush_batch()

    version_hash = hashlib.sha256(
        "|".join(c["sha256"] for c in chunks_meta).encode("utf-8")
    ).hexdigest()[:16]

    manifest = {
        "schemaVersion": 4,
        "version": version_hash,
        "generatedAt": datetime.now().isoformat(),
        "totalDocs": len(docs),
        "totalGzBytes": total_gz_bytes,
        "chunks": chunks_meta,
    }

    manifest_path = os.path.join(OUT_DIR, "baza-manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)

    max_chunk_mb = max((c["gzBytes"] for c in chunks_meta), default=0) / (1024 * 1024)
    print("\n" + "=" * 64)
    print("HAZIRDIR!")
    print(f"  Əvvəlki ölçü : {orig_size / (1024 * 1024):.1f} MB ({INPUT_FILE})")
    print(f"  Yeni cəmi    : {total_gz_bytes / (1024 * 1024):.1f} MB ({len(chunks_meta)} hissə, data/ qovluğunda)")
    print(f"  Ən böyük hissə: {max_chunk_mb:.2f} MB (GitHub 25 MB limitindən xeyli aşağı)")
    print("  Növbəti addım: GitHub-a 'akt-baza-v3.json' ƏVƏZİNƏ yalnız 'data' qovluğunu yükləyin.")
    print("=" * 64)


if __name__ == "__main__":
    main()
