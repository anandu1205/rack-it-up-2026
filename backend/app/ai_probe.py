"""Operator-only Gemini feasibility check against one fixed synthetic invoice."""

import json
import os
import re
from datetime import date
from time import perf_counter
from typing import Annotated

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class InvoiceLine(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    label: str
    quantity: Annotated[int, Field(gt=0)]
    unit_price_paise: Annotated[int, Field(ge=0)]


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    supplier: str
    invoice_number: str
    invoice_date: date
    lines: Annotated[list[InvoiceLine], Field(min_length=1, max_length=10)]
    total_paise: Annotated[int, Field(ge=0)]


EXPECTED = Invoice(
    supplier="Sample Grain Supply",
    invoice_number="SYN-1042",
    invoice_date=date(2026, 12, 10),
    lines=[
        InvoiceLine(label="Rice 1 kg", quantity=2, unit_price_paise=7000),
        InvoiceLine(label="Lentils 500 g", quantity=3, unit_price_paise=4500),
    ],
    total_paise=27500,
)


def synthetic_invoice_pdf() -> bytes:
    """Build a one-page PDF in memory so only synthetic bytes reach Gemini."""
    lines = (
        "SYNTHETIC SUPPLIER INVOICE",
        "Supplier: Sample Grain Supply",
        "Invoice number: SYN-1042",
        "Invoice date: 2026-12-10",
        "Product | Quantity | Unit price INR | Line total INR",
        "Rice 1 kg | 2 | 70.00 | 140.00",
        "Lentils 500 g | 3 | 45.00 | 135.00",
        "Invoice total INR: 275.00",
        "Fictional supplier and invoice for technical testing.",
    )
    commands = "BT /F1 14 Tf 72 730 Td 24 TL\n"
    commands += "\n".join(f"({line}) Tj T*" for line in lines) + "\nET"
    stream = commands.encode("ascii")
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream",
    )
    document = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(document))
        document.extend(f"{number} 0 obj\n".encode("ascii") + content + b"\nendobj\n")
    xref = len(document)
    document.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets:
        document.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    document.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(document)


def run_probe(*, api_key: str, model: str) -> dict[str, object]:
    started = perf_counter()
    result: dict[str, object] = {"model": model, "source": "synthetic_invoice"}
    try:
        with genai.Client(
            vertexai=False,
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=15_000, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        ) as client:
            response = client.models.generate_content(
                model=model,
                contents=[
                    "Extract the invoice fields from the attached synthetic PDF. Preserve the "
                    "product label and line order. Format the date as YYYY-MM-DD. Convert INR "
                    "amounts to integer paise (100 paise per rupee).",
                    types.Part.from_bytes(data=synthetic_invoice_pdf(), mime_type="application/pdf"),
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=Invoice.model_json_schema(),
                ),
            )
        result["latency_ms"] = round((perf_counter() - started) * 1000, 1)
        invoice = Invoice.model_validate_json(response.text or "")
    except ValidationError:
        return {**result, "status": "invalid_response"}
    except errors.APIError as exc:
        return {
            **result,
            "status": "provider_error",
            "http_status": exc.code,
            "latency_ms": round((perf_counter() - started) * 1000, 1),
        }
    except Exception:  # Provider transport errors can include request details.
        return {
            **result,
            "status": "request_failed",
            "latency_ms": round((perf_counter() - started) * 1000, 1),
        }

    actual = invoice.model_dump(mode="json")
    expected = EXPECTED.model_dump(mode="json")
    mismatches = [field for field in expected if actual[field] != expected[field]]
    if mismatches:
        return {**result, "status": "fixture_mismatch", "fields": mismatches}
    return {**result, "status": "pass", "extraction": actual}


def main() -> int:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "").strip()
    if not api_key or not re.fullmatch(r"(?:models/)?gemini-[a-zA-Z0-9._-]+", model):
        print(json.dumps({
            "status": "blocked",
            "required": "GEMINI_API_KEY or GOOGLE_API_KEY, and GEMINI_MODEL",
        }))
        return 2

    result = run_probe(api_key=api_key, model=model)
    print(json.dumps(result))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
