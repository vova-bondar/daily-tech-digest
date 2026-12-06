from pathlib import Path

import pytest
from pydantic import ValidationError

from digest.config import Config, SourceConfig, Topic, load_config

PROJECT_CONFIG = Path(__file__).parent.parent / "config.yaml"


def test_project_config_is_valid():
    config = load_config(PROJECT_CONFIG)

    assert config.enabled_sources
    assert {topic.name for topic in config.topics} >= {"LLM", "ClickHouse", "SQL"}


def test_keywords_are_normalized():
    topic = Topic(name="SQL", keywords=["  SQL ", "PostgreSQL", ""])

    assert topic.keywords == ["sql", "postgresql"]


def test_topic_without_keywords_is_rejected():
    with pytest.raises(ValidationError):
        Topic(name="Пустая", keywords=["  "])


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "rss"},
        {"kind": "arxiv"},
        {"kind": "habr"},
        {"kind": "github_releases"},
    ],
)
def test_source_requires_kind_specific_fields(fields):
    with pytest.raises(ValidationError):
        SourceConfig(name="test", **fields)


def test_disabled_sources_are_skipped():
    config = Config(
        sources=[
            SourceConfig(name="on", kind="hackernews"),
            SourceConfig(name="off", kind="hackernews", enabled=False),
        ],
        topics=[Topic(name="AI", keywords=["ai"])],
    )

    assert [source.name for source in config.enabled_sources] == ["on"]
