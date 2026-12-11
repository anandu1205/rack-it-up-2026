import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

from app import ai_probe


def mock_provider(monkeypatch, output):
    generate = Mock(return_value=SimpleNamespace(text=output))
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    monkeypatch.setattr(ai_probe.genai, "Client", lambda **_: nullcontext(client))
    return generate


def test_generated_pdf_has_valid_xref_offsets():
    document = ai_probe.synthetic_invoice_pdf()
    startxref = int(document.rsplit(b"startxref\n", 1)[1].splitlines()[0])
    assert document.startswith(b"%PDF-1.4\n")
    assert b"SYN-1042" in document
    offsets = document[startxref:].splitlines()[3:8]
    for number, entry in enumerate(offsets, start=1):
        assert document[int(entry[:10]) :].startswith(f"{number} 0 obj\n".encode())


def test_probe_sends_pdf_and_validates_expected_fields(monkeypatch):
    generate = mock_provider(monkeypatch, ai_probe.EXPECTED.model_dump_json())

    result = ai_probe.run_probe(api_key="fake-test-key", model="gemini-test")

    assert result["status"] == "pass"
    assert result["extraction"]["total_paise"] == 27500
    request = generate.call_args.kwargs
    assert request["model"] == "gemini-test"
    assert request["contents"][1].inline_data.mime_type == "application/pdf"
    assert request["contents"][1].inline_data.data == ai_probe.synthetic_invoice_pdf()
    assert request["config"].response_mime_type == "application/json"


def test_probe_does_not_echo_unexpected_response_values(monkeypatch):
    data = ai_probe.EXPECTED.model_dump(mode="json")
    data["supplier"] = "untrusted-model-text"
    mock_provider(monkeypatch, json.dumps(data))

    result = ai_probe.run_probe(api_key="fake-test-key", model="gemini-test")

    assert result["status"] == "fixture_mismatch"
    assert result["fields"] == ["supplier"]
    assert "untrusted-model-text" not in json.dumps(result)


def test_probe_rejects_string_quantity(monkeypatch):
    data = ai_probe.EXPECTED.model_dump(mode="json")
    data["lines"][0]["quantity"] = "2"
    mock_provider(monkeypatch, json.dumps(data))

    result = ai_probe.run_probe(api_key="fake-test-key", model="gemini-test")

    assert result["status"] == "invalid_response"
    assert "extraction" not in result


def test_main_without_credentials_does_not_call_provider(monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    probe = Mock()
    monkeypatch.setattr(ai_probe, "run_probe", probe)

    assert ai_probe.main() == 2
    assert json.loads(capsys.readouterr().out)["status"] == "blocked"
    probe.assert_not_called()
