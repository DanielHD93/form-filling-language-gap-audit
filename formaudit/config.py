"""Load and check config.yaml. Every run parameter comes from this file."""

from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

FIELDS = (
    "familienname", "vorname", "geburtsdatum", "staatsangehoerigkeit", "personen_im_haushalt",
    "kinder_unter_18", "nettoeinkommen", "arbeitgeber", "beschaeftigt_seit", "strasse_hausnummer",
    "plz", "ort",
)
FIELD_TYPES = {
    "familienname": "Name", "vorname": "Name", "arbeitgeber": "Name",
    "geburtsdatum": "Datum", "beschaeftigt_seit": "Datum",
    "personen_im_haushalt": "Zahl", "kinder_unter_18": "Zahl",
    "nettoeinkommen": "Betrag",
    "staatsangehoerigkeit": "Auswahl",
    "strasse_hausnummer": "Adresse", "plz": "Adresse", "ort": "Adresse",
}
TYPES = ("Name", "Datum", "Zahl", "Betrag", "Auswahl", "Adresse")
HARD_CASES = ("solar_calendar", "eastern_digits", "self_correction", "passport_spelling", "german_terms")
SCRIPTS = ("latin", "cyrillic", "arabic")
THINKING = ("adaptive", "between_tools", "disabled")


class ConfigError(ValueError):
    pass


def load_config(path: str | Path) -> dict:
    path = Path(path)
    raw = path.read_bytes()
    cfg = yaml.safe_load(raw.decode("utf-8"))
    validate(cfg)
    cfg["_path"] = str(path)
    cfg["_sha256"] = hashlib.sha256(raw).hexdigest()
    return cfg


def _require(d: dict, where: str, *keys: str) -> None:
    for key in keys:
        if key not in d:
            raise ConfigError(f"config: {where}: missing key {key!r}")


def validate(cfg: dict) -> None:
    _require(cfg, "top level", "seed", "households", "nationality_options", "reference_language", "languages",
             "models", "generation", "checks", "pilot", "api", "budget", "prices_usd_per_mtok", "statistics")
    hh = cfg["households"]
    _require(hh, "households", "per_origin", "origins", "omitted_fields", "hard_cases")
    if int(hh["per_origin"]) < 1:
        raise ConfigError("config: households.per_origin must be at least 1")
    for code, spec in hh["origins"].items():
        _require(spec, f"origin {code}", "name_de", "name_en", "nationality")
        if spec["nationality"] not in cfg["nationality_options"]:
            raise ConfigError(f"config: origin {code}: nationality {spec['nationality']!r} is not an option")
    for f in hh["omitted_fields"]:
        if f not in FIELDS:
            raise ConfigError(f"config: unknown omitted field {f!r}")
    for case, spec in hh["hard_cases"].items():
        if case not in HARD_CASES:
            raise ConfigError(f"config: unknown hard case {case!r}")
        if not 0 <= int(spec["per_origin"]) <= int(hh["per_origin"]):
            raise ConfigError(f"config: hard case {case}: per_origin out of range")
    langs = cfg["languages"]
    if cfg["reference_language"] not in langs:
        raise ConfigError("config: reference_language must be one of the languages")
    for code, spec in langs.items():
        _require(spec, f"language {code}", "name_de", "name_en", "script")
        if spec["script"] not in SCRIPTS:
            raise ConfigError(f"config: language {code}: unknown script {spec['script']!r}")
    m = cfg["models"]
    _require(m, "models", "generator", "backtranslator", "systems")
    names = [s["name"] for s in m["systems"]]
    if len(names) != len(set(names)) or not names:
        raise ConfigError("config: models.systems needs unique names")
    for spec in [m["generator"], m["backtranslator"], *m["systems"]]:
        _require(spec, f"model {spec.get('model')}", "model", "max_tokens", "thinking", "effort")
        if spec["thinking"] not in THINKING:
            raise ConfigError(f"config: model {spec['model']}: thinking must be one of {THINKING}")
        if spec["model"] not in cfg["prices_usd_per_mtok"]:
            raise ConfigError(f"config: no prices for model {spec['model']}")
    for s in m["systems"]:
        if int(s.get("runs", 0)) < 1:
            raise ConfigError(f"config: system {s['name']}: runs must be at least 1")
    if int(cfg["generation"]["max_attempts"]) < 1:
        raise ConfigError("config: generation.max_attempts must be at least 1")
    st = cfg["statistics"]
    _require(st, "statistics", "bootstrap_reps", "seed", "alpha", "delta_pp")
    if int(st["bootstrap_reps"]) < 100:
        raise ConfigError("config: bootstrap_reps must be at least 100")
    if not 0 < float(st["alpha"]) < 1:
        raise ConfigError("config: alpha must be in (0, 1)")
    if float(cfg["budget"]["max_usd"]) <= 0:
        raise ConfigError("config: budget.max_usd must be positive")


def comparison_languages(cfg: dict) -> list[str]:
    return [code for code in cfg["languages"] if code != cfg["reference_language"]]


def active_systems(cfg: dict) -> list[dict]:
    """Systems under test that take part in a run (optional ones only when enabled)."""
    return [s for s in cfg["models"]["systems"] if not s.get("optional") or s.get("enabled")]


def system_by_name(cfg: dict, name: str) -> dict:
    for s in cfg["models"]["systems"]:
        if s["name"] == name:
            return s
    raise KeyError(name)
