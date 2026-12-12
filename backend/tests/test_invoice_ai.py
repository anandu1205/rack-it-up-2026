from unittest.mock import Mock

import pytest

from app import ai_probe, invoice_ai


def test_replay_uses_verified_sample_without_provider(monkeypatch):
    provider = Mock()
    monkeypatch.setattr(ai_probe, "run_probe", provider)

    source, invoice = invoice_ai.extract_sample(None)
    invoice["lines"].clear()
    next_source, next_invoice = invoice_ai.extract_sample(None)

    assert source == next_source == "verified_replay"
    assert next_invoice == ai_probe.EXPECTED.model_dump(mode="json")
    provider.assert_not_called()


def test_replay_refuses_different_document(monkeypatch):
    monkeypatch.setattr(ai_probe, "synthetic_invoice_pdf", lambda: b"changed invoice")

    with pytest.raises(invoice_ai.InvoiceAIError) as error:
        invoice_ai.extract_sample(None)

    assert (error.value.status_code, error.value.code) == (503, "invoice_replay_unavailable")


@pytest.mark.parametrize("configured_token, supplied_token", [("", ""), ("a" * 32, "b" * 32)])
def test_operator_auth_denies_invalid_token(monkeypatch, configured_token, supplied_token):
    monkeypatch.setenv("INVOICE_OPERATOR_TOKEN", configured_token)
    provider = Mock()
    monkeypatch.setattr(ai_probe, "run_probe", provider)

    with pytest.raises(invoice_ai.InvoiceAIError) as error:
        invoice_ai.extract_sample(supplied_token)

    assert error.value.status_code == 403
    provider.assert_not_called()


def test_authorized_live_uses_probed_invoice_provider(monkeypatch):
    token = "test-operator-token-for-mocked-call"
    monkeypatch.setenv("INVOICE_OPERATOR_TOKEN", token)
    monkeypatch.setenv("GEMINI_API_KEY", "mocked-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    extracted = ai_probe.EXPECTED.model_dump(mode="json")
    provider = Mock(return_value={"status": "pass", "extraction": extracted})
    monkeypatch.setattr(ai_probe, "run_probe", provider)

    assert invoice_ai.extract_sample(token) == ("live_gemini", extracted)
    provider.assert_called_once_with(api_key="mocked-key", model="gemini-test")

    provider.return_value = {"status": "provider_error", "http_status": 429}
    with pytest.raises(invoice_ai.InvoiceAIError) as error:
        invoice_ai.extract_sample(token)

    assert (error.value.status_code, error.value.code) == (503, "invoice_gemini_unavailable")


def test_authorized_live_without_provider_config_fails_closed(monkeypatch):
    token = "test-operator-token-for-mocked-call"
    monkeypatch.setenv("INVOICE_OPERATOR_TOKEN", token)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    provider = Mock()
    monkeypatch.setattr(ai_probe, "run_probe", provider)

    with pytest.raises(invoice_ai.InvoiceAIError) as error:
        invoice_ai.extract_sample(token)

    assert error.value.code == "invoice_gemini_unconfigured"
    provider.assert_not_called()


def test_exact_then_fuzzy_matches_require_compatible_net_measure():
    products = [
        {"sku": "rice-other", "label": "Sona Masoori Rice 1 kg", "packUnits": 6},
        {"sku": "rice-exact-z", "label": "Rice 1 kg", "packUnits": 12},
        {"sku": "rice-exact-a", "label": "Rice 1000 g", "packUnits": 6},
        {"sku": "rice-500g", "label": "Rice 500 g", "packUnits": 6},
        {"sku": "rice-1l", "label": "Rice 1 l", "packUnits": 6},
        {"sku": "rice-unknown", "label": "Rice", "packUnits": 6},
    ]

    matches = invoice_ai.suggest_matches("Rice 1 kg", products)

    assert [match["sku"] for match in matches] == ["rice-exact-a", "rice-exact-z", "rice-other"]
    assert matches[0]["score"] == matches[1]["score"] == 100


@pytest.mark.parametrize("label", ["Rice", "Rice 2 x 500 g", "Rice 500 g x 2", "Rice 1 kg / 500 g"])
def test_unknown_or_compound_measure_requires_manual_selection(label):
    products = [{"sku": "rice-500g", "label": "Rice 500 g", "packUnits": 6}]
    assert invoice_ai.suggest_matches(label, products) == []
