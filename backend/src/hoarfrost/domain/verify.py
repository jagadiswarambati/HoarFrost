"""Pure advisor output verification, prompt-injection defence, and rules fallback (L-1..L-3)."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from hoarfrost.domain.advice import AdviceCatalog, load_advice
from hoarfrost.domain.models import Assessment, RiskLevel
from hoarfrost.domain.modules import ModuleResult

MAX_QUESTION_CHARS = 300
MAX_MODEL_OUTPUT_CHARS = 8000
MAX_VERIFIED_TEXT_CHARS = 600
NUMBER_TOLERANCE = 0.15

_DOSE_UNIT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ml|mg|g|kg|l|cc|litre|liters|liter|ppm|tbsp|tsp|tablet|tablets|"
    r"spoon|chammach|मिली|ग्राम|किलो|लीटर)\b",
    re.IGNORECASE,
)
_TIME_TOKEN_RE = re.compile(
    r"\b(?:22:00|23:00|00:00|01:00|02:00|03:00|04:00|05:00|06:00|07:00|"
    r"10\s*pm|4\s*pm|8\s*pm|10\s*बजे|4\s*बजे|8\s*बजे)\b",
    re.IGNORECASE,
)
_TIME_CLOCK_RE = re.compile(r"\b(?:2[0-3]|[01]?\d):[0-5]\d\b")
_NUMBER_IN_TEXT_RE = re.compile(r"(?<![A-Za-z_])(-?\d+(?:\.\d+)?)(?![A-Za-z_])")


def _load_banned_terms() -> tuple[str, ...]:
    candidates = (
        Path(__file__).resolve().parents[3] / "config" / "banned_terms.json",
        Path(__file__).resolve().parents[2] / "config" / "banned_terms.json",
    )
    for path in candidates:
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return tuple(str(x).strip().lower() for x in raw if str(x).strip())
            if isinstance(raw, dict):
                terms = raw.get("terms")
                if isinstance(terms, list):
                    return tuple(str(x).strip().lower() for x in terms if str(x).strip())
    return ("pesticide", "dose", "dosage", "medicine", "mg", "ml")


DEFAULT_BANNED_TERMS: tuple[str, ...] = _load_banned_terms()


class AdvisorFacts(BaseModel):
    """Traceable numeric facts drawn directly from the current assessment."""

    model_config = ConfigDict(frozen=True)

    level: RiskLevel
    data_source: str
    min_temp_c: float | None
    ground_temp_c: float | None
    cloud_pct: float | None
    wind_ms: float | None
    dew_point_c: float | None
    threshold_c: float | None
    margin_c: float | None
    summary_line: str


class _ParsedModelJson(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    used_action_ids: list[str]
    numbers_used: list[float]


class VerifyOutcome(BaseModel):
    """Result of running strict deterministic verification over untrusted model output."""

    model_config = ConfigDict(frozen=True)

    verified: bool
    text: str | None = None
    used_action_ids: list[str] = []
    reason: str | None = None


def sanitize_question(raw: str) -> str:
    """Strip control characters, normalize whitespace, and enforce 1..300 char bound."""
    without_ctrl = "".join(ch for ch in raw if unicodedata.category(ch)[0] != "C")
    cleaned = re.sub(r"\s+", " ", without_ctrl).strip()
    if not cleaned:
        raise ValueError("Question must not be empty.")
    if len(cleaned) > MAX_QUESTION_CHARS:
        raise ValueError(f"Question must be at most {MAX_QUESTION_CHARS} characters.")
    return cleaned


def classify_intent(question: str) -> str:
    """Deterministic keyword intent matcher (L-3: never delegates intent classification to LLM)."""
    q = question.lower()
    if any(k in q for k in ("irrigat", "water", "sinchai", "सिंचाई", "पानी")):
        return "irrigate"
    if any(k in q for k in ("calf", "calves", "cow", "livestock", "animal", "बछड़", "पशु", "गाय")):
        return "calf"
    heater_keys = (
        "heater",
        "charcoal",
        "coal",
        "smoke",
        "angithi",
        "अंगीठी",
        "हीटर",
        "कोयल",
    )
    if any(k in q for k in heater_keys):
        return "heater"
    if any(k in q for k in ("cover", "mulch", "straw", "polythene", "ढक", "पुआल", "पॉलीथीन")):
        return "cover"
    if any(
        k in q
        for k in (
            "grow instead",
            "alternative",
            "other crop",
            "hardier",
            "replace crop",
            "दूसरी फसल",
            "कौन सी फसल",
            "बदल",
        )
    ):
        return "crop_switch"
    return "general"


def build_facts(
    assessment: Assessment,
    *,
    data_source: str,
) -> AdvisorFacts:
    """Build traceable facts snapshot from the current assessment."""
    numeric_temps = [p.temp_2m_c for p in assessment.inputs if p.temp_2m_c is not None]
    min_temp = min(numeric_temps) if numeric_temps else assessment.t_2m_c

    def _r(val: float | None) -> float | None:
        return round(float(val), 1) if val is not None else None

    parts: list[str] = [f"risk level {assessment.level.value}"]
    if min_temp is not None:
        parts.append(f"tonight's minimum {min_temp:.1f} °C")
    if assessment.cloud_pct is not None:
        parts.append(f"cloud {assessment.cloud_pct:.0f} %")
    if assessment.wind_ms is not None:
        parts.append(f"wind {assessment.wind_ms:.1f} m/s")
    if assessment.t_ground_c is not None:
        parts.append(f"est. ground {assessment.t_ground_c:.1f} °C")
    if assessment.threshold_c is not None:
        parts.append(f"threshold {assessment.threshold_c:.1f} °C")
    parts.append(f"source: {data_source}")

    return AdvisorFacts(
        level=assessment.level,
        data_source=data_source,
        min_temp_c=_r(min_temp),
        ground_temp_c=_r(assessment.t_ground_c),
        cloud_pct=_r(assessment.cloud_pct),
        wind_ms=_r(assessment.wind_ms),
        dew_point_c=_r(assessment.dew_point_c),
        threshold_c=_r(assessment.threshold_c),
        margin_c=_r(assessment.margin_c),
        summary_line=", ".join(parts),
    )


def extract_allowed_numbers(
    assessment: Assessment,
    modules: Sequence[ModuleResult],
) -> list[float]:
    """Collect the tight set of numeric values authorized for model output verification."""
    raw_vals: list[float] = []
    numeric_temps = [p.temp_2m_c for p in assessment.inputs if p.temp_2m_c is not None]
    if numeric_temps:
        raw_vals.append(min(numeric_temps))
    for field in (
        assessment.t_ground_c,
        assessment.t_2m_c,
        assessment.cloud_pct,
        assessment.wind_ms,
        assessment.dew_point_c,
        assessment.threshold_c,
        assessment.margin_c,
    ):
        if field is not None:
            raw_vals.append(float(field))
    for mod in modules:
        if mod.trigger_c is not None:
            raw_vals.append(float(mod.trigger_c))

    allowed: set[float] = set()
    for val in raw_vals:
        rounded_1 = round(val, 1)
        rounded_0 = float(round(val))
        allowed.add(rounded_1)
        allowed.add(rounded_0)
        allowed.add(abs(rounded_1))
        allowed.add(abs(rounded_0))
    return sorted(allowed)


def _is_number_allowed(value: float, allowed_numbers: set[float]) -> bool:
    return any(abs(value - allowed) <= NUMBER_TOLERANCE for allowed in allowed_numbers)


def _is_mostly_devanagari(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    devanagari = sum(1 for ch in letters if "\u0900" <= ch <= "\u097f")
    return (devanagari / len(letters)) >= 0.5


def verify_model_output(
    raw_output: str,
    *,
    allowed_action_ids: set[str],
    allowed_numbers: set[float],
    lang: str,
    banned_terms: Sequence[str] = DEFAULT_BANNED_TERMS,
) -> VerifyOutcome:
    """Strictly verify untrusted model JSON output against deterministic safety rules (L-2)."""
    if not raw_output or not raw_output.strip():
        return VerifyOutcome(verified=False, reason="empty_output")
    if len(raw_output) > MAX_MODEL_OUTPUT_CHARS:
        return VerifyOutcome(verified=False, reason="oversize_output")

    try:
        decoded: Any = json.loads(raw_output)
    except json.JSONDecodeError:
        return VerifyOutcome(verified=False, reason="invalid_json")

    if not isinstance(decoded, dict):
        return VerifyOutcome(verified=False, reason="invalid_json")

    # Reject booleans masquerading as numbers (bool is a subclass of int in Python).
    nums_raw = decoded.get("numbers_used")
    if isinstance(nums_raw, list) and any(isinstance(n, bool) for n in nums_raw):
        return VerifyOutcome(verified=False, reason="invalid_number")

    try:
        parsed = _ParsedModelJson.model_validate(decoded)
    except ValidationError:
        return VerifyOutcome(verified=False, reason="invalid_schema")

    text = parsed.text.strip()
    if not text:
        return VerifyOutcome(verified=False, reason="empty_text")
    if len(text) > MAX_VERIFIED_TEXT_CHARS:
        return VerifyOutcome(verified=False, reason="text_too_long")

    for aid in parsed.used_action_ids:
        if aid not in allowed_action_ids:
            return VerifyOutcome(verified=False, reason="invalid_action_id")

    for num in parsed.numbers_used:
        if not _is_number_allowed(float(num), allowed_numbers):
            return VerifyOutcome(verified=False, reason="invalid_number")

    # Guard against doses and banned pesticide/medicine terms.
    if _DOSE_UNIT_RE.search(text):
        return VerifyOutcome(verified=False, reason="banned_term")
    text_lower = text.lower()
    for term in banned_terms:
        if term and term in text_lower:
            return VerifyOutcome(verified=False, reason="banned_term")

    # Also verify inline numeric literals inside the prose (after stripping safe time tokens).
    scrubbed = _TIME_CLOCK_RE.sub(" ", text)
    scrubbed = _TIME_TOKEN_RE.sub(" ", scrubbed)
    for match in _NUMBER_IN_TEXT_RE.finditer(scrubbed):
        try:
            inline_val = float(match.group(1))
        except ValueError:
            continue
        if not _is_number_allowed(inline_val, allowed_numbers):
            return VerifyOutcome(verified=False, reason="invalid_number")

    if lang == "hi" and not _is_mostly_devanagari(text):
        return VerifyOutcome(verified=False, reason="not_hindi")

    return VerifyOutcome(
        verified=True,
        text=text,
        used_action_ids=list(parsed.used_action_ids),
    )


def build_deterministic_fallback(
    *,
    intent: str,
    assessment: Assessment,
    modules: Sequence[ModuleResult],
    lang: str,
    catalog: AdviceCatalog | None = None,
    consider_crops: Sequence[tuple[str, str, str]] = (),
) -> str:
    """Return a deterministic rules-based answer grounded in advice.json and assessment facts."""
    _ = catalog if catalog is not None else load_advice()
    if intent == "crop_switch":
        if not consider_crops:
            if lang == "hi":
                return (
                    "आपकी वर्तमान फसलों की तुलना में सूची में कोई अधिक सहनशील विकल्प नहीं है। "
                    "शैक्षिक जानकारी है — अपने स्थानीय KVK या कृषि विभाग से पुष्टि करें।"
                )
            return (
                "No hardier crop classes are listed beyond your current crop class. "
                "Educational. Confirm with your local KVK or agriculture department."
            )
        labels = ", ".join(
            f"{name_hi if lang == 'hi' else name_en} ({cls})"
            for name_en, name_hi, cls in consider_crops
        )
        if lang == "hi":
            return (
                f"स्थानीय सूची में अधिक ठंड-सहनशील विकल्प: {labels}। "
                "यह केवल शैक्षिक जानकारी है — बुवाई से पहले अपने स्थानीय KVK या कृषि विभाग से पुष्टि करें।"
            )
        return (
            f"Hardier crop classes in the local catalog to consider: {labels}. "
            "Educational. Confirm with your local KVK or agriculture department."
        )
    if assessment.level == RiskLevel.INSUFFICIENT_DATA:
        if lang == "hi":
            return (
                "अभी पर्याप्त मौसम डेटा उपलब्ध नहीं है, इसलिए ठंड या पाले का अनुमान नहीं लगाया जा सकता। "
                "कृपया बाद में दोबारा जाँचें।"
            )
        return (
            "Forecast data is incomplete right now, so frost risk cannot be estimated safely. "
            "Please check again later."
        )

    all_actions = [a for mod in modules for a in mod.actions]
    if not assessment.cold_risk or not all_actions:
        if lang == "hi":
            return (
                f"आज रात ठंड का खतरा कम दिख रहा है (स्तर: {assessment.level.value})। "
                "अभी विशेष पाला सुरक्षा कार्रवाई की ज़रूरत नहीं है।"
            )
        return (
            f"Cold risk looks low tonight (level: {assessment.level.value}). "
            "No special frost protection action is needed right now."
        )

    by_module: dict[str, list[str]] = {}
    for act in all_actions:
        by_module.setdefault(act.module, []).append(act.text_hi if lang == "hi" else act.text_en)

    min_t = assessment.t_ground_c
    temp_note_en = f" Estimated ground low is {min_t:.1f} °C." if min_t is not None else ""
    temp_note_hi = f" अनुमानित ज़मीनी तापमान {min_t:.1f} °C है।" if min_t is not None else ""

    if intent == "calf" and "livestock" in by_module:
        lines = " ".join(by_module["livestock"])
        return (
            f"बछड़ों के लिए सलाह:{temp_note_hi} {lines}"
            if lang == "hi"
            else f"Livestock guidance:{temp_note_en} {lines}"
        )

    if intent == "heater" and "heater" in by_module:
        lines = " ".join(by_module["heater"])
        return (
            f"हीटर सुरक्षा सलाह: {lines}"
            if lang == "hi"
            else f"Heater safety guidance: {lines}"
        )

    if intent in {"irrigate", "cover"} and "frost" in by_module:
        lines = " ".join(by_module["frost"])
        return (
            f"फसल पाला सलाह (स्तर: {assessment.level.value}):{temp_note_hi} {lines}"
            if lang == "hi"
            else f"Frost guidance (level: {assessment.level.value}):{temp_note_en} {lines}"
        )

    chosen = [a.text_hi if lang == "hi" else a.text_en for a in all_actions[:3]]
    joined = " ".join(chosen)
    if lang == "hi":
        return f"आज रात का स्तर {assessment.level.value} है।{temp_note_hi} मुख्य कदम: {joined}"
    return (
        f"Tonight's heuristic level is {assessment.level.value}.{temp_note_en} Key steps: {joined}"
    )
