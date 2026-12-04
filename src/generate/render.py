"""Step 2 of synthetic data: an LLM (Groq) writes messy invoice TEXT for a label.

The label is the source of truth. The LLM only "prints" the invoice:
it gets the label JSON (nulls removed: those fields aren't on the invoice)
and returns raw text in one of several styles. validate.py later checks that
every label value really appears in the text, so a sloppy render is rejected
instead of becoming a wrong training example.

Usage:
    python -m src.generate.render --list-models        # what's on your account + what we'd pick
    python -m src.generate.render --dry-run --seed 0   # print the prompt, no API call
    python -m src.generate.render --seed 0             # render one invoice
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from src.schema import Invoice

ROOT = Path(__file__).resolve().parents[2]
STYLE_CACHE = ROOT / "data" / "raw" / "winuim_style_examples.json"

TEMPERATURE = 0.9
MAX_TOKENS = 1500
MAX_ATTEMPTS = 6  # per call, for 429 / timeouts / 5xx

# ---------- styles ----------

STYLES: dict[str, str] = {
    "b2b_tax_invoice": "A printed B2B 'TAX INVOICE' from accounting software: header block, "
                       "seller/buyer blocks, an item table with HSN and GST columns, tax summary. "
                       "Do not add the amount in words.",
    "retail_bill": "A small-shop retail bill (kirana / hardware / garment shop) printed from a "
                   "basic billing app: short header, simple item lines, totals at the bottom.",
    "thermal_receipt": "A narrow thermal-printer receipt (~32-40 chars wide): long item names "
                       "wrap onto the next line (never shortened), columns squeezed, dashes as "
                       "separators, everything in caps.",
    "email_body": "The plain-text body of an email from the seller to the buyer that contains "
                  "the invoice details inline (greeting, invoice details, sign-off).",
    "whatsapp": "A WhatsApp message from the shop owner to the customer listing the bill: "
                "informal, line breaks, maybe emojis, short forms.",
    "bad_scan": "Badly scanned OCR output of a printed invoice: table columns broken apart so "
                "numbers appear on separate lines from their labels, some lines merged, "
                "random extra spaces, header and footer text out of order. Values themselves "
                "must stay readable and exact.",
    "hinglish": "Handwritten-style notes typed out in Hinglish (Hindi in Latin script mixed "
                "with English), e.g. 'maal ka bill', 'kul', 'jama', 'baaki' — like a shop "
                "owner's own record.",
    "abbreviated": "A dense invoice using heavy abbreviations everywhere: Qty, Amt, Rs., ₹, /-, "
                   "Inv No., Dt., Tx Val, CGST@9%, Tot, Rnd Off, etc.",
}

# Number and date formats rotate independently of style, so the model can't
# learn "WhatsApp always means Rs 1234/-".
NUMBER_FORMATS = [
    "Indian digit grouping with 2 decimals, e.g. 1,23,456.00",
    "plain numbers without separators, e.g. 123456 or 123456.5",
    "rupee style with Rs and /-, e.g. Rs 1234/- (keep paise if non-zero, e.g. Rs 1234.50)",
    "₹ symbol with Indian grouping, e.g. ₹1,23,456.00",
    "a mix of the above within the same document",
]
DATE_FORMATS = ["DD/MM/YYYY", "DD-MM-YYYY", "DD.MM.YYYY", "DD/MM/YY", "DD-Mon-YYYY (e.g. 15-Aug-2024)",
                "D Month YYYY (e.g. 15 August 2024)", "YYYY-MM-DD"]

SYSTEM_PROMPT = """You generate realistic raw text of Indian GST invoices for a training dataset.
You receive the invoice data as JSON and output ONLY the invoice text, exactly as it would appear
(as printed, typed or OCR-extracted). No explanations, no markdown, no code fences.

Hard rules:
1. Every value in the JSON must appear in the text: every name, address, GSTIN, number, date,
   HSN/SAC code, rate and amount. You may change the FORMAT of numbers and dates as instructed,
   but never the value (12.5 may become 12.50, never 13).
2. Invent NO new values: no extra items, amounts, phone numbers, bank details, IDs, dates or
   names that aren't in the JSON. Generic words ("Thank you", "Visit again", "E&OE") are fine.
3. Fields missing from the JSON are not on this invoice: don't write them, not even as blanks.
4. GSTINs, HSN/SAC codes and invoice numbers must be copied character-for-character.
"""


def build_messages(invoice: Invoice, style: str, rng: random.Random, examples: list[str]) -> list[dict]:
    label = invoice.model_dump(mode="json", exclude_none=True)
    label.pop("currency", None)  # always INR; not something an invoice "prints"
    shots = "\n\n".join(f"--- example {i + 1} ---\n{ex}" for i, ex in enumerate(examples))
    user = f"""Style: {STYLES[style]}
Number format: {rng.choice(NUMBER_FORMATS)}
Date format: {rng.choice(DATE_FORMATS)}

For reference, here is what messy real-world OCR text looks like. Copy only the STYLE
(line breaks, broken columns, OCR noise), NOT the content, currency or layout details:

{shots}

Invoice data (JSON):
{json.dumps(label, ensure_ascii=False, separators=(",", ":"))}

Write the invoice text now."""
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


# ---------- Winuim style examples (cached) ----------

def load_style_examples(pool_size: int = 30) -> list[str]:
    """A pool of short, messy OCR texts from Winuim/invoice-sft-dataset, cached in data/raw/."""
    if STYLE_CACHE.exists():
        return json.loads(STYLE_CACHE.read_text(encoding="utf-8"))

    from itertools import islice

    from datasets import load_dataset  # imported lazily: slow, and only needed once

    prefix = "Extract structured data from this OCR text:"
    pool = []
    ds = load_dataset("Winuim/invoice-sft-dataset", split="train", streaming=True)
    for rec in islice(ds, 500):
        text = next(t["content"] for t in rec["messages"] if t["role"] == "user")
        text = text.removeprefix(prefix).strip()
        if 250 <= len(text) <= 800:  # short enough to keep the prompt cheap
            pool.append(text)
        if len(pool) >= pool_size:
            break
    STYLE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    STYLE_CACHE.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
    return pool


# ---------- Groq client + model choice ----------

def get_client():
    from groq import Groq

    load_dotenv(ROOT / ".env")
    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("GROQ_API_KEY not set: create .env in the project root with GROQ_API_KEY=...")
    # max_retries=0: we do our own backoff below, so retries are visible and counted.
    return Groq(timeout=60, max_retries=0)


def _version(model_id: str) -> tuple:
    """'llama-3.3-70b-versatile' -> (3, 3). Used to prefer the newest Llama."""
    m = re.search(r"llama-?(\d+)(?:\.(\d+))?", model_id)
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)


# Model ids that aren't general text-chat models (audio, TTS, safety classifiers).
_NON_CHAT = ("guard", "safeguard", "whisper", "orpheus", "tts", "playai")


def _params_b(model_id: str) -> float:
    """'openai/gpt-oss-120b' -> 120.0 (parameter count in billions, 0 if not in the id)."""
    m = re.search(r"(\d+(?:\.\d+)?)b\b", model_id.lower())
    return float(m.group(1)) if m else 0.0


def pick_model(client) -> tuple[str, list[str]]:
    """Strongest 70B-class Llama on this account; if there is none, the largest chat model.

    GROQ_MODEL env var overrides. Nothing is hardcoded: the choice is made from
    the live model list, so it adapts when Groq adds or retires models.
    """
    ids = sorted(m.id for m in client.models.list().data)
    if override := os.getenv("GROQ_MODEL"):
        if override not in ids:
            raise SystemExit(f"GROQ_MODEL={override!r} not available. Models: {ids}")
        return override, ids
    chat = [i for i in ids if not any(x in i.lower() for x in _NON_CHAT)]
    llama70 = [i for i in chat if "llama" in i.lower() and _params_b(i) >= 65]
    if llama70:
        # newest Llama version first; among equals prefer general-purpose 'versatile' variants
        return max(llama70, key=lambda i: (_version(i), "versatile" in i)), ids
    if not chat:
        raise SystemExit(f"No chat model on this account. Available: {ids}")
    best = max(chat, key=_params_b)
    print(f"  note: no 70B-class Llama on this account; falling back to the largest chat model: {best}")
    return best, ids


def _model_kwargs(model: str) -> dict:
    """gpt-oss models reason before answering; keep that short so max_tokens goes to the text."""
    return {"reasoning_effort": "low"} if "gpt-oss" in model else {}


# ---------- render with backoff ----------

@dataclass
class RenderResult:
    text: str
    style: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    retries: int


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text.strip()


def render(client, model: str, invoice: Invoice, style: str, rng: random.Random,
           examples_pool: list[str]) -> RenderResult:
    import groq

    examples = rng.sample(examples_pool, k=2)
    messages = build_messages(invoice, style, rng, examples)
    retries = 0
    for attempt in range(MAX_ATTEMPTS):
        try:
            resp = client.chat.completions.create(
                model=model, messages=messages, temperature=TEMPERATURE, max_tokens=MAX_TOKENS,
                **_model_kwargs(model),
            )
            choice = resp.choices[0]
            if choice.finish_reason == "length":
                print(f"  warning: hit max_tokens={MAX_TOKENS}; text may be cut off")
            return RenderResult(
                text=_strip_fences(choice.message.content or ""),
                style=style, model=model,
                prompt_tokens=resp.usage.prompt_tokens,
                completion_tokens=resp.usage.completion_tokens,
                retries=retries,
            )
        except (groq.RateLimitError, groq.APITimeoutError, groq.APIConnectionError,
                groq.InternalServerError) as e:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            # Exponential backoff with jitter: ~2, 4, 8, 16, 32s (capped at 60).
            # On 429, honour the server's retry-after header if it's longer.
            wait = min(60, 2 ** (attempt + 1)) + rng.uniform(0, 1)
            if isinstance(e, groq.RateLimitError):
                retry_after = e.response.headers.get("retry-after")
                if retry_after:
                    wait = max(wait, float(retry_after))
            print(f"  [{type(e).__name__}] retry {attempt + 1}/{MAX_ATTEMPTS - 1} in {wait:.1f}s")
            time.sleep(wait)
            retries += 1
    raise RuntimeError("unreachable")


# ---------- CLI ----------

if __name__ == "__main__":
    import sys

    from src.generate.labels import make_invoice

    # Windows consoles default to cp1252, which can't print ₹ -> force UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--style", choices=list(STYLES))
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print the prompt, don't call the API")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    style = args.style or list(STYLES)[args.seed % len(STYLES)]
    pool = load_style_examples()
    inv = make_invoice(args.seed)

    if args.dry_run:
        for m in build_messages(inv, style, rng, rng.sample(pool, k=2)):
            print(f"===== {m['role']} =====\n{m['content']}\n")
        raise SystemExit

    client = get_client()
    model, ids = pick_model(client)
    print("models on account:", ids)
    print("picked:", model)
    if args.list_models:
        raise SystemExit

    r = render(client, model, inv, style, rng, pool)
    print(f"\n===== style={r.style}  tokens={r.prompt_tokens}+{r.completion_tokens}  retries={r.retries} =====")
    print(r.text)
