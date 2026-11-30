# Spec: the complete walk (after #BuildHybridAI)

Status: draft, Nov 30, 2026. Owner: Jason Wold.

## The job

A field adjuster walks a damaged house once, on Meta glasses or the phone, and talks. Before leaving the property they should know three things:

1. Every room was covered: walls, ceiling, floor, openings and the damage, each seen in a frame.
2. Every measurement the estimate will need was taken and agrees with itself.
3. The contents inventory is done (already built).

The costly failure today is the second trip: a missing ceiling photo or an unmeasured wall found at the desk means another drive. This spec turns the walk into something that tells the adjuster what is missing while they are still standing in the house.

## What we build, and what we do not

Built here: the completeness check, spoken measurements with a frame as proof, a room sketch from those measurements, and exports.

Not built here: repair pricing. Xactimate line items and price lists are Verisk's and proprietary; Hover, Cotality, XactGen and Encircle already sell measurement and scope. Proof of Loss hands a checked, evidence-linked package to whatever estimating system the carrier already uses. Contents replacement pricing stays ours, because it is built from public listings.

Rules carried over: models observe, code decides; every line stays Needs review until a person signs it off; video is never trimmed and is hashed on arrival; nothing states fraud, a score or a probability.

## 1. Completeness check

A per-room checklist kept by code, not by a model.

| Item | Covered when |
|---|---|
| Each wall (default 4; adjuster can say "this room has six walls") | A frame shows it, or the adjuster names it ("north wall") |
| Ceiling | A frame tagged ceiling, or "ceiling" said aloud |
| Floor | Same |
| Doors and windows | Each one named or seen; count comes from what was said |
| Damage | At least one frame the adjuster marks or names as damage ("water line here, about two feet") |
| Measurements | See section 2 |

Rooms come from what the adjuster says ("now the kitchen"), as today.

Behaviour:
- During the walk, the phone shows a running room list with open items. No popups; the adjuster keeps walking.
- The walk cannot be closed while items are open, unless the adjuster closes an item with a spoken or typed reason ("no access, ceiling collapsed"). The reason is recorded on the item and shown in the export. This mirrors the existing walk gate and "close without narration" choice.
- Output: "Kitchen: ceiling not seen; east wall not measured." Plain words, one line per gap.

Nano's job here is only to tag frames (wall, ceiling, floor, door, window, damage visible yes/no/unsure). Code decides coverage.

## 2. Spoken measurements, frame as proof

The adjuster says the number; the camera keeps the moment.

- Narration extraction (cloud Gemini, as today) gains a measurement mention: `{room, surface, value_in, said_at}`. "East wall twelve four" becomes 148 inches.
- The frame at `said_at` (sharpest of three, as today) is attached as proof and hashed.
- Nano may try to read the tape in that frame. Its reading is shown beside the spoken value and never replaces it. A disagreement over 1 inch is flagged for the adjuster, the same pattern as camera brand reads beside spoken brands.
- Code checks the numbers against each other:
  - opposite walls of a rectangular room within 2 inches, else flagged "one of these is off";
  - a wall cannot be shorter than an opening said to be in it;
  - ceiling height between 84 and 144 inches unless the adjuster says "vaulted" or "cathedral";
  - a wall measured twice with different values keeps both, flagged.
- Every measurement keeps who said it, when, and the frame. Nothing is averaged or corrected silently.

Why not read the tape by camera alone: the blade is narrow, curved and reflective, the glasses have no depth sensor, and a misread digit would pass unnoticed into the sketch. Voice is the reliable channel; the camera is the evidence.

## 3. Room sketch

From the checked measurements, code draws a simple floor plan per room (rectangles plus any extra walls the adjuster named), with openings placed on the wall they were named on. It is a picture for the reviewer and the input to the exports, not an engineering drawing. Unmeasured walls are drawn dashed and labeled.

## 4. Exports

Order matters; the first is useful on day one.

1. **Neutral package (build first).** A zip with `walk.json` (rooms, surfaces, measurements, openings, damage notes, coverage status, each item linked to its frame and hash), the room sketches as SVG and PNG, the contents workbook, and the original video and frames with their hashes. Any carrier, vendor or desk adjuster can use it.
2. **Xactimate, through Verisk (research, then decide).** What we know: Hover hands data to Xactimate either through a linked Verisk integration or as an `.esx` file the user merges into a claim; Encircle has a Verisk integration that generates sketches in Xactimate. Verisk runs a partner program with an application, an NDA and security requirements (partnersportal.verisk.com). The `.esx` format is not openly documented. Next step: apply to the partner program, or ask Verisk sales what format an independent tool may hand off, before writing any export code.
3. **Other estimating systems.** Same neutral package, mapped to what each accepts, once there is a carrier asking for it.

## Order of work

1. Frame tags (wall, ceiling, floor, opening, damage) on device, and the per-room checklist in code, with the walk gate.
2. Measurement mentions in narration, the frame at the moment, and the consistency checks.
3. Room sketch.
4. Neutral export package.
5. Verisk partner conversation.

## Tests

- Checklist: a room with three walls seen and no ceiling lists exactly those gaps; a closed item with a reason does not block the walk.
- Measurements: "twelve four" parses to 148; opposite walls 148 and 160 are flagged; a 30 inch wall holding a 36 inch door is flagged; a spoken value and a different camera read are both kept.
- Sketch: an unmeasured wall renders dashed.
- Export: every item in `walk.json` resolves to a frame whose hash matches.

## Open questions for Jason

- Which rooms and surfaces does a carrier actually require before a field adjuster may close an inspection? A real checklist from a claims manager would replace the defaults above.
- Feet and inches spoken how? ("twelve four", "twelve feet four inches", "one forty eight") All should parse; confirm what adjusters really say.
- Moisture readings: add them as a measurement type now, or later?
