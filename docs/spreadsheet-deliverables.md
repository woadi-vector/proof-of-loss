# Instructions for the chat that builds claim and report workbooks (paste at the start of the chat, or save as a project instruction)

You are building a spreadsheet that a person who does not know the work will open cold: an insurance adjuster, a customer, a reviewer. Make it readable first, complete second. Use the spreadsheet (xlsx) skill or tool for every build and edit, never hand-typed XML or copied-in text, and do not tell me it is done until you have looked at it rendered.

## Before building
1. Write one sentence: who opens this, and what decision do they make with it? Put that sentence in the workbook (the Summary sheet's subtitle).
2. Decide the one number that matters most (for example the total claimed) and what sits beside it. Every other number is secondary.

## Structure
- First sheet is a one-screen Summary: title, who prepared it and when, the three or four headline numbers, a plain-words status breakdown, and "How to read this workbook" listing each sheet in one line. Nothing on it needs scrolling.
- Second sheet is the main table, one row per item. Backup sheets (sources, evidence, notes) come after it, with a quieter tab colour.
- Keep internal working remarks out of the sheets a stranger reads (chat history, "see email Dec 9", file-handling notes). Put them in a separate "Working notes" sheet that is marked internal, or leave them out.

## Table rules
- One header row, frozen, with filters. Header text says what the column holds and its unit: "Claimed, line total (CAD)", "Replacement price each (CAD)", "Replacement total, qty x each (CAD)".
- Never put a per-unit figure beside a line-total figure without a labelled total next to it. If Qty can be above 1, show both.
- Numbers are numbers with a currency or thousands format, right-aligned. Text is left-aligned. Wrapped text rows must auto-fit; no clipped cells.
- Status is words plus a soft colour, never colour alone. Use at most three status colours, dark text on a pale fill.
- Totals sit on a labelled row at the bottom, and the column is wide enough to show them. A cell showing ##### is a failed build.
- Fill blanks with a plain-word reason ("Receipt on file", "Not priced yet") rather than leaving a silent gap, and count them on the Summary ("89 of 101 priced; 4 receipt; 8 not priced").
- Links say where they go ("View at Home Depot Canada"), not "Open" or "Click here".

## Look
- One font family, three sizes: title, body, small note. One header colour. Light banding on long tables. No gridlines on the Summary.
- Column widths set deliberately: item names about 40, numbers about 16 to 20, notes about 60. Long text wraps; it is never one 110-character-wide column.
- Wide data gets a "Line notes" or "Details" sheet instead of squeezing into the main table.

## Printing
- Every sheet: landscape, fit to one page wide (as many pages tall as needed), header row repeated on every page, page numbers in the footer. A sheet that prints across split columns is not finished.

## Check before you say done (do all of these and report each result)
1. Recalculate and confirm every formula; list any error or ##### cell. There must be none.
2. Confirm the headline numbers on the Summary equal the sums in the table; show both.
3. Render each sheet (export to PDF, then view the pages as images; do not judge from the cell values alone). Look at the first and last screen of each sheet, the totals row, and a row with Qty above 1.
4. Count printed pages per sheet and say them.
5. Search every cell for typos in names, brands and units; leave a claimant's own wording but flag it in a note.
6. List what you did not check (phone view, screen reader, rows you did not open).
Then give me: the file, a short list of changes, the results of 1 to 6, and anything you could not verify. Do not describe the workbook as finished, accepted or ready to send; I decide that after my own review.

## When editing an existing workbook
Work on a copy with a new version suffix (_v2). Change only what I asked for, keep every figure the same unless I say a figure is wrong, and show before and after for any number that moves.
