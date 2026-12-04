# Data notes (Phase 1 findings)

## Voxel51 invoice dataset (Hugging Face)
- Contains **images only** on HF; the labels live in FiftyOne's format and need the
  FiftyOne library to load.
- **Decision: not used.** We want OCR text -> JSON, and pulling in FiftyOne plus an
  OCR step isn't worth it for this project.

## Winuim/invoice-sft-dataset
**Good:** realistic, messy OCR text (broken line order, OCR typos, mixed layouts),
which is exactly the kind of input the model will see in practice.

**Bad: the labels are noisy and can't be trusted as training targets:**
- Line-item prices don't line up with the right items
- VAT values end up in the `qty` field
- Totals appear twice
- Seller fields are empty
- Header rows show up as junk line items
- Line items come in **two different schemas**
- Amounts are strings with `$` signs and comma decimals (e.g. `"$1.234,50"`)
- Dates come in mixed formats
- Missing values are marked as **both** `null` and `""`

**Decision:** use its OCR text only as a **style reference** (for the Groq prompts
that write messy synthetic text). Train mainly on **synthetic GST invoices** whose
labels are correct by construction (Faker en_IN -> labels -> Groq writes messy text).

## Lessons that shaped the schema (Phase 2)
- `null` is the only marker for a missing value (never `""`)
- Amounts are always floats (no currency symbols, `.` as the decimal point)
- Dates are always ISO `YYYY-MM-DD`
- Line items have one format only
