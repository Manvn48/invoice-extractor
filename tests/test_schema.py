"""Schema tests. Run from the project root:
    .venv\\Scripts\\python.exe -m tests.test_schema
(also works with pytest if you install it later)

Invoices are validated from JSON text (model_validate_json), because that's what
the LLM produces, and because strict dates only accept ISO strings in JSON mode.
"""

import copy
import json

from pydantic import ValidationError

from src.schema import Invoice, check_consistency, to_prompt_schema

# Intra-state (Karnataka -> Karnataka): CGST + SGST at 18%.
# 2 x 1500 + 2000 = 5000 taxable; 9% + 9% = 450 + 450; total 5900.
VALID = {
    "invoice_number": "INV/2024-25/0042",
    "invoice_date": "2024-08-15",
    "seller": {
        "name": "Sharma Electronics Pvt Ltd",
        "gstin": "29ABCDE1234F1Z5",
        "address": "12 MG Road, Bengaluru",
        "state": "Karnataka",
    },
    "buyer": {"name": "Rao Traders", "gstin": "29AAACR5055K1Z4", "address": None, "state": "Karnataka"},
    "place_of_supply": "Karnataka",
    "line_items": [
        {"description": "Laptop charger", "hsn_sac": "8504", "quantity": 2, "unit": "Nos",
         "unit_price": 1500.0, "gst_rate": 18, "taxable_value": 3000.0},
        {"description": "Repair service", "hsn_sac": "998714", "quantity": 1, "unit": None,
         "unit_price": 2000.0, "gst_rate": 18, "taxable_value": 2000.0},
    ],
    "subtotal": 5000.0,
    "tax": {"cgst": 450.0, "sgst": 450.0, "igst": None, "cess": None},
    "round_off": None,
    "total": 5900.0,
}


def modified(path: list, value) -> dict:
    """Copy VALID and set one nested field, e.g. modified(["tax", "sgst"], 400.0)."""
    d = copy.deepcopy(VALID)
    target = d
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return d


def parse(d: dict) -> Invoice:
    return Invoice.model_validate_json(json.dumps(d))


# --- structural: must FAIL parsing. (name, invoice dict, text expected in the error) ---
STRUCTURAL_CASES = [
    ("bad GSTIN", modified(["seller", "gstin"], "29ABCDE1234F1X5"), "GSTIN"),
    ("empty string instead of null", modified(["buyer", "address"], ""), "at least 1 character"),
    ("amount as string", modified(["subtotal"], "5,000.00"), "valid number"),
    ("non-ISO date", modified(["invoice_date"], "15/08/2024"), "date"),
    ("unix timestamp as date (strict)", modified(["invoice_date"], 1723680000), "date"),
    ("unknown field", modified(["vendor"], "x"), "Extra inputs"),
]

# --- consistency: must PARSE fine, but check_consistency reports a problem ---
CONSISTENCY_CASES = [
    ("CGST != SGST", modified(["tax", "sgst"], 400.0), "must equal SGST"),
    ("CGST without SGST", modified(["tax", "sgst"], None), "both be present"),
    ("IGST and CGST together", modified(["tax", "igst"], 900.0), "not both"),
    ("total mismatch", modified(["total"], 6500.0), "subtotal + taxes"),
]


def test_valid_invoice():
    inv = parse(VALID)
    assert inv.tax.total() == 900.0
    assert check_consistency(inv) == []
    # Round trip: JSON out -> JSON in gives the same object (what the eval harness relies on).
    assert Invoice.model_validate_json(inv.model_dump_json()) == inv


def test_structural_errors():
    for name, data, expected in STRUCTURAL_CASES:
        try:
            parse(data)
        except ValidationError as e:
            assert expected in str(e), f"{name}: wrong error:\n{e}"
        else:
            raise AssertionError(f"{name}: should have failed validation")


def test_consistency_errors():
    for name, data, expected in CONSISTENCY_CASES:
        problems = check_consistency(parse(data))  # parsing must succeed
        assert any(expected in p for p in problems), f"{name}: got {problems}"


def test_consistency_skips_missing_values():
    # Inter-state invoice with IGST only, and no total printed -> nothing to complain about.
    d = modified(["tax"], {"cgst": None, "sgst": None, "igst": 900.0, "cess": None})
    d["total"] = None
    assert check_consistency(parse(d)) == []


def test_prompt_schema():
    s = to_prompt_schema()
    assert "gstin" in s and "YYYY-MM-DD" in s
    # Only buyer is a nullable nested object; seller and tax must NOT get the marker.
    assert s.count("}|null") == 1, s


if __name__ == "__main__":
    test_valid_invoice()
    print("valid invoice: parses, consistent, round-trips OK")
    test_structural_errors()
    print(f"structural: all {len(STRUCTURAL_CASES)} bad invoices rejected with the expected error")
    test_consistency_errors()
    print(f"consistency: all {len(CONSISTENCY_CASES)} cases parsed and flagged correctly")
    test_consistency_skips_missing_values()
    print("consistency: missing values are skipped, not flagged")
    test_prompt_schema()
    print("prompt schema: OK")
