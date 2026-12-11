"""The readable claim workbook: the same claim, laid out for a person reading it once.

The detailed layout (export.write_xlsx) puts every field and every flag on one
wide Inventory sheet. That suits an audit and tires everyone else. This layout
answers the reader's questions in order, one sheet each:

  * Summary: what is claimed, how much of it is backed, how to read the rest
  * Claim: one short row per item: amount, replacement price, proof status,
    what backs it, what is still needed
  * Price sources: every listing behind every replacement price, with a link
  * Evidence: every document and photo, and the items it supports
  * Line notes: the full notes per line, for an adjuster checking the work

Rules kept from export.py: no price without its listings (the Price sources
sheet lists them), totals are formulas, and nothing is dropped, only moved.
"""

from __future__ import annotations

from pathlib import Path

from .export import Workbook

FONT = "Arial"
INK = "1F2933"
MUTED = "616E7C"
RULE = "D9DEE4"
HEAD_FILL = "1F3A5F"
BAND = "F5F7FA"
STATUS_STYLE = {  # label, fill, text
    "supported": ("Supported", "DCEFE2", "1E6B3A"),
    "partial": ("Partly supported", "FCEFD2", "7A5200"),
    "unsupported": ("Not yet supported", "F9DEDC", "8A1C14"),
}
DOC_WORDS = {"order_confirmation": "order", "invoice": "invoice", "receipt": "receipt",
             "gift_letter": "gift letter", "statement": "statement", "appraisal": "appraisal"}


def _need(missing: list[str]) -> str:
    """The support module's 'missing' sentences, shortened to what to go and get."""
    out = []
    for m in missing:
        kind, _, what = m.partition(":")
        what = what.strip()
        if kind.strip() == "ownership":
            out.append("Ownership: photo or receipt" if what.startswith("a photo")
                       else "Ownership: receipt or gift letter")
        elif kind.strip() == "value":
            out.append("Price: giver's receipt or appraisal" if "giver" in what
                       else "Price: receipt or appraisal")
        else:
            out.append(m)
    return "\n".join(out)


def _backs(d: dict, doc_types: dict[str, str]) -> str:
    parts = []
    for ref in dict.fromkeys(d["ownership"] + d["value"]):
        if ref in doc_types:
            parts.append(f"{ref} {DOC_WORDS.get(doc_types[ref], doc_types[ref].replace('_', ' '))}")
    n = len(d["photos"])
    if n:
        parts.append(f"{n} photo" + ("s" if n != 1 else ""))
    return ", ".join(parts) if parts else "None yet"


def _price_basis(d: dict) -> str:
    n = len(d["sources"])
    if n:
        return f"{n} store listing" + ("s" if n != 1 else "")
    if d["value"]:
        return "Receipt on file"
    return "Not priced yet"


def write_readable_xlsx(wb: Workbook, path: Path, title: str = "Contents claim",
                        prepared_by: str = "") -> Path:
    from openpyxl import Workbook as XL
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    if not wb.details:
        raise ValueError("this workbook has no line details; build it with export.build_rows")
    facts = wb.facts or {}
    cur = facts.get("currency", "CAD")
    tax, tax_label = facts.get("tax_rate") or 0.0, facts.get("tax_label") or "tax"
    money = f'"{cur} "#,##0.00'
    plain = '#,##0.00'
    rule = Side(style="thin", color=RULE)

    def font(size=10, bold=False, color=INK, italic=False):
        return Font(name=FONT, size=size, bold=bold, color=color, italic=italic)

    def header_row(ws, row, labels, widths):
        for i, (lab, w) in enumerate(zip(labels, widths), 1):
            c = ws.cell(row, i, lab)
            c.font = font(10, True, "FFFFFF")
            c.fill = PatternFill("solid", fgColor=HEAD_FILL)
            c.alignment = Alignment(vertical="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.row_dimensions[row].height = 44

    def body(ws, first, last, ncols, wrap_cols=()):
        for r in range(first, last + 1):
            for col in range(1, ncols + 1):
                c = ws.cell(r, col)
                c.font = font()
                c.border = Border(bottom=rule)
                c.alignment = Alignment(vertical="top", wrap_text=col in wrap_cols)
                if (r - first) % 2 == 1:
                    c.fill = PatternFill("solid", fgColor=BAND)

    x = XL()
    doc_types = {e["ref"]: e["type"] for e in (wb.evidence or []) if e["kind"] == "document"}

    # ---- Claim -------------------------------------------------------------
    cl = x.active
    cl.title = "Claim"
    price_head = f"Replacement price each, with {tax_label}" if tax else "Replacement price each"
    price_head += f" ({cur})"
    labels = ["#", "Item", "Qty", f"Claimed ({cur})", price_head, "Priced from", "Proof", "What backs it",
              "Still needed"]
    widths = [6, 44, 6, 14, 18, 17, 18, 24, 30]
    header_row(cl, 1, labels, widths)
    for i, d in enumerate(wb.details, 2):
        rc = d["replacement_each"]
        price = round(rc * (1 + tax), 2) if rc is not None else None
        st = STATUS_STYLE.get(d["status"], (d["status"], "FFFFFF", INK))
        item = d["item"] + (f" ({d['brand']})" if d["brand"] and d["brand"].lower() not in d["item"].lower() else "")
        row = [int(d["line"]) if str(d["line"]).isdigit() else d["line"], item, d["qty"],
               d["claimed_total"] if d["claimed_total"] != "" else None, price, _price_basis(d), st[0],
               _backs(d, doc_types), _need(d["missing"]) if d["status"] != "supported" else ""]
        for col, v in enumerate(row, 1):
            cl.cell(i, col, v)
    last = len(wb.details) + 1
    body(cl, 2, last, len(labels), wrap_cols=(2, 8, 9))
    for r in range(2, last + 1):
        for col in (4, 5):
            cl.cell(r, col).number_format = plain
        cl.cell(r, 6).alignment = Alignment(horizontal="left", vertical="top", indent=1)
        cl.cell(r, 3).alignment = Alignment(horizontal="center", vertical="top")
        st = next((v for v in STATUS_STYLE.values() if v[0] == cl.cell(r, 7).value), None)
        if st:
            cl.cell(r, 7).fill = PatternFill("solid", fgColor=st[1])
            cl.cell(r, 7).font = font(10, True, st[2])
    tot = last + 1
    cl.cell(tot, 2, "Total claimed").font = font(11, True)
    cl.cell(tot, 4, f"=SUM(D2:D{last})")
    cl.cell(tot, 4).number_format = money
    cl.cell(tot, 4).font = font(11, True)
    for col in range(1, len(labels) + 1):
        cl.cell(tot, col).border = Border(top=Side(style="medium", color=INK))
    cl.freeze_panes = "C2"
    cl.auto_filter.ref = f"A1:{get_column_letter(len(labels))}{last}"
    cl.sheet_view.showGridLines = False
    cl.page_setup.orientation = "landscape"
    cl.page_setup.fitToWidth = 1
    cl.page_setup.fitToHeight = 0
    cl.sheet_properties.pageSetUpPr.fitToPage = True
    cl.print_title_rows = "1:1"

    # ---- Price sources -----------------------------------------------------
    ps = x.create_sheet("Price sources")
    p_labels = ["#", "Item", "Store", "Price", "Link", "Note"]
    header_row(ps, 1, p_labels, [6, 34, 22, 14, 12, 60])
    r = 2
    for d in wb.details:
        for c in d["sources"]:
            ps.cell(r, 1, int(d["line"]) if str(d["line"]).isdigit() else d["line"])
            ps.cell(r, 2, d["item"])
            ps.cell(r, 3, c.source)
            ps.cell(r, 4, c.price)
            link = ps.cell(r, 5, "Open")
            link.hyperlink = c.url
            ps.cell(r, 6, c.note or c.title)
            r += 1
    body(ps, 2, r - 1, len(p_labels), wrap_cols=(2, 6))
    for rr in range(2, r):
        ps.cell(rr, 4).number_format = money
        ps.cell(rr, 5).font = font(10, False, "1F5FBF")
        ps.cell(rr, 5).font = Font(name=FONT, size=10, color="1F5FBF", underline="single")
    note_row = r + 1
    ps.cell(note_row, 1, f"Prices are before {tax_label}; the Claim sheet adds it." if tax
            else "Prices are as each store listed them.").font = font(9, italic=True, color=MUTED)
    ps.freeze_panes = "C2"
    ps.auto_filter.ref = f"A1:F{max(r - 1, 1)}"
    ps.sheet_view.showGridLines = False

    # ---- Evidence ----------------------------------------------------------
    ev = x.create_sheet("Evidence")
    e_labels = ["Ref", "Kind", "What it is", "Shows", "Items it supports"]
    header_row(ev, 1, e_labels, [12, 14, 70, 18, 26])
    rows = sorted(wb.evidence or [], key=lambda e: (e["kind"] != "document", e["ref"]))
    for i, e in enumerate(rows, 2):
        kind = DOC_WORDS.get(e["type"], e["type"].replace("_", " ")).capitalize() if e["kind"] == "document" \
            else "Photo"
        ref = e["ref"] if e["kind"] == "document" else e["ref"].split("#")[-1]
        what = e["note"] or e["file"]
        if e["kind"] == "photo":
            what = f"{e['file']}: {what}"
        shows = ", ".join(p for p in e["proves"]) .replace("presence", "it was there")
        items = ", ".join(e["lines"])
        for col, v in enumerate([ref, kind, what, shows, items], 1):
            ev.cell(i, col, v)
    body(ev, 2, len(rows) + 1, len(e_labels), wrap_cols=(3, 5))
    ev.freeze_panes = "B2"
    ev.sheet_view.showGridLines = False

    # ---- Line notes --------------------------------------------------------
    ln = x.create_sheet("Line notes")
    header_row(ln, 1, ["#", "Item", "Notes from the review"], [6, 40, 110])
    for i, d in enumerate(wb.details, 2):
        ln.cell(i, 1, int(d["line"]) if str(d["line"]).isdigit() else d["line"])
        ln.cell(i, 2, d["item"])
        ln.cell(i, 3, "\n".join(n for n in d["notes"]))
    body(ln, 2, len(wb.details) + 1, 3, wrap_cols=(2, 3))
    ln.freeze_panes = "C2"
    ln.sheet_view.showGridLines = False

    # ---- Summary (first) ---------------------------------------------------
    sm = x.create_sheet("Summary", 0)
    sm.sheet_view.showGridLines = False
    sm.column_dimensions["A"].width = 3
    sm.column_dimensions["B"].width = 46
    sm.column_dimensions["C"].width = 24
    sm.column_dimensions["D"].width = 50
    sm["B2"] = title
    sm["B2"].font = font(18, True)
    as_of = facts.get("as_of")
    sm["B3"] = ("Prepared " + as_of.strftime("%B %d, %Y").replace(" 0", " ") if as_of else "") + \
        (f" by {prepared_by}" if prepared_by else "")
    sm["B3"].font = font(10, color=MUTED)

    def figure(row, label, formula, fmt, note=""):
        sm.cell(row, 2, label).font = font(11, color=MUTED)
        sm.cell(row, 2).alignment = Alignment(vertical="center")
        c = sm.cell(row, 3, formula)
        c.font = font(16, True)
        c.number_format = fmt
        c.alignment = Alignment(horizontal="right", vertical="center")
        if note:
            sm.cell(row, 4, note).font = font(9, italic=True, color=MUTED)
            sm.cell(row, 4).alignment = Alignment(wrap_text=True, vertical="center")
        sm.row_dimensions[row].height = 28

    rng = f"Claim!$G$2:$G${last}"
    figure(5, "Total claimed", f"=Claim!D{tot}", money)
    figure(6, "Items", f"=COUNTA(Claim!$B$2:$B${last})", "0")
    figure(7, f"Replacement price{' with ' + tax_label if tax else ''}, priced items",
           f"=SUMPRODUCT(Claim!$C$2:$C${last},Claim!$E$2:$E${last})", money,
           "What the same or similar items cost new today, from the store listings on the Price sources sheet.")
    stated = facts.get("stated_total")
    if stated is not None:
        figure(8, "Original list total", stated, money,
               "The total on the claimant's first list. Items added and corrected during review account for the difference.")

    sm.cell(10, 2, "How well each item is backed").font = font(12, True)
    srow = 11
    for key in ("supported", "partial", "unsupported"):
        lab, fill, color = STATUS_STYLE[key]
        c = sm.cell(srow, 2, lab)
        c.fill = PatternFill("solid", fgColor=fill)
        c.font = font(11, True, color)
        n = sm.cell(srow, 3, f'=COUNTIF({rng},"{lab}")')
        n.font = font(11, True)
        n.number_format = '0 "items"'
        n.alignment = Alignment(horizontal="right")
        amt = sm.cell(srow, 4, f'=SUMIF({rng},"{lab}",Claim!$D$2:$D${last})')
        amt.number_format = money
        amt.font = font(11)
        srow += 1
    sm.cell(srow, 2, "Supported: proof of ownership and of price. Partly supported: one of the two. "
                     "Not yet supported: neither. The Claim sheet says what each item still needs."
            ).font = font(9, italic=True, color=MUTED)
    sm.merge_cells(start_row=srow, start_column=2, end_row=srow, end_column=4)
    sm.cell(srow, 2).alignment = Alignment(wrap_text=True)
    sm.row_dimensions[srow].height = 28

    r = srow + 2
    sm.cell(r, 2, "How to read this workbook").font = font(12, True)
    guide = [
        ("Claim", "One row per item: what is claimed, what it costs to replace, and how it is backed."),
        ("Price sources", "Every store listing behind every replacement price, with a link to check it."),
        ("Evidence", "Every receipt, letter and photo, and the items each one supports."),
        ("Line notes", "The full review notes for each item, for anyone checking the work line by line."),
    ]
    for name, text in guide:
        r += 1
        sm.cell(r, 2, name).font = font(10, True)
        sm.cell(r, 2).alignment = Alignment(vertical="center")
        sm.cell(r, 3, text).font = font(10)
        sm.merge_cells(start_row=r, start_column=3, end_row=r, end_column=4)
        sm.cell(r, 3).alignment = Alignment(wrap_text=True, vertical="center")
        sm.row_dimensions[r].height = 20
    if tax:
        r += 2
        sm.cell(r, 2, f"About {tax_label}").font = font(12, True)
        r += 1
        sm.cell(r, 2, f"Store prices are before tax. {tax_label} at {tax * 100:g}% is added to every replacement "
                      "price because tax is part of what a replacement costs. Claimed amounts stay as the "
                      f"claimant listed them, since some already included tax, except where a line note says "
                      f"{tax_label} was added.").font = font(10)
        sm.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
        sm.cell(r, 2).alignment = Alignment(wrap_text=True, vertical="top")
        sm.row_dimensions[r].height = 44
    sm.page_setup.fitToWidth = 1
    sm.sheet_properties.pageSetUpPr.fitToPage = True

    for ws in x.worksheets:
        ws.sheet_properties.tabColor = HEAD_FILL if ws.title in ("Summary", "Claim") else RULE
    path.parent.mkdir(parents=True, exist_ok=True)
    x.save(path)
    return path
