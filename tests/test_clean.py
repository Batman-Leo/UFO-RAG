from __future__ import annotations

from etl.clean import (
    clean_cable_text,
    detect_doc_type,
    extract_cable_metadata,
    is_mostly_boilerplate,
)


SAMPLE_CABLE = """
MRN: 01 MOSCOW 13169
Date/DTG: Oct 30, 2001 / 300000Z Oct 01
From: AMEMBASSY MOSCOW
Subject: UFOS OVER GEORGIA: STRANGE ENCOUNTERS OF AN MFA KIND
TAGS: PREL, MARR, KCFE

PAGE 01 MOSCOW 13169 01 OF 02 301754Z
ACTION 10-00
INFO LOG-00 NP-00 AID-00 CIAE-00 /018W

82F8 3017542/38
P 3017412 OCT 01
FM AMEMBASSY MOSCOW
TO SECSTATE WASHDC PRIORITY 1142

1. SUMMARY: DEPUTY FOREIGN MINISTER MAMEDOV TOLD AMBASSADOR
THAT NO RUSSIAN PLANES FLEW OVER THE KODORI GORGE.
"""


class TestClean:
    def test_detect_cable(self):
        assert detect_doc_type(SAMPLE_CABLE) == "cable"
        assert detect_doc_type("Mr. Packard\nSUBJECT: Thoughts on aliens") == "memo"

    def test_extract_metadata(self):
        meta = extract_cable_metadata(SAMPLE_CABLE)
        assert "UFOS OVER GEORGIA" in meta["subject"]
        assert meta["from"] == "AMEMBASSY MOSCOW"
        assert "PREL" in meta["tags"]

    def test_strip_boilerplate(self):
        cleaned = clean_cable_text(SAMPLE_CABLE)
        assert "ACTION 10-00" not in cleaned
        assert "82F8 3017542/38" not in cleaned
        assert "FM AMEMBASSY MOSCOW" not in cleaned
        assert "SUMMARY" in cleaned
        assert "Subject:" not in cleaned  # metadata line removed from body

    def test_strip_declass_cover(self):
        raw = (
            "E.O. 12958: DECL: 10/29/21\n"
            "Declassified in Full / Release in Full John Powers\n"
            "Pagel of 5\n"
            "1. SUMMARY: UFO reports discussed."
        )
        cleaned = clean_cable_text(raw)
        assert "Declassified" not in cleaned
        assert "Pagel" not in cleaned
        assert "SUMMARY" in cleaned

    def test_detect_glued_cable(self):
        raw = "PAGE01 PORTM00199\nFMAMEMBASSYPORTMORESBY\n1. EMBASSY RECEIVED INQUIRY"
        assert detect_doc_type(raw) == "cable"
        cleaned = clean_cable_text(raw)
        assert "PAGE01" not in cleaned
        assert "FMAMEMBASSY" not in cleaned
        assert "EMBASSY RECEIVED" in cleaned
