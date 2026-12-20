"""Extensible module registry for cold-night risk rules (pure domain code, L10).

Each module derives activation solely from the household profile, forecast temperatures,
call kind, and validated configuration in ``thresholds.json`` / ``advice.json``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from hoarfrost.domain.advice import ActionItem, AdviceCatalog, select_actions
from hoarfrost.domain.config import ThresholdsConfig
from hoarfrost.domain.households import AnimalType, HeaterType
from hoarfrost.domain.models import Assessment, CropClass, HourlyPoint, RiskLevel

SOLID_FUEL_HEATERS: frozenset[HeaterType] = frozenset(
    {HeaterType.CHARCOAL, HeaterType.COAL, HeaterType.WOOD}
)
CALF_ANIMALS: frozenset[AnimalType] = frozenset({AnimalType.CALF})


class ModuleInput(BaseModel):
    """Inputs supplied to every registered rule module."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    assessment: Assessment
    crops: tuple[CropClass, ...] = ()
    animals: tuple[AnimalType, ...] = ()
    heater_type: HeaterType = HeaterType.NONE
    kind: Literal["4pm", "8pm"] = "4pm"
    config: ThresholdsConfig
    min_t2m_c: float | None = None


class ModuleResult(BaseModel):
    """Result emitted by one active rule module."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    level: RiskLevel
    trigger_c: float | None = None
    reason: str
    actions: tuple[ActionItem, ...]


ModuleRule = Callable[[ModuleInput, AdviceCatalog], ModuleResult | None]


class ModuleRegistry:
    """Ordered registry mapping module name -> pure rule function."""

    def __init__(self) -> None:
        self._rules: dict[str, ModuleRule] = {}

    def register(self, name: str, rule: ModuleRule) -> None:
        """Register or replace a rule under ``name``."""
        if not name or not name.strip():
            raise ValueError("Module name must not be empty")
        self._rules[name.strip()] = rule

    @property
    def names(self) -> tuple[str, ...]:
        """Return registered module names in evaluation order."""
        return tuple(self._rules.keys())

    def evaluate(
        self,
        inp: ModuleInput,
        catalog: AdviceCatalog,
    ) -> tuple[ModuleResult, ...]:
        """Evaluate every registered module and return only active results."""
        results: list[ModuleResult] = []
        for rule in self._rules.values():
            outcome = rule(inp, catalog)
            if outcome is not None:
                results.append(outcome)
        return tuple(results)


def min_window_t2m_c(points: Sequence[HourlyPoint]) -> float | None:
    """Return the minimum usable 2 m air temperature in °C across the window, or None."""
    temps = [
        p.temp_2m_c
        for p in points
        if p.temp_2m_c is not None and p.cloud_cover_pct is not None and p.wind_ms is not None
    ]
    return min(temps) if temps else None


def frost_rule(inp: ModuleInput, catalog: AdviceCatalog) -> ModuleResult | None:
    """Activate ground-frost protection when the profile has crops and cold risk exists."""
    assessment = inp.assessment
    if (
        not assessment.frost_module_active
        or not assessment.cold_risk
        or assessment.level == RiskLevel.INSUFFICIENT_DATA
    ):
        return None
    actions = select_actions("frost", assessment.level, catalog=catalog)
    t_ground = assessment.t_ground_c
    threshold = assessment.threshold_c
    reason = (
        f"Estimated ground temperature ({t_ground:.1f} °C) vs crop threshold ({threshold:.1f} °C)."
        if t_ground is not None and threshold is not None
        else "Frost risk assessment active for registered crops."
    )
    return ModuleResult(
        name="frost",
        level=assessment.level,
        trigger_c=threshold,
        reason=reason,
        actions=actions,
    )


def livestock_rule(inp: ModuleInput, catalog: AdviceCatalog) -> ModuleResult | None:
    """Activate calf cold-care advice when cold risk exists and night min t_2m <= calf trigger."""
    assessment = inp.assessment
    if (
        not assessment.cold_risk
        or assessment.level == RiskLevel.INSUFFICIENT_DATA
        or inp.min_t2m_c is None
        or not any(animal in CALF_ANIMALS for animal in inp.animals)
    ):
        return None
    trigger = inp.config.calf_trigger_c
    if inp.min_t2m_c > trigger:
        return None
    actions = select_actions("livestock", RiskLevel.HIGH, catalog=catalog)
    return ModuleResult(
        name="livestock",
        level=RiskLevel.HIGH,
        trigger_c=trigger,
        reason=(
            f"Minimum 2 m temperature ({inp.min_t2m_c:.1f} °C) is at or below "
            f"calf cold-care trigger ({trigger:.1f} °C)."
        ),
        actions=actions,
    )


def heater_rule(inp: ModuleInput, catalog: AdviceCatalog) -> ModuleResult | None:
    """Activate 8 PM heater safety reminder for solid-fuel heaters at or below heater trigger."""
    assessment = inp.assessment
    if (
        inp.kind != "8pm"
        or not assessment.cold_risk
        or assessment.level == RiskLevel.INSUFFICIENT_DATA
        or inp.min_t2m_c is None
        or inp.heater_type not in SOLID_FUEL_HEATERS
    ):
        return None
    trigger = inp.config.heater_trigger_c
    if inp.min_t2m_c > trigger:
        return None
    actions = select_actions("heater", RiskLevel.HIGH, catalog=catalog)
    return ModuleResult(
        name="heater",
        level=RiskLevel.HIGH,
        trigger_c=trigger,
        reason=(
            f"Solid-fuel heater ({inp.heater_type}) with minimum 2 m temperature "
            f"({inp.min_t2m_c:.1f} °C) at or below reminder trigger ({trigger:.1f} °C)."
        ),
        actions=actions,
    )


def build_default_registry() -> ModuleRegistry:
    """Build the default Hoarfrost module registry (frost, livestock, heater)."""
    registry = ModuleRegistry()
    registry.register("frost", frost_rule)
    registry.register("livestock", livestock_rule)
    registry.register("heater", heater_rule)
    return registry


def evaluate_modules(
    inp: ModuleInput,
    catalog: AdviceCatalog,
    *,
    registry: ModuleRegistry | None = None,
) -> tuple[ModuleResult, ...]:
    """Evaluate active modules using ``registry`` (or the default registry)."""
    active_registry = registry if registry is not None else build_default_registry()
    return active_registry.evaluate(inp, catalog)
