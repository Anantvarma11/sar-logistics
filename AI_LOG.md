# AI log

How AI was used to build this project, including where it was wrong. Claude Code wrote most of the code.
Entries are added when something happens.

## Prompts

_Entries are added during the build, using the exact text of each prompt._

## Mistakes the AI made

### 1. Date misread (planning stage, before this repository existed)

- **What the AI produced:** Claude's first profiling script tried day first on every date written with slashes,
  so it read `01/08/2026` as 1 August 2026.
- **How it was noticed:** the monthly count showed a single job about four months after all the others.
- **Correction:** other slash dates in the same file, such as `03/20/2026`, can only be month first. Read the same
  way, the date is 8 January 2026. The pipeline now decides the order from proof within each file, and flags
  every date that could be read two ways.
- **Prompt:** _[placeholder: exact planning prompt to be added]_
- **Evidence:** _[test to be linked when the date rules are built]_

### 2. Issues missed (planning stage, before this repository existed)

- **What the AI produced:** Claude's first summary of the data didn't report a six-letter port code, LCL jobs with
  several containers, or gaps in the shipment ID sequence.
- **How it was noticed:** a second pass that checked code lengths and ID gaps found them.
- **Correction:** each became a named rule with its own count.
- **Prompt:** _[placeholder: exact planning prompt to be added]_
- **Evidence:** _[tests to be linked when the validation rules are built]_
