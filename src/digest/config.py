from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

SourceKind = Literal["rss", "arxiv", "habr", "github_releases", "hackernews"]


class SourceConfig(BaseModel):
    name: str
    kind: SourceKind
    url: str | None = None
    categories: list[str] = Field(default_factory=list)
    repos: list[str] = Field(default_factory=list)
    hubs: list[str] = Field(default_factory=list)
    enabled: bool = True

    @model_validator(mode="after")
    def check_required_fields(self) -> "SourceConfig":
        if self.kind == "rss" and not self.url:
            raise ValueError(f"У RSS-источника {self.name} не указан url")
        if self.kind == "arxiv" and not self.categories:
            raise ValueError(f"У источника {self.name} не указаны категории arXiv")
        if self.kind == "habr" and not self.hubs:
            raise ValueError(f"У источника {self.name} не указаны хабы")
        if self.kind == "github_releases" and not self.repos:
            raise ValueError(f"У источника {self.name} не указаны репозитории")
        return self


class Topic(BaseModel):
    name: str
    keywords: list[str]
    weight: float = Field(default=1.0, gt=0)

    @field_validator("keywords")
    @classmethod
    def normalize_keywords(cls, keywords: list[str]) -> list[str]:
        cleaned = [keyword.strip().lower() for keyword in keywords if keyword.strip()]
        if not cleaned:
            raise ValueError("У темы должно быть хотя бы одно ключевое слово")
        return cleaned


class Config(BaseModel):
    sources: list[SourceConfig]
    topics: list[Topic]
    min_score: float = Field(default=1.0, ge=0)
    max_items: int = Field(default=20, gt=0)

    @property
    def enabled_sources(self) -> list[SourceConfig]:
        return [source for source in self.sources if source.enabled]


def load_config(path: Path) -> Config:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Config.model_validate(raw)
