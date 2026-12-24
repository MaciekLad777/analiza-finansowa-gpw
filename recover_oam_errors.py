"""Recover independently CRC-verified members of three historical KNF packages."""
import hashlib
import io
import json
import sqlite3
import struct
import zipfile
import zlib
from contextlib import closing

from common import ROOT, connect, fetch
from financial import parse_oam, store_result, unpack
from pdf_extract import extract_package_content

TRUNCATED = {
    "OAM:9CC074DF58E4C946C12585DF001F280E",
    "OAM:6488F9D7867049D3C12588AA002183CA",
}
BAD_ATTACHMENT = "OAM:6D65F8E1E5536426C125899F006D0480"


def deflate_prefix(data):
    decoder = zlib.decompressobj(-15)
    parts = []
    consumed = 0
    for offset in range(0, len(data), 4096):
        chunk = data[offset:offset + 4096]
        try:
            parts.append(decoder.decompress(chunk))
        except zlib.error:
            break
        consumed = offset + len(chunk) - len(decoder.unused_data)
        if decoder.eof:
            break
    return b"".join(parts), consumed, decoder.eof


def local_members(data):
    """Read sequential deflate members with signed 32-bit data descriptors.

    A damaged enclosing stream may expose complete nested members. Only their
    own matching CRC and both sizes constitute authorization for extraction.
    """
    offset = 0
    while data[offset:offset + 4] == b"PK\x03\x04":
        if len(data) < offset + 30:
            break
        _, _, flags, method, _, _, _, _, _, name_len, extra_len = struct.unpack_from("<4s5H3I2H", data, offset)
        start = offset + 30 + name_len + extra_len
        if method != 8 or not flags & 8 or flags & 1 or start > len(data):
            break
        name = data[offset + 30:offset + 30 + name_len].decode("utf-8" if flags & 2048 else "cp437").replace("\\", "/")
        payload, consumed, complete = deflate_prefix(data[start:])
        descriptor = start + consumed
        if not complete or data[descriptor:descriptor + 4] != b"PK\x07\x08" or len(data) < descriptor + 16:
            yield name, payload, False
            break
        crc, compressed, expanded = struct.unpack_from("<3I", data, descriptor + 4)
        verified = (crc, compressed, expanded) == (zlib.crc32(payload), consumed, len(payload))
        yield name, payload, verified
        if not verified:
            break
        offset = descriptor + 16


def archive(entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as z:
        for name, payload in entries:
            z.writestr(name, payload)
    return result.getvalue()


def recover(filing, content):
    verified = []
    omitted = []
    if filing["id"] in TRUNCATED:
        inner_name, prefix = next((name, data) for name, data, _ in local_members(content) if name.lower().endswith(".rap"))
        for name, payload, valid in local_members(prefix):
            if valid:
                # The nested gzip wrapper, if present, must also verify.
                unpack(payload)
                verified.append((name, payload))
            else:
                omitted.append(name)
        warning = "Uszkodzony pakiet KNF: odzyskano wyłącznie kompletne elementy z potwierdzonym CRC; dalsza część pakietu niedostępna."
    else:
        with zipfile.ZipFile(io.BytesIO(content)) as outer:
            inner_name = next(n for n in outer.namelist() if n.lower().endswith(".rap"))
            with zipfile.ZipFile(io.BytesIO(unpack(outer.read(inner_name)))) as inner:
                for name in inner.namelist():
                    payload = inner.read(name)
                    try:
                        unpack(payload)
                    except (OSError, EOFError, zlib.error):
                        if not name.startswith("Attachment/"):
                            raise
                        omitted.append(name)
                    else:
                        verified.append((name, payload))
        warning = "Uszkodzony załącznik KNF: pominięto plik z błędem CRC gzip; zachowano niezależnie zweryfikowane formularze i załączniki."
    reconstructed = archive([(inner_name, archive(verified))])
    facts, ix, meta, currency, multiplier, pdfs = parse_oam(filing, reconstructed)
    if not any(row[13] is not None for row in facts) and not any(row[11] is not None for row in ix):
        raise ValueError("Nie odzyskano wiarygodnych danych liczbowych")
    pdf_rows = extract_package_content(filing, reconstructed) if pdfs else []
    # Hash the original server response, not the reconstructed in-memory container.
    digest = hashlib.sha256(content).hexdigest()
    result = (filing, "ok", warning, digest, facts, ix, meta, currency, multiplier, pdfs,
              (pdf_rows, None, "partial_source") if pdfs else None)
    evidence = {"id": filing["id"], "original_sha256": digest, "original_bytes": len(content),
                "verified_members": [name for name, _ in verified], "omitted_members": omitted,
                "warning": warning, "facts": len(facts), "xbrl": len(ix), "pdf_rows": len(pdf_rows),
                "period_end": meta.get("period_end"), "scope": meta.get("scope")}
    return result, evidence


def main():
    evidence = []
    with closing(connect()) as db:
        db.row_factory = sqlite3.Row
        for filing_id in sorted(TRUNCATED | {BAD_ATTACHMENT}):
            filing = dict(db.execute("SELECT * FROM filings WHERE id=?", (filing_id,)).fetchone())
            result, proof = recover(filing, fetch(filing["package_url"], timeout=(10, 120)).content)
            with db:
                store_result(db, result)
            evidence.append(proof)
            print(json.dumps(proof, ensure_ascii=False), flush=True)
    (ROOT / "docs/koncowa-walidacja/oam-odzysk.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
