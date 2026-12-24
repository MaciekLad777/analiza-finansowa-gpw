"""Regression tests for the incremental update and source failure propagation."""
import sqlite3
import struct
import unittest
import zlib
from unittest.mock import patch
from types import SimpleNamespace

import discovery
import prices
from recover_oam_errors import local_members


class IncrementalUpdateTests(unittest.TestCase):
    def test_partial_oam_recovery_checks_member_crc_and_sizes(self):
        name = b"E-forms/report.zip"
        payload = b"verified financial form"
        compressor = zlib.compressobj(wbits=-15)
        compressed = compressor.compress(payload) + compressor.flush()
        header = struct.pack("<4s5H3I2H", b"PK\x03\x04", 20, 8, 8, 0, 0, 0, 0, 0, len(name), 0)
        descriptor = b"PK\x07\x08" + struct.pack("<3I", zlib.crc32(payload), len(compressed), len(payload))
        valid = header + name + compressed + descriptor
        self.assertEqual(list(local_members(valid)), [(name.decode(), payload, True)])
        invalid = valid[:-12] + struct.pack("<3I", 0, len(compressed), len(payload))
        self.assertEqual(list(local_members(invalid)), [(name.decode(), payload, False)])
        self.assertFalse(list(local_members(valid[:-5]))[0][2])

    def test_quote_replay_is_idempotent_and_official_source_has_priority(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("""CREATE TABLE quotes(isin,date,open,high,low,close,volume,
                source,currency,quality,PRIMARY KEY(isin,date))""")
            official = ("test", "2026-12-22", 10, 12, 9, 11, 100, "GPW_XLS", "PLN", "complete")
            prices.save_prices(db, [official, official])
            archive = (*official[:5], 3, *official[6:7], "GPW_ARCH", None, "complete")
            prices.save_prices(db, [archive])
            self.assertEqual(db.execute("SELECT * FROM quotes").fetchall(), [official])

    def test_publication_replay_does_not_duplicate_catalogue_entry(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("""CREATE TABLE filings(id PRIMARY KEY,isin,source,publication_date,
                report_type,title,url,package_url)""")
            row = ("GPW:1", "test", "GPW", "2026-12-22", "Q", "test", "url", None)
            db.executemany(discovery.INSERT, [row, row])
            self.assertEqual(db.execute("SELECT * FROM filings").fetchall(), [row])

    def test_network_failure_stops_strict_quote_update(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE companies(isin)")
            with patch.object(prices, "init_db"), patch.object(prices, "connect", return_value=db), \
                    patch.object(prices, "fetch", side_effect=RuntimeError("network failure")):
                with self.assertRaisesRegex(RuntimeError, "network failure"):
                    prices.refresh_daily(days=7, strict=True)

    def test_entire_week_without_session_files_is_a_failed_update(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE companies(isin)")
            with patch.object(prices, "init_db"), patch.object(prices, "connect", return_value=db), \
                    patch.object(prices, "fetch", return_value=SimpleNamespace(content=b"<html/>")):
                with self.assertRaisesRegex(RuntimeError, "Nie pobrano żadnej sesji"):
                    prices.refresh_daily(days=7, strict=True)

    def test_network_failure_stops_strict_oam_discovery_and_is_logged(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE discovery(query PRIMARY KEY,next_page,status,error,checked_at,found)")
            with patch.object(discovery, "init_filing_catalog"), patch.object(discovery, "issuer_names", return_value={}), \
                    patch.object(discovery, "connect", return_value=db), \
                    patch.object(discovery, "oam_search_page", side_effect=RuntimeError("network failure")):
                with self.assertRaisesRegex(RuntimeError, "network failure"):
                    discovery.discover_oam(terms=("QSr",), since="2026-12-01", strict=True)
            self.assertEqual(db.execute("SELECT status,error FROM discovery").fetchone(), ("error", "network failure"))


if __name__ == "__main__":
    unittest.main()
