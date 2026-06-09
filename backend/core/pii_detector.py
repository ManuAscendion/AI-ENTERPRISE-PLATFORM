"""
backend/core/pii_detector.py
─────────────────────────────
Microsoft Presidio wrapper for PII detection and redaction.
Supports: names, phone, email, Aadhaar, PAN, credit cards, bank accounts, IP addresses.
"""

from __future__ import annotations

import re
from typing import List, Tuple

from backend.core.schemas import PIIResult

# ── Presidio (lazy import — heavy library) ────────────────────────────────────
_analyzer = None
_anonymizer = None


def _get_presidio():
    global _analyzer, _anonymizer
    if _analyzer is None:
        from presidio_analyzer import AnalyzerEngine
        from presidio_anonymizer import AnonymizerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider

        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        })
        nlp_engine = provider.create_engine()
        _analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"])
        _anonymizer = AnonymizerEngine()
    return _analyzer, _anonymizer


# ── Custom patterns for Indian IDs ────────────────────────────────────────────
AADHAAR_PATTERN = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")
PAN_PATTERN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
INDIAN_PHONE = re.compile(r"\b(?:\+91|0)?[6-9]\d{9}\b")


def _redact_indian_ids(text: str) -> Tuple[str, List[str]]:
    found_types = []
    if AADHAAR_PATTERN.search(text):
        text = AADHAAR_PATTERN.sub("<AADHAAR_NUMBER>", text)
        found_types.append("AADHAAR")
    if PAN_PATTERN.search(text):
        text = PAN_PATTERN.sub("<PAN_NUMBER>", text)
        found_types.append("PAN_CARD")
    if INDIAN_PHONE.search(text):
        text = INDIAN_PHONE.sub("<PHONE_NUMBER>", text)
        found_types.append("INDIAN_PHONE")
    return text, found_types


def scan_and_redact(text: str) -> PIIResult:
    """
    Scan text for PII.  Returns original text with sensitive values replaced.
    Uses Presidio for standard PII + regex for Indian-specific IDs.
    """
    # Step 1: regex for Indian-specific patterns
    text_after_regex, indian_types = _redact_indian_ids(text)

    # Step 2: Presidio for standard PII
    presidio_types: List[str] = []
    try:
        analyzer, anonymizer = _get_presidio()
        results = analyzer.analyze(
            text=text_after_regex,
            entities=[
                "PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER",
                "CREDIT_CARD", "IBAN_CODE", "IP_ADDRESS",
                "LOCATION", "NRP",
            ],
            language="en",
        )
        if results:
            from presidio_anonymizer.entities import OperatorConfig
            anonymized = anonymizer.anonymize(
                text=text_after_regex,
                analyzer_results=results,
                operators={"DEFAULT": OperatorConfig("replace", {"new_value": "<REDACTED>"})},
            )
            text_after_regex = anonymized.text
            presidio_types = list({r.entity_type for r in results})
    except Exception:
        # Presidio is optional; if model not downloaded, skip gracefully
        pass

    all_types = indian_types + presidio_types
    has_pii = len(all_types) > 0

    return PIIResult(
        has_pii=has_pii,
        pii_types=all_types,
        redacted_text=text_after_regex,
        entity_count=len(all_types),
    )


# ── Guardrail rules ───────────────────────────────────────────────────────────

FINANCIAL_ADVICE_PATTERNS = [
    r"\bshould i (?:buy|sell|invest)\b",
    r"\bstock (?:pick|recommendation)\b",
    r"\bguaranteed return\b",
]

LEGAL_PATTERNS = [
    r"\blegal advice\b",
    r"\bam i liable\b",
    r"\bcan i sue\b",
    r"\blawsuit\b",
]

SENSITIVE_FINANCIAL_PATTERNS = [
    r"\bacquisition\b.*\$.*million",
    r"\bmerger\b",
    r"\bconfidential.*financial\b",
]


def check_guardrails(text: str) -> Tuple[bool, List[str]]:
    """
    Returns (is_safe, list_of_triggered_rules).
    is_safe=False means the query must go to governance review.
    """
    text_lower = text.lower()
    triggered = []

    for pattern in FINANCIAL_ADVICE_PATTERNS:
        if re.search(pattern, text_lower):
            triggered.append("financial_advice_request")
            break

    for pattern in LEGAL_PATTERNS:
        if re.search(pattern, text_lower):
            triggered.append("legal_advice_request")
            break

    for pattern in SENSITIVE_FINANCIAL_PATTERNS:
        if re.search(pattern, text_lower):
            triggered.append("sensitive_financial_data")
            break

    return len(triggered) == 0, triggered
