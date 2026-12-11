# Proof of Loss: working notes for Claude Code

**Current entry (Nov 20 to 30, 2026): #BuildHybridAI (Firebase AI Logic).** README.md describes it: the Android app in `android/` (Gemini Nano on device through Firebase AI Logic hybrid inference, cloud Gemini for narration), the review page in `web/` (hosted at proof-of-loss.web.app), and the `check_claim` and `price_lines` Cloud Functions in `functions/`. The sections below about the Meta Global AI Developer Hackathon are history.

Read this first. It carries the decisions made before this repo had a Claude Code session.

## What this is

Entry for the **Meta Global AI Developer Hackathon** (Cerebral Valley), startup track, theme "Build for Your World". Builder: Jason Wold, who worked post-hurricane property claims as a field adjuster in Florida.

After a flood or fire, a homeowner must list every belonging they lost, with age and price. What they forget goes unpaid. Proof of Loss builds that **contents** schedule of loss from photos they already have (camera roll across every home they have lived in, plus a narrated walkthrough video), and every line links to the image proving the item existed.

Structure and rebuild estimating (Xactimate) is roadmap only: Verisk's line codes and price lists are proprietary, and using them would break the rights rule. Who pays: public adjusters, as client intake.

## Since Nov 9 2026: carrier side, combining with Clarice

The hackathon is over (the entry switched to another build), so the event rules below are history; the "Rules enforced in code" still hold. Proof of Loss is now the contents piece of a joint product with Terry (Van Williams) and his Clarice investigation app (github.com/vanlaure/clarice-command-center), split 50/50 as a whole app. Plan: build Proof of Loss standalone first, then fold it into Clarice once there is demand. The same contents code also lives in Clarice's `contents-service/` folder (PRs #45, #46); keep the two copies in step until they are combined.

Direction: carrier side (field adjusters, independent adjusters, contents vendors), not claimant side. Never states fraud, a score or a probability; every result stays NEEDS_REVIEW until a person signs it off. Room measurements and damage scope (Xactimate) are not built: Hover, Cotality, XactGen and Encircle already do them. Output feeds the tools carriers use (Xactimate, XactContents, Enservio); cited comps are the pricing fallback.

New modules (offline, no model calls yet):

* `pol/records.py`: schedule lines, sightings, rooms, conditions, results.
* `pol/inventory.py`: document mode, the adjuster's first walk, before the sworn schedule exists. No frame, no record.
* `pol/matcher.py`: check mode, claimed versus observed, six statuses. Any visual flag needs a reversed second look; a room nobody walked is Not checked; burn-through absence is Can't tell without a recorded sign; theft absence carries no weight; recorded undamaged but claimed as a loss is a discrepancy.
* `pol/valuation.py`: price, depreciation, claimed minus documented gap, and the `assetValue` figure for Clarice's OVER_VALUE rule.
* `pol/lkq.py`: like kind and quality. Prices the item the walk actually saw from cited listings and shows the betterment (claimed replacement minus that price) in dollars. Raised only past 25% over the observed price and $50 total; no clear frame or no cited listings means no comparison. A Consistent line with betterment becomes a Discrepancy. This is the flag Jason's claims manager said he would trust.

* `pol/providers.py`: the one interface for model calls (transcribe, extract rooms and items from the transcript, check one frame). Every call goes in a Ledger with cost; `CachedProvider` replays answers at $0; `StubProvider` answers from a script; `GoogleProvider` calls Vertex AI Gemini (project `proof-of-loss`, sign-in by `gcloud auth application-default login`, settings and per-token prices in `.env`, see `.env.example`; default model `gemini-3.8-flash` on the `global` location; `gemini-2.5-flash` was retired on Vertex Oct 20 2026). Frame answers of unsure become None and are kept, never dropped.
* `pol/walk.py`: one recorded walk (glasses or phone video) to first-walk observations. Hashes the video first and never modifies it; pulls audio with ffmpeg; for each item named, pulls five frames around that moment and keeps the sharpest; asks whether the frame clearly shows the item; an unclear frame is kept and marked, never dropped; rooms come only from what the adjuster said. Writes `manifest.json` (every file hash) and `ledger.json`.
* `scripts/walk.py <video> --script notes.json`: runs a walk end to end with stub answers and writes `runs/walk_<stamp>/records.json`. `--provider google` once Google is attached. Needs ffmpeg and ffprobe on PATH (on the Windows PC: `winget install Gyan.FFmpeg`, not yet installed there as far as we know).

* `tests/fixtures/synthetic_flood_claim/` (from `scripts/make_synthetic_claim.py`): an invented 94-line policyholder flood claim with a contractor photo report and a document list, built in the shape of Jason's first paid Upwork contents job. All build work for that job runs against this fixture. Real client files go only in the gitignored `claims/` folder, only after the client consents in writing, and are never committed: this repo is public. Build order for the job: importer (done: `pol/claim_io.py`, `scripts/import_claim.py <file> --stated <total>`; reads CSV or XLSX with loose header matching, checks the stated total against the lines, flags every gap, never fills one in silently), currency and region on comps (done: `Comparable.currency` and `.region`; `price_from_comps(comps, currency="CAD", region="CA")` sets aside listings in another currency or market, refuses to average mixed currencies, and never converts a price), evidence register (done: `pol/evidence.py`; contractor photos and documents tied to lines, files hashed when on hand, never copied or modified; a gift letter proves ownership only), support status (done: `pol/support.py`; supported means ownership and value both documented, partial one, unsupported neither; value always needs a document; at CAD 1,000 per unit and up ownership needs a document too, below that a photo counts; threshold is a setting Jason confirms per claim; every status says what is missing), spreadsheet exporter (done: `pol/export.py`, `scripts/build_claim_workbook.py`; writes claim_workbook.xlsx with Summary, Inventory and Documents sheets plus CSV copies; hand-collected listings go in a comps.csv and the tool averages and cites them; the Inventory shows replacement cost only, with claimed minus replacement per line, since actual cash value is the carrier's to apply), comps finder (done: `pol/comps.py`, `scripts/find_comps.py lines.csv --out comps.csv`; Gemini with Google Search proposes listings; code fetches every proposed page and keeps a listing when the page was a search result or when it opens now and shows the listed price, drops the rest as unverified, saves each kept page with its SHA-256 under `comp_pages/`, and marks a cited listing whose price is not on its page; sends only item text; resumable, `--redo` with `--lines` to search again). Default source since Nov 17 is Google Shopping through SerpApi (`SERPAPI_KEY` in `.env`, free plan 250 searches a month): one search per line, new-condition results kept as Google showed them with the raw answer hashed under `comp_pages/`, then `select_shopping` keeps only new items from trusted stores (the maker's own store and established Canadian retailers, `TRUSTED_STORES_CA`, extendable with a `stores.txt` beside the lines file) whose title has every word in the optional `must` column; refurbished, open box, parts and accessories, marketplaces, resale and overseas sellers are set aside with the reason; `--replay` re-chooses from the saved answers without spending searches. First SerpApi run (Nov 17): top-5 as returned was unusable (a $69 attachment, Saudi and grey-market sellers, resale, an LV list of $9k to $17k from one unknown site); with selection, Celine came back CELINE store only, Luggage at CAD 5,400 to 6,300; an optional `search` column in the lines file overrides the item text and is noted on each listing. `--source gemini` keeps the Gemini route. Gemini 3.8 on Vertex returned no grounding sources at all, and Best Buy, Home Depot, Canadian Tire, Celine and Louis Vuitton refuse scripted page visits. First live run (Nov 17): with citation alone, 0 of 23 proposed listings were kept, because the model's product URLs never matched the grounding pages; hence the page check.

`walk.py` and `providers.py` are Proof of Loss only; Clarice captures per checklist step instead, so they are not mirrored into Clarice's `contents-service/`. Everything else above is mirrored (Clarice PR #47 carries `lkq.py`).

Tests: `python -m pytest -q` (new modules, includes a synthetic video built with ffmpeg) and `python tests/test_pipeline.py` (merge and schedule). Next: first live comps run on a client claim (confirm cost against the billing page), then the first live walk. Model calls will go through Google (Vertex AI preferred for carrier pilots), behind one interface so Azure or AWS can replace it.

## Deadlines and rules (times Central)

* Submissions close **Wed Nov 4, 8:00 PM Central** (9 PM ET). Aim to submit by noon that day.
* **New work only.** Everything in this repo was written during the event (it opened Oct 26). Keep it that way: no pasting in code from Jason's other projects.
* Repo must stay **public**. Never commit `.env`, API keys, or Jason's personal photos (`photos/`, `runs/`, `out/` are gitignored; keep it so).
* **3-minute demo video** is required and is a main judging artifact.
* Banned: AI medical advice, simple image analyzers, basic RAG, sports analyzers, and anything using code, data or assets we lack rights to. The "not a simple image analyzer" case rests on: video plus camera roll, cross-photo merging, evidence-linked claim output.
* Judging: Impact 30%, Use of Meta AI tooling 25%, Technical depth 20%, Demo 25%.
* Bonus prizes worth aiming at: Most Viral on X (post demo after submitting), Best Agentic, Best Build on Meta Open Weights (Muse Spark Open via Modal or Baseten; credits requested).
* Meta office hours: Discord #office-hours, weekdays 9 to 10 AM Central.

## Machine

Runs on Jason's **Windows PC**, PowerShell. Repo at `C:\Users\jmanw\Desktop\proof-of-loss`. Test photos in `C:\Users\jmanw\Desktop\pol-photos`. Python 3.12. `.env` holds `MODEL_API_KEY` (and optional `MUSE_MODEL`). Billing is active with a spend limit; Meta gave $150 in credits. Be frugal with calls: report cost-relevant counts.

Jason drives from phone or laptop through Remote Control. Run commands yourself; do not hand him PowerShell to type.

## Pipeline

1. `scripts/test_sam.py <photo>`: SAM 3.1 (`sam-3.1`, Responses API, streamed) with every phrasing in `pol/prompts.py`; writes `runs/<stamp>_<photo>/items.json` and `overlay.jpg`.
2. `scripts/build_schedule.py [--describe]`: crops each detection, reads EXIF date, dedupes within photo, optionally asks Muse Spark to name and verify each crop, merges across photos, writes `out/schedule.csv` and `out/items.json`.
   Also writes `out/rejected.json` (detections the verify step dropped).
3. `scripts/evaluate.py --init`: label sheet `out/labels.csv` prefilled from `out/`; Jason marks `correct` yes/no, fixes `item_tag` so one object has one tag across photos, and adds a `missed` row per belonging not found. Then `scripts/evaluate.py` scores item recall (the claim number), sighting recall and precision, false and duplicate lines, merges, and cost; writes `out/evaluation.json`. Re-running `--init` keeps existing labels.
4. `tests/test_pipeline.py`: offline tests (merge, schedule, reject rule, evaluation, cost). Run after any change to `pol/`.

Every API call appends to `runs/usage.jsonl` (model, photo, usage, dollar cost from `PRICES` in `pol/api.py`).

Modules: `pol/api.py` (Meta client, usage log), `pol/prompts.py`, `pol/photos.py`, `pol/merge.py`, `pol/describe.py`, `pol/schedule.py`, `pol/model.py`, `pol/evaluate.py`.

## Rules enforced in code (do not weaken)

* No evidence, no line: every schedule row cites a photo and crop.
* No price without sources. Replacement cost is the claimant's receipt or stated price if given; otherwise the average of cited comparable listings, computed by code in `pol/pricing.py` (each comp needs source, URL and price; with 3+ comps, listings under 40% or over 250% of the median are set aside as not like kind and quality; fewer than 2 comps is flagged as thin support). A model may FIND listings; it never writes the number. Jason's reason: negotiating price is the most aggravating part of a contents claim, so every price must arrive with its backup.
* Every row explains its own depreciation in plain words (`depreciation_explained`) and shows `recoverable_depreciation`, the amount a replacement cost policy pays back once the item is replaced; claimants often never collect it.
* Depreciation is a visible, editable straight-line table (`--life`); `MAX_DEPRECIATION` 80%.
* Never merge two detections from the same photo, never across categories; an undecided pair stays two items (a duplicate is caught in review; a wrong merge loses money).
* A detection is rejected only if SAM confidence < 0.65 AND Muse Spark says it is not a standalone item of that category.
* Age comes from the year the claimant says they bought the item (`purchase_year`, whole years: bought 2019, in 2026 that is 7 years), or an exact receipt date; only if neither is given, the earliest photo, flagged as a minimum. Depreciation then computes automatically. Jason's call: claimants enter a year, not a date.
* Photo dates come from EXIF only, never file times. Older documented age means MORE depreciation, not less: photos prove ownership; they do not raise payouts. When a photo predates the claimant's stated purchase date, flag it.

## Findings so far

* First live SAM run on `tv.jpg` (Oct 28): television 0.96, soundbar 0.86, lamp 0.69 (partly out of frame), couch 0 (correct negative), tv stand 0.79 correct plus a false 0.58 "tv stand" that was the TV's own pedestal foot; "side table" missed the side table. Led to category synonyms and the Muse Spark verify step.
* Full pipeline on `tv.jpg` (Oct 28, all 20 phrasings, then `--describe`): `muse-spark-1.1` works as the model id, so no `MUSE_MODEL` needed. Muse Spark named all 4 kept items (TV, soundbar, barn-door TV stand, floor lamp) and the reject rule dropped the 0.58 pedestal foot ("black plastic TV leg", not standalone). "speaker" 0.53 hit the soundbar's exact box and collapsed into it. Side table still missed by "side table", "end table" and "nightstand". The lamp crop is 36 px wide, yet Muse described it in detail; treat descriptions of tiny crops as weak.
* Cost per photo, about $0.08: SAM 3.1 is 20 calls, one image each (about $0.05 at a reported $2.50 per 1,000 images); Muse Spark is 5 calls, 3,240 input tokens (2,927 cached) and 6,273 output (about $0.03 at $1.25 / $0.15 cached / $4.25 per M). 94% of Muse output is reasoning tokens. Prices are from press reports, not Meta's pricing page; confirm in the dashboard. With "small table" added, SAM is 21 calls per photo.
* Side table fix (Oct 28): "small table" found it at 0.75 with a tight box; "table" and "accent table" found nothing. Added to the side table phrasings; Muse confirmed it ("dark wood side table with metal legs"). The light rug under the TV stand is missed by both "rug" and "shag rug". Scored by hand, tv.jpg is 5 of 6 belongings on the schedule, no false lines.
* Fixed-bin color histograms split the same couch under 7% dimming; replaced with chromaticity plus tolerant luminance.
* Images sent through chat apps lose EXIF dates; use originals from the phone or Google Photos.

## Open items, in order

0. Comparable finder (`pol/comps.py`, new): for each item, use Muse Spark with search grounding (docs: https://dev.meta.ai/docs/search-grounding) to find 3 to 5 current listings of like kind and quality, returned as structured JSON (source, url, title, price, retrieved date). Feed them to `ClaimantEntry.comparables`; `pol/pricing.py` does the math. Prompt must forbid inventing listings; drop any comp whose URL the response did not actually cite. Add `--price` to `build_schedule.py`. Log cost.
1. Real test set: 40 to 60 original photos across Jason's homes (Jason gathering them, expected Oct 29), into `pol-photos`. Include the same furniture in more than one home, to test merging. Then `test_sam.py` on each, `build_schedule.py --describe`, `evaluate.py --init`, label, `evaluate.py`. About $0.08 per photo. Labels are prefilled from the pipeline, which can anchor the labeller: check misses against the photo itself, not the sheet.
2. Walkthrough video: SAM 3.1 video tracking, plus Muse Voice Transcribe on narration to fill purchase details.
3. UI: photo grid, item cards with proof crops side by side, inventory table with totals, CSV export.
4. Demo video script and recording; README results section; submission text; X post.

## Claim workbooks for people outside the work

`docs/spreadsheet-deliverables.md` holds Jason's standing conditions for any claim or report workbook a stranger opens (adjuster, customer, reviewer): Summary first on one screen, one row per item, units in every header, worded status with soft colour, labelled totals, links that name their store, print setup on every sheet, and the six checks to report before calling a build done. Follow it for every build and edit.

`scripts/build_claim_workbook.py --readable` writes `claim_workbook_readable.xlsx` (`pol/readable.py`): Summary, Claim, Price sources, Evidence, Line notes. `--tax-rate 0.13 --tax-label HST` adds sales tax to replacement prices as its own columns, never into the listing prices; claimed amounts stay as the claimant listed them. Brought up to the conditions file (Dec 11): Summary subtitle from `--audience` (who opens it and what they decide), priced / receipt / not-priced counts, claimed line total beside replacement price each and replacement total (qty x each) per line, plain-word reasons in place of blank prices, links that read "View at <store>", three font sizes, landscape fit-to-width with repeated header and "Page n of N" footer on every sheet, import flags stated once at the foot of Line notes with counts, Evidence notes cut at the first semicolon and file asides removed. Still open: Evidence text comes from documents.csv notes, so a filing remark written before the first semicolon (D01 "shown in Russian") still reaches the reader; store listing titles are shown as the store wrote them, duplicated words and dashes included.

## Writing style for anything Jason reads or publishes

No em dashes or en dashes; use commas, colons, semicolons, parentheses or separate sentences. Avoid stock AI vocabulary (delve, leverage, seamless, robust as decoration, crucial, pivotal, unlock, elevate, landscape, navigate, testament, tapestry). No "not just X, it's Y" constructions, no summary closers. Commit as `Jason Wold <281243501+woadi-vector@users.noreply.github.com>`.
