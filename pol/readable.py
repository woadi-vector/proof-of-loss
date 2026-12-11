"""The readable claim workbook: the same claim, laid out for a person reading it once.

The detailed layout (export.write_xlsx) puts every field and every flag on one
wide Inventory sheet. That suits an audit and tires everyone else. This layout
follows docs/spreadsheet-deliverables.md and answers the reader's questions in
order, one sheet each:

  * Summary: who it is for, what is claimed, how much is priced and backed,
    how to read the rest; one screen, no scrolling
  * Claim: one short row per item: line total claimed, replacement price each
    and for the line, how it is priced, worded proof status, what backs it,
    what is still needed
  * Price sources: every listing behind every replacement price, with a link
    that names its store
  * Evidence: every document and photo, and the items it supports
  * Line notes: the review notes per line, for an adjuster checking the work

Working remarks (how a file was handled, chat history) stay out: the
detailed workbook keeps them. Totals and counts are formulas. Nothing about
a price is dropped: each listing keeps its link and how its price was read.
"""

from __future__ import annotations

import re
from pathlib import Path

from .export import Workbook

FONT = "Arial"
TITLE, BODY, SMALL = 16, 10, 9
INK = "1F2933"
MUTED = "616E7C"
RULE = "D9DEE4"
HEAD_FILL = "1F3A5F"
BAND = "F5F7FA"
STATUS_STYLE = {  # label, pale fill, dark text
    "supported": ("Supported", "DCEFE2", "1E6B3A"),
    "partial": ("Partly supported", "FCEFD2", "7A5200"),
    "unsupported": ("Not yet supported", "F9DEDC", "8A1C14"),
}
DOC_WORDS = {"order_confirmation": "order", "invoice": "invoice", "receipt": "receipt",
             "gift_letter": "gift letter", "statement": "statement", "appraisal": "appraisal"}
NOT_PRICED, ON_RECEIPT = "Not priced yet", "Receipt on file"
# import flags that land on nearly every line of a sparse list; said once, not per row
LIST_WIDE = {"no brand given": "no brand",
             "no quantity given; counted as 1": "no quantity (counted as 1)",
             "no purchase year or age given": "no purchase year"}
DEFAULT_AUDIENCE = ("For the insurance adjuster reviewing this contents claim: what was lost, what each item "
                    "costs to replace today, and the proof behind each one.")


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
    return ON_RECEIPT if d["value"] else NOT_PRICED


def _how_read(note: str) -> str:
    n = (note or "").lower()
    if "page not opened" in n:
        return "Search result; store page not yet opened"
    if "store page" in n:
        return "Store page"
    if "google shopping" in n:
        return "Google Shopping listing"
    return "Store listing"


def _evidence_text(e: dict) -> str:
    """What a document or photo is, without the filing remarks that follow it."""
    text = (e["note"] or e["file"]).split(";")[0].strip()
    text = re.sub(r"\s*\((?:file|scan)[^)]*\)", "", text)       # file-handling asides
    if e["kind"] == "photo":
        text = f"{e['file']}: {text}"
    return text


def _ref_num(line_id: str):
    return int(line_id) if str(line_id).isdigit() else line_id


def write_readable_xlsx(wb: Workbook, path: Path, title: str = "Contents claim",
                        prepared_by: str = "", audience: str = DEFAULT_AUDIENCE) -> Path:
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

    def font(size=BODY, bold=False, color=INK, italic=False, underline=None):
        return Font(name=FONT, size=size, bold=bold, color=color, italic=italic, underline=underline)

    def header_row(ws, labels, widths):
        for i, (lab, w) in enumerate(zip(labels, widths), 1):
            c = ws.cell(1, i, lab)
            c.font = font(BODY, True, "FFFFFF")
            c.fill = PatternFill("solid", fgColor=HEAD_FILL)
            c.alignment = Alignment(vertical="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.row_dimensions[1].height = 44
        ws.freeze_panes = "C2" if len(labels) > 4 else "B2"
        ws.print_title_rows = "1:1"

    def body(ws, last, ncols, wrap_cols=(), right_cols=()):
        for r in range(2, last + 1):
            for col in range(1, ncols + 1):
                c = ws.cell(r, col)
                c.font = font()
                c.border = Border(bottom=rule)
                c.alignment = Alignment(vertical="top", wrap_text=col in wrap_cols,
                                        horizontal="right" if col in right_cols else "left")
                if r % 2 == 1:
                    c.fill = PatternFill("solid", fgColor=BAND)

    def printing(ws):
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins.left = ws.page_margins.right = 0.4
        ws.oddFooter.left.text = f"{title}: {ws.title}"
        ws.oddFooter.right.text = "Page &P of &N"
        ws.oddFooter.left.size = ws.oddFooter.right.size = SMALL
        ws.sheet_view.showGridLines = False

    x = XL()
    doc_types = {e["ref"]: e["type"] for e in (wb.evidence or []) if e["kind"] == "document"}

    # ---- Claim -------------------------------------------------------------
    cl = x.active
    cl.title = "Claim"
    with_tax = f", with {tax_label}" if tax else ""
    labels = ["#", "Item (claimant's wording)", "Qty", f"Claimed, line total ({cur})",
              f"Replacement price each{with_tax} ({cur})", f"Replacement total, qty x each ({cur})",
              "Priced from", "Proof", "What backs it", "Still needed"]
    widths = [6, 40, 6, 16, 18, 18, 17, 18, 24, 30]
    header_row(cl, labels, widths)
    for i, d in enumerate(wb.details, 2):
        rc = d["replacement_each"]
        basis = _price_basis(d)
        st = STATUS_STYLE.get(d["status"], (d["status"], "FFFFFF", INK))
        item = d["item"] + (f" ({d['brand']})" if d["brand"] and d["brand"].lower() not in d["item"].lower() else "")
        row = [_ref_num(d["line"]), item, d["qty"],
               d["claimed_total"] if d["claimed_total"] != "" else NOT_PRICED,
               round(rc * (1 + tax), 2) if rc is not None else basis,
               f'=IF(ISNUMBER(E{i}),C{i}*E{i},E{i})', basis, st[0], _backs(d, doc_types),
               _need(d["missing"]) if d["status"] != "supported" else "Nothing"]
        for col, v in enumerate(row, 1):
            cl.cell(i, col, v)
    last = len(wb.details) + 1
    body(cl, last, len(labels), wrap_cols=(2, 9, 10), right_cols=(1, 3, 4, 5, 6))
    for r in range(2, last + 1):
        for col in (4, 5, 6):
            c = cl.cell(r, col)
            c.number_format = plain
            if isinstance(c.value, str) and not c.value.startswith("="):
                c.alignment = Alignment(horizontal="left", vertical="top", indent=1)
                c.font = font(BODY, color=MUTED)
        cl.cell(r, 3).alignment = Alignment(horizontal="center", vertical="top")
        cl.cell(r, 7).alignment = Alignment(horizontal="left", vertical="top", indent=1)
        st = next((v for v in STATUS_STYLE.values() if v[0] == cl.cell(r, 8).value), None)
        if st:
            cl.cell(r, 8).fill = PatternFill("solid", fgColor=st[1])
            cl.cell(r, 8).font = font(BODY, True, st[2])
    tot = last + 1
    cl.cell(tot, 2, "Total").font = font(BODY, True)
    for col, letter in ((4, "D"), (6, "F")):
        c = cl.cell(tot, col, f"=SUM({letter}2:{letter}{last})")
        c.number_format = plain
        c.font = font(BODY, True)
        c.alignment = Alignment(horizontal="right")
    for col in range(1, len(labels) + 1):
        cl.cell(tot, col).border = Border(top=Side(style="medium", color=INK))
    cl.cell(tot + 2, 2, "Item names are as the claimant wrote them, spellings included. "
                        "Replacement totals count priced items only.").font = font(SMALL, italic=True, color=MUTED)
    cl.auto_filter.ref = f"A1:{get_column_letter(len(labels))}{last}"
    printing(cl)

    # ---- Price sources -----------------------------------------------------
    ps = x.create_sheet("Price sources")
    p_labels = ["#", "Item", "Store", f"Price, before {tax_label} ({cur})" if tax else f"Price ({cur})",
                "Link", "Listing", "How the price was read"]
    header_row(ps, p_labels, [6, 34, 22, 16, 30, 50, 26])
    r = 2
    for d in wb.details:
        for c in d["sources"]:
            vals = [_ref_num(d["line"]), d["item"], c.source, c.price, f"View at {c.source}",
                    c.title or "", _how_read(c.note)]
            for col, v in enumerate(vals, 1):
                ps.cell(r, col, v)
            ps.cell(r, 5).hyperlink = c.url
            r += 1
    p_last = r - 1
    body(ps, p_last, len(p_labels), wrap_cols=(2, 5, 6, 7), right_cols=(1, 4))
    for rr in range(2, p_last + 1):
        ps.cell(rr, 4).number_format = plain
        ps.cell(rr, 5).font = font(BODY, color="1F5FBF", underline="single")
    ps.cell(p_last + 2, 2, (f"Prices are before {tax_label}; the Claim sheet adds it. " if tax else "") +
            "A replacement price is the average of its listings.").font = font(SMALL, italic=True, color=MUTED)
    ps.auto_filter.ref = f"A1:G{max(p_last, 1)}"
    printing(ps)

    # ---- Evidence ----------------------------------------------------------
    ev = x.create_sheet("Evidence")
    e_labels = ["Ref", "Kind", "What it is", "Shows", "Items it supports"]
    header_row(ev, e_labels, [12, 14, 60, 18, 24])
    rows = sorted(wb.evidence or [], key=lambda e: (e["kind"] != "document", e["ref"]))
    for i, e in enumerate(rows, 2):
        kind = DOC_WORDS.get(e["type"], e["type"].replace("_", " ")).capitalize() if e["kind"] == "document" \
            else "Photo"
        ref = e["ref"] if e["kind"] == "document" else e["ref"].split("#")[-1]
        shows = ", ".join("that it was there" if p == "presence" else p for p in e["proves"])
        for col, v in enumerate([ref, kind, _evidence_text(e), shows, ", ".join(e["lines"])], 1):
            ev.cell(i, col, v)
    body(ev, len(rows) + 1, len(e_labels), wrap_cols=(3, 5))
    printing(ev)

    # ---- Line notes --------------------------------------------------------
    ln = x.create_sheet("Line notes")
    header_row(ln, ["#", "Item", "Notes from the review"], [6, 40, 60])
    wide = {k: 0 for k in LIST_WIDE}
    for i, d in enumerate(wb.details, 2):
        keep = []
        for n in d["notes"]:
            if n in LIST_WIDE:
                wide[n] += 1
            else:
                keep.append(n)
        ln.cell(i, 1, _ref_num(d["line"]))
        ln.cell(i, 2, d["item"])
        ln.cell(i, 3, "\n".join(keep) or "No notes")
    n_last = len(wb.details) + 1
    body(ln, n_last, 3, wrap_cols=(2, 3), right_cols=(1,))
    said = [f"{LIST_WIDE[k]} on {v} items" for k, v in wide.items() if v]
    if said:
        ln.cell(n_last + 2, 2, "Not repeated on each row: the original list gave " + "; ".join(said) + "."
                ).font = font(SMALL, italic=True, color=MUTED)
        ln.merge_cells(start_row=n_last + 2, start_column=2, end_row=n_last + 2, end_column=3)
        ln.cell(n_last + 2, 2).alignment = Alignment(wrap_text=True, vertical="top")
        ln.row_dimensions[n_last + 2].height = 26
    printing(ln)

    # ---- Summary (first) ---------------------------------------------------
    sm = x.create_sheet("Summary", 0)
    for col, w in (("A", 3), ("B", 40), ("C", 22), ("D", 58)):
        sm.column_dimensions[col].width = w
    sm["B2"] = title
    sm["B2"].font = font(TITLE, True)
    sm["B3"] = audience
    sm["B3"].font = font(BODY)
    sm.merge_cells("B3:D3")
    sm["B3"].alignment = Alignment(wrap_text=True, vertical="top")
    sm.row_dimensions[3].height = 28
    as_of = facts.get("as_of")
    sm["B4"] = ("Prepared " + as_of.strftime("%B %d, %Y").replace(" 0", " ") if as_of else "Prepared") + \
        (f" by {prepared_by}" if prepared_by else "")
    sm["B4"].font = font(SMALL, color=MUTED)

    def figure(row, label, formula, fmt, note="", big=False):
        sm.cell(row, 2, label).font = font(BODY, color=MUTED)
        sm.cell(row, 2).alignment = Alignment(vertical="center", wrap_text=True)
        c = sm.cell(row, 3, formula)
        c.font = font(TITLE if big else BODY, True)
        c.number_format = fmt
        c.alignment = Alignment(horizontal="right", vertical="center")
        if note:
            sm.cell(row, 4, note).font = font(SMALL, italic=True, color=MUTED)
            sm.cell(row, 4).alignment = Alignment(wrap_text=True, vertical="center")
        sm.row_dimensions[row].height = 30 if big else 24

    rng_status = f"Claim!$H$2:$H${last}"
    rng_basis = f"Claim!$G$2:$G${last}"
    figure(6, "Total claimed", f"=Claim!D{tot}", money, big=True)
    figure(7, "Items", f"=COUNTA(Claim!$B$2:$B${last})", "0")
    figure(8, f"Replacement cost of priced items{', with ' + tax_label if tax else ''}", f"=Claim!F{tot}", money,
           "What the same or similar items cost new today, from the listings on the Price sources sheet.")
    figure(9, "How items are priced",
           f'=COUNTIF({rng_basis},"*listing*")&" of "&COUNTA(Claim!$B$2:$B${last})&" from store listings; "'
           f'&COUNTIF({rng_basis},"{ON_RECEIPT}")&" by receipt; "&COUNTIF({rng_basis},"{NOT_PRICED}")&" not priced"',
           "@")
    sm.merge_cells("C9:D9")
    sm["C9"].alignment = Alignment(horizontal="left", vertical="center")
    stated = facts.get("stated_total")
    if stated is not None:
        figure(10, "Original list total", stated, money,
               "The total on the claimant's first list. Items added and corrected during review make up the difference.")

    sm.cell(12, 2, "How well each item is backed").font = font(BODY, True)
    srow = 13
    for key in ("supported", "partial", "unsupported"):
        lab, fill, color = STATUS_STYLE[key]
        c = sm.cell(srow, 2, lab)
        c.fill = PatternFill("solid", fgColor=fill)
        c.font = font(BODY, True, color)
        n = sm.cell(srow, 3, f'=COUNTIF({rng_status},"{lab}")')
        n.number_format = '0 "items"'
        n.alignment = Alignment(horizontal="right")
        n.font = font(BODY, True)
        amt = sm.cell(srow, 4, f'=SUMIF({rng_status},"{lab}",Claim!$D$2:$D${last})')
        amt.number_format = money
        amt.font = font(BODY)
        amt.alignment = Alignment(horizontal="left")
        srow += 1
    sm.cell(srow, 2, "Supported means proof of ownership and of price; partly supported, one of the two; not yet "
                     f"supported, neither. A photo proves ownership for items under {cur} 1,000 each; above that "
                     "it takes a receipt, statement or gift letter. Every price needs a document."
            ).font = font(SMALL, italic=True, color=MUTED)
    sm.merge_cells(start_row=srow, start_column=2, end_row=srow, end_column=4)
    sm.cell(srow, 2).alignment = Alignment(wrap_text=True, vertical="top")
    sm.row_dimensions[srow].height = 26

    r = srow + 2
    sm.cell(r, 2, "How to read this workbook").font = font(BODY, True)
    guide = [
        ("Claim", "One row per item: what is claimed, what it costs to replace, and how it is backed."),
        ("Price sources", "Every store listing behind every replacement price, with a link to check it."),
        ("Evidence", "Every receipt, letter and photo, and the items each one supports."),
        ("Line notes", "The review notes for each item, for anyone checking the work line by line."),
    ]
    for name, text in guide:
        r += 1
        sm.cell(r, 2, name).font = font(BODY, True)
        sm.cell(r, 3, text).font = font(BODY)
        sm.merge_cells(start_row=r, start_column=3, end_row=r, end_column=4)
        sm.cell(r, 3).alignment = Alignment(vertical="center")
    if tax:
        r += 2
        sm.cell(r, 2, f"About {tax_label}").font = font(BODY, True)
        r += 1
        sm.cell(r, 2, f"Store prices are before tax. {tax_label} at {tax * 100:g}% is added to every replacement "
                      "price because tax is part of what a replacement costs. Claimed amounts stay as the "
                      "claimant listed them, since some already included tax, except where a line note says "
                      f"{tax_label} was added.").font = font(BODY)
        sm.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
        sm.cell(r, 2).alignment = Alignment(wrap_text=True, vertical="top")
        sm.row_dimensions[r].height = 40
    printing(sm)
    sm.print_title_rows = None
    sm.page_setup.fitToHeight = 1

    for ws in x.worksheets:
        ws.sheet_properties.tabColor = HEAD_FILL if ws.title in ("Summary", "Claim") else RULE
    path.parent.mkdir(parents=True, exist_ok=True)
    x.save(path)
    return path
