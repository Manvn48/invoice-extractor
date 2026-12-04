"""Step 1 of synthetic data: build ground-truth labels in code (no LLM).

Labels are made FIRST, from code, so they are correct by construction:
every amount is computed, every GSTIN has a real checksum, and every label
passes check_consistency(). The LLM (render.py) only writes text for a label;
it never decides what the right answer is.

make_invoice(seed) is deterministic: same seed -> same invoice, regardless
of call order (each call reseeds its own RNG and Faker).

Two rate regimes (see catalog.py): ~60% of invoices are dated before
22 Sep 2025 and use the old 0/5/12/18/28% slabs (+ compensation cess);
~40% are dated on/after it and use the GST 2.0 slabs (0/5/18/40%, no cess).
The invoice date decides the regime, so the label is always consistent.
"""

from __future__ import annotations

import random
import string
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from faker import Faker

from src.generate.catalog import CATALOG, GST2_DATE_ISO, rate_for
from src.schema import Invoice, LineItem, Party, Tax, check_consistency, gstin_check_char, is_valid_gstin

# ---------- reference data ----------

# GST state code -> (state name, sample cities, first digit of PIN code, weight).
# 25 (old Daman & Diu) and 28 (old Andhra Pradesh) are legacy codes, so they're left out.
# Weights roughly follow business activity, so Maharashtra appears more often than Lakshadweep.
STATES: dict[str, tuple[str, list[str], str, int]] = {
    "01": ("Jammu and Kashmir", ["Srinagar", "Jammu"], "1", 1),
    "02": ("Himachal Pradesh", ["Shimla", "Solan", "Baddi"], "1", 1),
    "03": ("Punjab", ["Ludhiana", "Amritsar", "Jalandhar"], "1", 3),
    "04": ("Chandigarh", ["Chandigarh"], "1", 1),
    "05": ("Uttarakhand", ["Dehradun", "Haridwar", "Rudrapur"], "2", 1),
    "06": ("Haryana", ["Gurugram", "Faridabad", "Panipat"], "1", 4),
    "07": ("Delhi", ["New Delhi", "Delhi"], "1", 6),
    "08": ("Rajasthan", ["Jaipur", "Jodhpur", "Udaipur"], "3", 3),
    "09": ("Uttar Pradesh", ["Lucknow", "Noida", "Kanpur", "Agra"], "2", 5),
    "10": ("Bihar", ["Patna", "Gaya", "Muzaffarpur"], "8", 2),
    "11": ("Sikkim", ["Gangtok"], "7", 1),
    "12": ("Arunachal Pradesh", ["Itanagar"], "7", 1),
    "13": ("Nagaland", ["Kohima", "Dimapur"], "7", 1),
    "14": ("Manipur", ["Imphal"], "7", 1),
    "15": ("Mizoram", ["Aizawl"], "7", 1),
    "16": ("Tripura", ["Agartala"], "7", 1),
    "17": ("Meghalaya", ["Shillong"], "7", 1),
    "18": ("Assam", ["Guwahati", "Dibrugarh"], "7", 2),
    "19": ("West Bengal", ["Kolkata", "Howrah", "Siliguri"], "7", 4),
    "20": ("Jharkhand", ["Ranchi", "Jamshedpur", "Dhanbad"], "8", 2),
    "21": ("Odisha", ["Bhubaneswar", "Cuttack"], "7", 2),
    "22": ("Chhattisgarh", ["Raipur", "Bhilai"], "4", 2),
    "23": ("Madhya Pradesh", ["Indore", "Bhopal", "Jabalpur"], "4", 3),
    "24": ("Gujarat", ["Ahmedabad", "Surat", "Vadodara", "Rajkot"], "3", 6),
    "26": ("Dadra and Nagar Haveli and Daman and Diu", ["Silvassa", "Daman"], "3", 1),
    "27": ("Maharashtra", ["Mumbai", "Pune", "Nagpur", "Thane", "Nashik"], "4", 8),
    "29": ("Karnataka", ["Bengaluru", "Mysuru", "Hubballi", "Mangaluru"], "5", 6),
    "30": ("Goa", ["Panaji", "Margao"], "4", 1),
    "31": ("Lakshadweep", ["Kavaratti"], "6", 1),
    "32": ("Kerala", ["Kochi", "Thiruvananthapuram", "Kozhikode", "Thrissur"], "6", 3),
    "33": ("Tamil Nadu", ["Chennai", "Coimbatore", "Madurai", "Tiruppur"], "6", 6),
    "34": ("Puducherry", ["Puducherry"], "6", 1),
    "35": ("Andaman and Nicobar Islands", ["Port Blair"], "7", 1),
    "36": ("Telangana", ["Hyderabad", "Warangal", "Secunderabad"], "5", 5),
    "37": ("Andhra Pradesh", ["Visakhapatnam", "Vijayawada", "Guntur"], "5", 3),
    "38": ("Ladakh", ["Leh"], "1", 1),
}

# Business-name patterns per category (surname from Faker goes in {}).
NAME_PATTERNS = {
    "electronics": ["{} Electronics", "{} Digital World", "{} Home Appliances Pvt Ltd", "Shree {} Appliances"],
    "computers": ["{} Computers", "{} Infosystems", "{} IT Solutions Pvt Ltd", "{} Systems & Peripherals"],
    "building_materials": ["{} Building Materials", "{} Steel & Cement Co.", "{} Tiles & Sanitary", "{} Plywood House"],
    "hardware": ["{} Hardware Stores", "{} Electricals & Hardware", "{} Traders", "{} Tools Pvt Ltd"],
    "textiles": ["{} Textiles", "{} Fabrics Pvt Ltd", "{} Silk House", "{} Handloom Emporium"],
    "apparel": ["{} Garments", "{} Fashions", "{} Footwear", "{} Collection", "{} Readymade Store"],
    "groceries": ["{} Kirana Store", "{} Provision Stores", "{} General Stores", "{} Supermart"],
    "packaged_food": ["{} Foods Pvt Ltd", "{} Distributors", "{} Super Bazaar", "{} FMCG Agencies"],
    "personal_care": ["{} Cosmetics", "{} General Stores", "{} Agencies", "{} Mart"],
    "stationery": ["{} Stationers", "{} Book Depot", "{} Office Supplies", "{} Paper Mart"],
    "pharma_medical": ["{} Medical Stores", "{} Pharma", "{} Chemists & Druggists", "{} Opticals & Surgicals"],
    "home_kitchen": ["{} Steel Emporium", "{} Furniture", "{} Home Needs", "{} Crockery House"],
    "automotive": ["{} Auto Parts", "{} Tyres", "{} Motors", "{} Automobiles Pvt Ltd"],
    "agriculture": ["{} Agro Agencies", "{} Krishi Kendra", "{} Fertilizers & Seeds", "{} Agro Industries"],
    "services": ["{} Technologies Pvt Ltd", "{} Consultants LLP", "{} Infotech", "{} Logistics", "{} & Associates"],
}
assert set(NAME_PATTERNS) == set(CATALOG), "every catalog category needs seller name patterns"
BUYER_PATTERNS = ["{} Enterprises", "{} Industries Ltd", "{} & Sons", "{} Agencies", "{} Pvt Ltd", "{} Corporation"]

# Categories where walk-in retail (B2C) is common.
RETAIL_HEAVY = {"electronics", "textiles", "apparel", "groceries", "packaged_food", "personal_care",
                "stationery", "pharma_medical", "home_kitchen", "automotive", "agriculture"}

# Dates: ~60% under the old rate schedules, ~40% under GST 2.0 (from 22 Sep 2025).
OLD_START, OLD_END = date(2023, 4, 1), date(2025, 9, 21)
NEW_START, NEW_END = date.fromisoformat(GST2_DATE_ISO), date(2026, 11, 30)
NEW_REGIME_SHARE = 0.40

NULL_RATE = 0.15  # share of optional fields set to null ("not printed on this invoice")


# ---------- helpers ----------

_fake = Faker("en_IN")


def _money(x: float) -> float:
    """Round to paise with ROUND_HALF_UP (Python's round() rounds 0.125 -> 0.12)."""
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _make_gstin(rng: random.Random, state_code: str, name: str, entity: str) -> str:
    """State code + PAN (5 letters, 4 digits, letter) + entity no. + 'Z' + checksum.

    PAN's 4th letter is the holder type (C=company, F=firm, P=person) and the 5th is
    the first letter of the name, like real PANs.
    """
    letters = string.ascii_uppercase
    first = name.strip()[0].upper() if name.strip()[0].isalpha() else rng.choice(letters)
    pan = (
        "".join(rng.choices(letters, k=3)) + entity + first
        + "".join(rng.choices(string.digits, k=4)) + rng.choice(letters)
    )
    entity_no = rng.choices("123", weights=[85, 12, 3])[0]  # most businesses: 1st registration
    first14 = state_code + pan + entity_no + "Z"
    return first14 + gstin_check_char(first14)


def _address(rng: random.Random, state_code: str) -> str:
    name, cities, pin_digit, _ = STATES[state_code]
    pin = pin_digit + "".join(rng.choices(string.digits, k=5))
    street = _fake.street_address().replace("\n", ", ")  # Faker sometimes returns 2 lines
    return f"{street}, {rng.choice(cities)}, {name} - {pin}"


def _pick_state(rng: random.Random, exclude: str | None = None) -> str:
    codes = [c for c in STATES if c != exclude]
    return rng.choices(codes, weights=[STATES[c][3] for c in codes])[0]


def _invoice_number(rng: random.Random, d: date, name: str) -> str:
    fy = d.year if d.month >= 4 else d.year - 1  # Indian financial year starts 1 April
    fy_long, fy_short = f"{fy}-{(fy + 1) % 100:02d}", f"{fy % 100:02d}{(fy + 1) % 100:02d}"
    n = rng.randint(1, 4999)
    prefix = "".join(w[0] for w in name.split()[:2]).upper()
    return rng.choice([
        f"INV/{fy_long}/{n:04d}", f"TI/{fy_long}/{n}", f"{prefix}-{fy_short}-{n:04d}",
        f"GST/{n}", f"{n}", f"BILL-{n:05d}", f"{prefix}/{n:03d}/{fy_long}",
    ])


def _printed_hsn(rng: random.Random, code: str) -> str:
    """Invoices print goods HSN at 4, 6 or 8 digits (small businesses often use 4).
    SAC codes (services, 99xxxx) are always 6 digits."""
    if code.startswith("99") or len(code) == 4:
        return code
    return code[: rng.choices([4, 6, 8], weights=[35, 15, 50])[0]]


def _maybe_null(rng: random.Random, value):
    return None if rng.random() < NULL_RATE else value


# ---------- main ----------


def make_invoice(seed: int) -> Invoice:
    """Deterministic ground-truth label for this seed."""
    return _build(seed)[0]


def _build(seed: int) -> tuple[Invoice, dict]:
    """make_invoice + generation metadata (category, regime) that isn't in the label."""
    rng = random.Random(seed)
    _fake.seed_instance(seed)

    category = rng.choice(list(CATALOG))
    b2c = rng.random() < (0.5 if category in RETAIL_HEAVY else 0.1)

    # --- seller ---
    seller_state = _pick_state(rng)
    seller_name = rng.choice(NAME_PATTERNS[category]).format(_fake.last_name())
    entity = "C" if ("Pvt" in seller_name or "Ltd" in seller_name) else rng.choice("FP")
    seller = Party(
        name=seller_name,
        gstin=_maybe_null(rng, _make_gstin(rng, seller_state, seller_name, entity)),
        address=_maybe_null(rng, _address(rng, seller_state)),
        state=_maybe_null(rng, STATES[seller_state][0]),
    )

    # --- buyer: B2B (has GSTIN) or B2C (no GSTIN, sometimes no buyer at all) ---
    inter_state = rng.random() < (0.1 if b2c else 0.35)
    buyer_state = _pick_state(rng, exclude=seller_state) if inter_state else seller_state
    if b2c and rng.random() < 0.3:
        buyer = None  # walk-in customer: no buyer details printed
    elif b2c:
        buyer = Party(
            name=_fake.name(),
            gstin=None,
            address=_maybe_null(rng, _address(rng, buyer_state)) if rng.random() < 0.5 else None,
            state=_maybe_null(rng, STATES[buyer_state][0]),
        )
    else:
        buyer_name = rng.choice(BUYER_PATTERNS).format(_fake.last_name())
        buyer = Party(
            name=buyer_name,
            gstin=_make_gstin(rng, buyer_state, buyer_name, "C" if "Ltd" in buyer_name else rng.choice("FP")),
            address=_maybe_null(rng, _address(rng, buyer_state)),
            state=_maybe_null(rng, STATES[buyer_state][0]),
        )

    # --- date decides the rate regime ---
    new_regime = rng.random() < NEW_REGIME_SHARE
    start, end = (NEW_START, NEW_END) if new_regime else (OLD_START, OLD_END)
    inv_date = start + timedelta(days=rng.randint(0, (end - start).days))

    # --- line items: 1-8, uniform (every category has >= 8 products) ---
    n_items = rng.randint(1, 8)
    products = rng.sample(CATALOG[category], k=n_items)
    items, cgst, sgst, igst, cess = [], 0.0, 0.0, 0.0, 0.0
    for prod in products:
        unit, lo, hi = prod.unit, prod.lo, prod.hi
        if unit in ("Kg", "Mtr", "Ltr"):
            qty = rng.choice([0.5, 1, 1.5, 2, 2.5, 5, 10, 25, 50])
        elif unit is None:
            qty = 1  # lump-sum service
        else:
            qty = rng.choices([1, 2, 3, 4, 5, 6, 10, 12, 20, 50], weights=[30, 20, 10, 8, 8, 5, 8, 4, 4, 3])[0]
        price = _money(rng.uniform(lo, hi))
        if hi >= 1000:
            price = float(round(price))  # bigger tickets are usually whole rupees
        taxable = _money(qty * price)
        rate = rate_for(prod, price, new_regime)
        cess_rate = 0.0 if new_regime else prod.cess_old  # GST 2.0 dropped compensation cess here

        if inter_state:
            igst += _money(taxable * rate / 100)
        else:
            half = _money(taxable * rate / 200)  # same value for both -> CGST == SGST exactly
            cgst += half
            sgst += half
        cess += _money(taxable * cess_rate / 100)

        items.append(LineItem(
            description=prod.description,
            hsn_sac=_maybe_null(rng, _printed_hsn(rng, prod.hsn_sac)),
            quantity=float(qty),
            unit=_maybe_null(rng, unit) if unit else None,
            unit_price=price,
            gst_rate=_maybe_null(rng, float(rate)),
            taxable_value=taxable,
        ))

    # --- totals ---
    subtotal = _money(sum(i.taxable_value for i in items))
    tax = Tax(
        cgst=None if inter_state else _money(cgst),
        sgst=None if inter_state else _money(sgst),
        igst=_money(igst) if inter_state else None,
        cess=_money(cess) if cess else None,
    )
    exact = _money(subtotal + tax.total())
    total = float(Decimal(str(exact)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    round_off = _money(total - exact)

    invoice = Invoice(
        invoice_number=_maybe_null(rng, _invoice_number(rng, inv_date, seller_name)),
        invoice_date=_maybe_null(rng, inv_date),
        seller=seller,
        buyer=buyer,
        # Place of supply = buyer's state (seller's state for a walk-in customer).
        place_of_supply=_maybe_null(rng, STATES[buyer_state][0]),
        line_items=items,
        subtotal=_maybe_null(rng, subtotal),
        tax=tax,
        round_off=_maybe_null(rng, round_off) if round_off else None,
        total=total,
    )

    # Labels must be correct by construction; fail loudly if the generator has a bug.
    problems = check_consistency(invoice)
    assert not problems, f"seed {seed}: {problems}"
    return invoice, {"category": category, "new_regime": new_regime}


def self_check(n: int = 2000) -> dict:
    """Generate n labels, verify the invariants, and return the mix."""
    from collections import Counter

    by_desc = {p.description: p for ps in CATALOG.values() for p in ps}
    assert len(by_desc) == sum(map(len, CATALOG.values())), "descriptions must be unique"
    gst2 = date.fromisoformat(GST2_DATE_ISO)

    c = Counter()
    n_items, categories, rates = Counter(), Counter(), {"old": Counter(), "new": Counter()}
    for seed in range(n):
        inv, meta = _build(seed)
        assert make_invoice(seed) == inv, "not deterministic"
        # Structural validity via JSON (the path the eval harness uses), and no stray newlines.
        dumped = inv.model_dump_json()
        assert Invoice.model_validate_json(dumped) == inv
        assert "\\n" not in dumped, f"seed {seed}: newline in a field"
        for party in (inv.seller, inv.buyer):
            if party and party.gstin:
                assert is_valid_gstin(party.gstin), party.gstin
                # GSTIN state code must match the party's state (when printed)
                if party.state:
                    assert STATES[party.gstin[:2]][0] == party.state, (party.gstin, party.state)

        # Each item's rate must match the catalog for this invoice's regime.
        rng_date = meta["new_regime"]
        regime = "new" if rng_date else "old"
        if inv.invoice_date:
            assert (inv.invoice_date >= gst2) == rng_date, (seed, inv.invoice_date)
        for it in inv.line_items:
            p = by_desc[it.description]
            assert p.hsn_sac.startswith(it.hsn_sac or ""), (it.hsn_sac, p.hsn_sac)
            expected = rate_for(p, it.unit_price, rng_date)
            if it.gst_rate is not None:
                assert it.gst_rate == expected, (seed, it.description, it.gst_rate, expected)
            rates[regime][expected] += 1
            banned = {12.0, 28.0} if rng_date else {40.0}
            assert expected not in banned, (seed, it.description, expected, regime)
        if rng_date:
            assert inv.tax.cess is None, f"seed {seed}: cess under GST 2.0"

        categories[meta["category"]] += 1
        n_items[len(inv.line_items)] += 1
        c["new_regime"] += rng_date
        c["b2c"] += inv.buyer is None or inv.buyer.gstin is None
        c["no_buyer"] += inv.buyer is None
        c["inter_state"] += inv.tax.igst is not None
        c["cess"] += inv.tax.cess is not None

    pct = lambda k: f"{c[k] / n:.0%}"
    return {
        "invoices": n,
        "GST 2.0 (>= 22 Sep 2025)": pct("new_regime"),
        "B2C": pct("b2c"), "no buyer": pct("no_buyer"),
        "inter-state (IGST)": pct("inter_state"), "with cess": pct("cess"),
        "items per invoice": dict(sorted(n_items.items())),
        "categories": dict(categories.most_common()),
        "line rates, old regime": {f"{k:g}%": v for k, v in sorted(rates["old"].items())},
        "line rates, GST 2.0": {f"{k:g}%": v for k, v in sorted(rates["new"].items())},
    }


if __name__ == "__main__":
    for seed in (0, 1, 2):
        print(f"===== seed {seed} =====")
        print(make_invoice(seed).model_dump_json(indent=1))
    import json

    print("\nself-check over 2000 seeds (all invariants passed):")
    print(json.dumps(self_check(2000), indent=1, ensure_ascii=False))
