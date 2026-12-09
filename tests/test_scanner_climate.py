"""Made by the method-to-agent factory for the climate scanner."""

from pathlib import Path

from dayone.scanners import scan_topic, topics_from

ROOT = Path(__file__).resolve().parent.parent
TOPICS = topics_from((ROOT / "method" / "scanners.md").read_text(encoding="utf-8"))["climate"]


def test_the_method_has_every_topic():
    assert set(TOPICS) == {"climate_risk", "emissions_targets", "scope3"}


def test_each_topic_finds_its_own_words():
    for name, sample in {
        "emissions_targets": "net zero",
        "scope3": "Scope 3",
        "climate_risk": "climate change",
    }.items():
        text = f"In 2025 our company said that {sample} mattered a great deal to the business."
        assert scan_topic(text, TOPICS[name])["sentences"] == 1, name
