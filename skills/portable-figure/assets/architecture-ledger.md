# Architecture evidence sheet / 架构图独立证据表

Keep this outside the generated inventory. Fill it from the paper, code or author clarification first. Retain an immutable copy before arranging shapes. Mark absent or conflicting evidence explicitly. Do not transfer private text, paths or data into a public example.

## Boundaries

- Version, persistent source identifier, physical page / figure / equation / implementation:
- Permission and credited exclusions:
- What is implemented vs proposed; observed period, forecast origin, input availability:
- Time unit, batch treatment, entity axes, units, chosen small dimensions:
- Known conflicts, resolution owner, issues intentionally left unresolved:
- Figure goal, audience, stated template width and height, font support:
- Companion panels or tables, including their split and version:

## Components

|node ID|operation and order|input names, shape, units|outputs, shape, units|evidence|uncertainty|
|---|---|---|---|---|---|
| | | | | | |

## Exact edge ledger — one row per physical edge, aliases explicit

|edge ID|source.port|target.port|shape / units|kind|train or infer|lag + step unit|why available|source evidence|
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Repeats, insets and omissions

|scope|first / last node|members|multiplicity|weight policy|exclusions or boundary stages|citation|
|---|---|---|---|---|---|---|
| | | | | | | |

- For each inset, identify the matching parent. Physical guide lines are not computational edges.
- For each branch that adds, subtracts, concatenates, gates or pools, write the expression and sample dimension check.
- For state transfer, write the first two time steps and the last valid input. Verify training and inference separately.
- If a figure and a table disagree, record both printed versions, common key and limits of any arithmetic check.

## Handoff

|layout|semantic checksum|ink and CSS limits|source / port discrepancy|timing and modes|gray / print|owner decision pending|
|---|---|---|---|---|---|---|
|85 mm| | | | | | |
|160 mm| | | | | | |
|178 mm| | | | | | |

Handoff requires source comparison. An auto-derived review file does not fill this sheet.
