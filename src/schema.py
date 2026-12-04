"""Target JSON schema for Indian GST invoice extraction.

This one file is the "contract" for the whole project:
- synthetic data generation builds labels from these models
- the fine-tuned model is prompted with to_prompt_schema()
- the eval harness measures two separate things:
    1. structural validity:  Invoice.model_validate_json(output) succeeds
    2. consistency:          check_consistency(inv) returns no problems

Rules (from notes/data.md):
- null is the ONLY marker for a missing value (empty strings are rejected)
- amounts are floats (no "$1,234.50" strings)
- dates are ISO YYYY-MM-DD
- one line-item format

The models below are STRUCTURAL ONLY (types, formats, required keys).
Arithmetic and GST business rules live in check_consistency(), so an
extraction can be "well-formed but wrong" instead of simply failing to parse.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

# ---------- reusable field types ----------

# Non-empty, whitespace-trimmed string. "" or "   " fails -> forces null for missing.
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

# strict=True: reject numeric strings like "1234.50" (ints like 5 are still accepted as 5.0).
Amount = Annotated[float, Field(strict=True, ge=0)]
SignedAmount = Annotated[float, Field(strict=True)]  # round-off can be negative

# strict date: from JSON only "YYYY-MM-DD" is accepted (lax mode would also take
# unix timestamps like 1723680000 or "2024-08-15T00:00:00"). From Python code you
# must pass a datetime.date object, not a string.
StrictDate = Annotated[date, Field(strict=True)]

# GSTIN: 2-digit state code + 10-char PAN + entity no. + 'Z' + check char. e.g. 29ABCDE1234F1Z5
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    """Official GSTIN checksum (15th char): Luhn mod-36 over the first 14 chars.

    Not enforced in Party (an OCR typo shouldn't make the whole extraction
    unparseable); used by the label generator and available to the eval harness.
    """
    total = 0
    for i, ch in enumerate(first14):
        product = _GSTIN_CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36]


def is_valid_gstin(gstin: str) -> bool:
    """Format AND checksum, i.e. what a real GSTIN validator checks."""
    return bool(GSTIN_RE.match(gstin)) and gstin_check_char(gstin[:14]) == gstin[14]


# HSN (goods) is 4/6/8 digits; SAC (services) is 6 digits starting with 99.
HSN_SAC_RE = re.compile(r"^\d{4}(\d{2}){0,2}$")

# Rupee tolerance for the total check: covers GST round-off (always < ₹1).
TOTAL_TOLERANCE = 1.0
# Tolerance for CGST == SGST (paise-level rounding).
TAX_PAIR_TOLERANCE = 0.01


class _Strict(BaseModel):
    # extra="forbid": unknown keys are an error, so the model can't invent fields.
    model_config = ConfigDict(extra="forbid")


# ---------- models (structural only) ----------


class Party(_Strict):
    """Seller (supplier) or buyer (recipient)."""

    name: Text | None
    gstin: Text | None = None
    address: Text | None = None
    state: Text | None = None  # state name as printed, e.g. "Karnataka"

    @field_validator("gstin")
    @classmethod
    def check_gstin(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.replace(" ", "").upper()  # OCR often adds spaces / lowercase
        if not GSTIN_RE.match(v):
            raise ValueError(f"invalid GSTIN format: {v!r}")
        return v


class LineItem(_Strict):
    """One row of the item table. Exactly one format for all invoices."""

    description: Text
    hsn_sac: Text | None = None
    quantity: Amount | None = None
    unit: Text | None = None  # "Nos", "Kg", "Hrs", ...
    unit_price: Amount | None = None
    gst_rate: Amount | None = None  # percent: 0, 5, 12, 18, 28
    taxable_value: Amount | None = None  # line amount BEFORE tax

    @field_validator("hsn_sac")
    @classmethod
    def check_hsn_sac(cls, v: str | None) -> str | None:
        if v is not None and not HSN_SAC_RE.match(v):
            raise ValueError(f"HSN/SAC must be 4, 6 or 8 digits: {v!r}")
        return v


class Tax(_Strict):
    """Invoice-level GST totals (amounts in rupees, not rates)."""

    cgst: Amount | None = None
    # UTGST (Union Territory GST, e.g. Chandigarh, Ladakh) replaces SGST in union
    # territories without a legislature. It plays the same role, so it is mapped to sgst.
    sgst: Amount | None = None
    igst: Amount | None = None
    cess: Amount | None = None

    def total(self) -> float:
        return sum(x or 0.0 for x in (self.cgst, self.sgst, self.igst, self.cess))


class Invoice(_Strict):
    invoice_number: Text | None
    invoice_date: StrictDate | None  # serialized as "YYYY-MM-DD"
    seller: Party
    buyer: Party | None = None
    place_of_supply: Text | None = None  # state name, e.g. "Karnataka"
    currency: Text = "INR"
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: Amount | None = None  # total taxable value (before tax)
    tax: Tax = Field(default_factory=Tax)
    round_off: SignedAmount | None = None
    total: Amount | None = None  # grand total payable


# ---------- consistency checks (business rules) ----------


def check_consistency(inv: Invoice) -> list[str]:
    """Return a list of GST / arithmetic problems. Empty list = consistent.

    Rules that need a missing value are skipped, not failed: null means
    "not on the invoice", and that's not an inconsistency.
    """
    problems: list[str] = []
    t = inv.tax

    # Intra-state supply: CGST and SGST (or UTGST) always come as an equal pair.
    if (t.cgst is None) != (t.sgst is None):
        problems.append("CGST and SGST must both be present or both null")
    elif t.cgst is not None and abs(t.cgst - t.sgst) > TAX_PAIR_TOLERANCE:
        problems.append(f"CGST ({t.cgst}) must equal SGST ({t.sgst})")

    # Inter-state supply uses IGST instead; never both on one invoice.
    if t.igst is not None and (t.cgst is not None or t.sgst is not None):
        problems.append("an invoice has either IGST or CGST+SGST, not both")

    # subtotal + taxes + round_off ≈ total
    if inv.subtotal is not None and inv.total is not None:
        expected = inv.subtotal + t.total() + (inv.round_off or 0.0)
        if abs(expected - inv.total) > TOTAL_TOLERANCE:
            problems.append(
                f"subtotal + taxes + round_off = {expected:.2f}, but total = {inv.total:.2f}"
            )

    return problems


# ---------- prompt helper ----------


@dataclass
class _Nullable:
    """Marks a nested object/array that may be null as a whole (e.g. buyer)."""

    inner: Any


def _skeleton(node: dict, defs: dict):
    """Turn a JSON-schema node into a compact example like "number|null"."""
    if "$ref" in node:
        return _skeleton(defs[node["$ref"].split("/")[-1]], defs)
    if "anyOf" in node:  # Optional[X] -> X|null
        parts = [_skeleton(n, defs) for n in node["anyOf"]]
        non_null = [p for p in parts if p != "null"]
        nullable = len(non_null) < len(parts)
        if len(non_null) == 1 and isinstance(non_null[0], (dict, list)):
            # nested object/array: show its shape, and mark it if the whole thing may be null
            return _Nullable(non_null[0]) if nullable else non_null[0]
        return "|".join(str(p) for p in parts)
    t = node.get("type")
    if t == "object":
        return {k: _skeleton(v, defs) for k, v in node["properties"].items()}
    if t == "array":
        return [_skeleton(node["items"], defs)]
    if node.get("format") == "date":
        return "YYYY-MM-DD"
    return t


def _render(node, level: int = 0) -> str:
    """Render the skeleton like JSON, but nullable objects get a trailing `|null`.

    Plain json.dumps can't express "this object or null", so this is a tiny
    custom pretty-printer. The result reads as a type description, not strict JSON.
    """
    pad, inner = " " * level, " " * (level + 1)
    if isinstance(node, _Nullable):
        return _render(node.inner, level) + "|null"
    if isinstance(node, dict):
        rows = [f"{inner}{json.dumps(k)}: {_render(v, level + 1)}" for k, v in node.items()]
        return "{\n" + ",\n".join(rows) + "\n" + pad + "}"
    if isinstance(node, list):
        return "[\n" + inner + _render(node[0], level + 1) + "\n" + pad + "]"
    return json.dumps(node)


def to_prompt_schema() -> str:
    """Compact type skeleton of Invoice for LLM prompts (far fewer tokens than full JSON Schema)."""
    schema = Invoice.model_json_schema()
    return _render(_skeleton(schema, schema.get("$defs", {})))


if __name__ == "__main__":
    print(to_prompt_schema())
