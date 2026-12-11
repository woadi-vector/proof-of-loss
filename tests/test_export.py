"""Claim workbook on the synthetic claim, with a few hand-collected listings."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from pol.claim_io import load_claim
from pol.evidence import load_documents, load_photo_report
from pol.export import DOCUMENT_COLUMNS, INVENTORY_COLUMNS, build_rows, load_comps, write_csv, write_xlsx
from pol.support import claim_support

ROOT = Path(__file__).parent.parent
FIX = Path(__file__).parent / "fixtures" / "synthetic_flood_claim"
AS_OF = date(2026, 11, 15)


def comps_file(tmp_path, line_id):
    p = tmp_path / "comps.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["line", "source", "url", "price", "currency", "region", "title", "retrieved"])
        w.writerow([line_id, "Store A", "https://example.com/a", "1,000", "CAD", "CA", "x", "2026-11-15"])
        w.writerow([line_id, "Store B", "https://example.com/b", "1100", "cad", "ca", "x", "2026-11-15"])
        w.writerow([line_id, "Store C", "https://example.com/c", "900", "USD", "US", "x", "2026-11-15"])
    return p


def build(tmp_path):
    e = json.loads((FIX / "expected.json").read_text(encoding="utf-8"))
    claim = load_claim(FIX / "lines.csv", stated_total=e["statedTotalCad"], as_of=AS_OF)
    reg = load_photo_report(FIX / "photo_report.csv")
    load_documents(FIX / "documents.csv", register=reg)
    support = claim_support([il.line for il in claim.lines], reg)
    first = claim.lines[0].line.line_id
    comps = load_comps(comps_file(tmp_path, first))
    return e, claim, build_rows(claim, reg, support, comps, as_of=AS_OF), first


def test_rows_follow_the_layout(tmp_path):
    e, claim, wb, first = build(tmp_path)
    assert len(wb.inventory) == 94 and all(len(r) == len(INVENTORY_COLUMNS) for r in wb.inventory)
    assert len(wb.documents) == 13 + 58 and all(len(r) == len(DOCUMENT_COLUMNS) for r in wb.documents)
    row = wb.inventory[0]
    assert row[9] == 1050.0, "the USD listing is set aside; the two CAD listings average 1,050"
    assert "https://example.com/a" in row[11] and "https://example.com/b" in row[11]
    assert row[10] == round(row[7] - 1050.0, 2)
    assert "another currency set aside" in row[16]
    missing_qty = next(r for r in wb.inventory if r[0] == str(e["missingQtyLine"]))
    assert "no quantity given" in missing_qty[16]
    gift = next(r for r in wb.inventory if r[16].endswith("gift"))
    assert gift[15] == "partial"


def test_summary_carries_the_gap(tmp_path):
    _, _, wb, _ = build(tmp_path)
    s = dict((r[0], r[1]) for r in wb.summary)
    assert s["Claimed, sum of lines"] == 73650.0
    assert s["Claimed, stated total"] == 73213.0
    assert s["Difference (lines minus stated)"] == 437.0
    assert s["Lines priced from listings"] == 1


def test_xlsx_and_csv_written(tmp_path):
    _, _, wb, _ = build(tmp_path)
    x = write_xlsx(wb, tmp_path / "out" / "claim_workbook.xlsx")
    paths = write_csv(wb, tmp_path / "out")
    book = load_workbook(x)
    assert book.sheetnames == ["Summary", "Inventory", "Documents"]
    inv = book["Inventory"]
    assert [c.value for c in inv[1]] == INVENTORY_COLUMNS
    assert inv.max_row == 96, "header, 94 lines, totals row"
    assert inv.cell(96, 9).value == "=SUM(I2:I95)"
    assert inv.cell(2, 16).fill.fgColor.rgb.endswith(("C6EFCE", "FFEB9C", "FFC7CE"))
    with open(paths[0], newline="", encoding="utf-8") as f:
        assert len(list(csv.reader(f))) == 95


def test_command_runs_end_to_end(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_claim_workbook.py"),
                        str(FIX / "lines.csv"), "--photos", str(FIX / "photo_report.csv"),
                        "--docs", str(FIX / "documents.csv"), "--stated", "73213", "--out", str(out)],
                       capture_output=True, text=True, check=True)
    assert "off by CAD 437.00" in r.stdout and (out / "claim_workbook.xlsx").exists()


def test_review_keeps_only_listings_marked_use(tmp_path):
    from pol.export import load_review
    comps = tmp_path / "comps.csv"
    comps.write_text("line,source,url,price,currency,region\n1,A,https://a,100,CAD,CA\n1,B,https://b,900,CAD,CA\n"
                     "2,C,https://c,50,CAD,CA\n", encoding="utf-8")
    rev = tmp_path / "review.csv"
    rev.write_text("line,url,use,reason\n1,https://a,yes,same model\n1,https://b,no,wrong size\n", encoding="utf-8")
    got = load_comps(comps, load_review(rev))
    assert [c.url for c in got["1"]] == ["https://a"] and "2" not in got, "unreviewed listings stay out"


def test_sales_tax_is_added_as_its_own_columns(tmp_path):
    e = json.loads((FIX / "expected.json").read_text(encoding="utf-8"))
    claim = load_claim(FIX / "lines.csv", stated_total=e["statedTotalCad"], as_of=AS_OF)
    reg = load_photo_report(FIX / "photo_report.csv")
    load_documents(FIX / "documents.csv", register=reg)
    support = claim_support([il.line for il in claim.lines], reg)
    comps = load_comps(comps_file(tmp_path, claim.lines[0].line.line_id))
    wb = build_rows(claim, reg, support, comps, as_of=AS_OF, tax_rate=0.13, tax_label="HST")
    cols = wb.inventory_columns()
    assert cols[-2:] == ["HST on replacement, each", "Replacement cost each with HST"]
    row = wb.inventory[0]
    assert len(row) == len(cols)
    assert row[9] == 1050.0, "the listing average itself stays before tax"
    assert row[-2] == 136.5 and row[-1] == 1186.5
    assert wb.inventory[1][-1] == "", "no listings, no taxed figure"
    s = dict((r[0], r[1]) for r in wb.summary)
    assert s["Replacement cost with HST (13%), priced lines only"] == 1186.5
    path = write_xlsx(wb, tmp_path / "taxed.xlsx")
    ws = load_workbook(path)["Inventory"]
    assert ws.cell(1, len(cols)).value == "Replacement cost each with HST"


def test_readable_layout_puts_the_summary_first(tmp_path):
    from pol.readable import write_readable_xlsx
    _, claim, wb, first = build(tmp_path)
    path = write_readable_xlsx(wb, tmp_path / "readable.xlsx", "Contents claim", "Tester")
    book = load_workbook(path)
    assert book.sheetnames == ["Summary", "Claim", "Price sources", "Evidence", "Line notes"]
    cl = book["Claim"]
    n = len(claim.lines)
    assert cl.cell(n + 2, 2).value == "Total", "header, one row per line, then the total"
    assert cl.cell(n + 2, 4).value == f"=SUM(D2:D{n + 1})"
    assert cl.cell(n + 2, 6).value == f"=SUM(F2:F{n + 1})", "replacement line totals are summed too"
    assert cl.cell(1, 6).value.startswith("Replacement total, qty x each")
    assert cl.cell(2, 5).value == 1050.0 and cl.cell(2, 6).value == "=IF(ISNUMBER(E2),C2*E2,E2)"
    assert cl.cell(2, 7).value == "2 store listings"
    blanks = [cl.cell(r, 5).value for r in range(2, n + 2) if not isinstance(cl.cell(r, 5).value, (int, float))]
    assert all(v in ("Receipt on file", "Not priced yet") for v in blanks), "no silent gaps"
    ps = book["Price sources"]
    assert {ps.cell(r, 5).hyperlink.target for r in (2, 3)} == {"https://example.com/a", "https://example.com/b"}
    assert all(ps.cell(r, 5).value.startswith("View at ") for r in (2, 3)), "links name their store"
    sm = book["Summary"]
    assert sm["B2"].value == "Contents claim" and sm["B3"].value.startswith("For the insurance adjuster")
    for ws in book.worksheets:
        assert ws.page_setup.orientation == "landscape" and ws.page_setup.fitToWidth == 1
        assert "&P" in ws.oddFooter.right.text, f"{ws.title} has no page numbers"
        if ws.title != "Summary":
            assert ws.print_title_rows in ("1:1", "$1:$1"), f"{ws.title} does not repeat its header"
    sizes = {c.font.sz for ws in book.worksheets for row in ws.iter_rows() for c in row if c.value is not None}
    assert sizes <= {16, 10, 9}, f"three font sizes only, found {sorted(sizes)}"
