"""Synthetic invoice extraction and review-only product suggestions."""

import hashlib
import hmac
import os
import re
import unicodedata
from decimal import Decimal
from typing import TypedDict

from rapidfuzz import fuzz, utils

# Gate 3 observed this result from gemini-3.5-flash-lite on 12 December 2026.
# Keep it bound to the exact invoice bytes, independently of the test oracle.
_REPLAY_SHA256 = "2b5722651faf1d6332bf40de6e5d601cbbe3939e8db72a5f10758e932f4ebf03"
_REPLAY_JSON = """{
    "supplier": "Sample Grain Supply",
    "invoice_number": "SYN-1042",
    "invoice_date": "2026-12-10",
    "lines": [
        {"label": "Rice 1 kg", "quantity": 2, "unit_price_paise": 7000},
        {"label": "Lentils 500 g", "quantity": 3, "unit_price_paise": 4500}
    ],
    "total_paise": 27500
}"""

_NET_MEASURE = re.compile(r"(?<![\w.,])([0-9]+(?:\.[0-9]+)?)\s*(kg|g|ml|l)\b")
_COMPOUND_PREFIX = re.compile(r"(?:\d\s*(?:x|×|\*|/)|[+/,])\s*$")


class InvoiceAIError(Exception):
    def __init__(self, status_code: int, code: str):
        super().__init__(code)
        self.status_code = status_code
        self.code = code


def extract_sample(operator_token: str | None) -> tuple[str, dict]:
    from app import ai_probe

    if operator_token is None:
        if hashlib.sha256(ai_probe.synthetic_invoice_pdf()).hexdigest() != _REPLAY_SHA256:
            raise InvoiceAIError(503, "invoice_replay_unavailable")
        invoice = ai_probe.Invoice.model_validate_json(_REPLAY_JSON)
        return "verified_replay", invoice.model_dump(mode="json")

    operator_secret = os.environ.get("INVOICE_OPERATOR_TOKEN", "")
    has_match = hmac.compare_digest(operator_token.encode(), operator_secret.encode())
    if len(operator_secret) < 32 or not has_match:
        raise InvoiceAIError(403, "invoice_operator_required")

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "").strip()
    if not api_key or not re.fullmatch(r"(?:models/)?gemini-[a-zA-Z0-9._-]+", model):
        raise InvoiceAIError(503, "invoice_gemini_unconfigured")

    result = ai_probe.run_probe(api_key=api_key, model=model)
    if result["status"] != "pass":
        raise InvoiceAIError(503, "invoice_gemini_unavailable")
    return "live_gemini", result["extraction"]


class MatchProduct(TypedDict):
    sku: str
    label: str
    packUnits: int


class MatchCandidate(TypedDict):
    sku: str
    label: str
    score: float


def parse_pack(label: str) -> tuple[str, str, Decimal] | None:
    normalized = unicodedata.normalize("NFKC", label).casefold().strip()
    measures = list(_NET_MEASURE.finditer(normalized))
    if len(measures) != 1:
        return None

    measure = measures[0]
    name = normalized[: measure.start()].rstrip()
    if normalized[measure.end() :].strip(" .") or _COMPOUND_PREFIX.search(name):
        return None

    name = utils.default_process(name)
    if not name:
        return None

    quantity = Decimal(measure[1])
    if quantity <= 0:
        return None

    unit = measure[2]
    dimension = "mass" if unit in {"kg", "g"} else "volume"
    base_amount = quantity * 1000 if unit in {"kg", "l"} else quantity
    return name, dimension, base_amount


def suggest_matches(label: str, products: list[MatchProduct]) -> list[MatchCandidate]:
    invoice_pack = parse_pack(label)
    if invoice_pack is None:
        return []

    name, dimension, amount = invoice_pack
    candidates = []
    for product in products:
        product_pack = parse_pack(product["label"])
        if product_pack is None or product_pack[1:] != (dimension, amount):
            continue

        product_name = product_pack[0]
        score = fuzz.WRatio(name, product_name)
        if score >= 60:
            candidates.append((name != product_name, -score, product))

    candidates.sort(key=lambda candidate: (candidate[0], candidate[1], candidate[2]["sku"]))
    return [
        {"sku": product["sku"], "label": product["label"], "score": round(-score, 2)}
        for _not_exact, score, product in candidates[:5]
    ]
