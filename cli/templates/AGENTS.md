---
project: {{name}}
kind: {{kind}}
status: brief
created: {{date}}
updated: {{date}}
---
# {{name}}

Claude keeps this file current while working with the user. Update it at every step
that changes a decision, a measurement or the status. It is the project's memory:
a new session must be able to continue from this file alone.

Status values: brief → drafting → review → final → delivered (→ archived).

## Purpose
{{purpose}}

## Usage
Where and how the result is used: material, machine or printer, destination, quantity.

## Measurements
| What | Value | Source |
|---|---|---|

## Goals and constraints
- 

## References
Files in `reference-files/` and links, one line each on what they show.

## Decisions
Dated, newest last, e.g. `2026-12-11: picked variation B (serif)`.

## Pitfalls
What went wrong or nearly did, and how to avoid it next time.

## Files
- `design-files/`: working sources (SVG, .sculta, scripts)
- `render-files/`: previews sent to the user for feedback
- `export-files/`: final deliverables, exactly what the user receives
- `reference-files/`: uploads, photos, guides, measurements

## Delivered
| Date | File | Notes |
|---|---|---|
