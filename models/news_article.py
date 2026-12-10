"""Модель новостной публикации, полученной от NewsAPI.org."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class NewsArticle:
    """Нормализованная новостная публикация."""

    title: str
    url: str
    domain: str
    published_at: str

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> "NewsArticle | None":
        """Создаёт объект из записи NewsAPI; некорректные записи пропускаются."""

        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        parsed_url = urlparse(url)
        is_http_url = parsed_url.scheme in {"http", "https"} and bool(parsed_url.netloc)
        if not title or title == "[Removed]" or not is_http_url:
            return None

        source = item.get("source") or {}
        if isinstance(source, dict):
            domain = str(source.get("name") or parsed_url.netloc).strip()
        else:
            domain = parsed_url.netloc

        raw_date = str(item.get("publishedAt") or "")
        published_at = cls._format_date(raw_date)
        return cls(
            title=title,
            url=url,
            domain=domain,
            published_at=published_at,
        )

    @staticmethod
    def _format_date(raw_date: str) -> str:
        """Преобразует ISO 8601 дату в читаемый вид и указывает часовой пояс."""

        if not raw_date:
            return "Время публикации не указано"
        try:
            parsed = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            parsed = parsed.astimezone(timezone.utc)
            return parsed.strftime("%d.%m.%Y %H:%M UTC")
        except ValueError:
            return "Время публикации не указано"
