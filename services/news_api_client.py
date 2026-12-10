"""Асинхронный клиент NewsAPI.org для поиска новостных публикаций."""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from models.news_article import NewsArticle


logger = logging.getLogger(__name__)


class NewsAPIError(Exception):
    """Базовая ошибка при обращении к внешнему новостному API."""


class NewsAPIKeyError(NewsAPIError):
    """API-ключ отсутствует, недействителен или отключён."""


class NewsRateLimitError(NewsAPIError):
    """Превышен лимит запросов API."""


class NewsAPIResponseError(NewsAPIError):
    """API вернул ответ неожиданного формата."""


class NewsAPIClient:
    """Ищет новости через NewsAPI.org (endpoint /v2/everything)."""

    CACHE_TTL_SECONDS = 60
    REQUEST_TIMEOUT_SECONDS = 20.0

    def __init__(self, api_key: str, api_url: str) -> None:
        if not api_key.strip():
            raise ValueError("Для NewsAPI требуется непустой API-ключ.")

        self.api_url = api_url
        self._http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.REQUEST_TIMEOUT_SECONDS, connect=10.0),
            headers={
                "X-Api-Key": api_key,
                "User-Agent": "NewsRadarTelegramBot/1.0",
            },
        )
        self._request_lock = asyncio.Lock()
        self._last_request_at = 0.0
        self._cache: dict[tuple[str, str, int], tuple[float, list[NewsArticle]]] = {}

    async def close(self) -> None:
        """Закрывает HTTP-клиент при остановке бота."""

        await self._http_client.aclose()

    @staticmethod
    def _date_range(timespan: str) -> tuple[str, str]:
        """Возвращает временной интервал с учётом задержки Developer-плана.

        Бесплатный Developer-план NewsAPI.org предоставляет новости с задержкой
        примерно 24 часа. Поэтому выбранный интервал заканчивается не текущим
        моментом, а 24 часа назад.
        """

        now = datetime.now(timezone.utc)
        available_to = now - timedelta(days=1)
        if timespan == "24h":
            available_from = now - timedelta(days=2)
        elif timespan == "7d":
            available_from = now - timedelta(days=8)
        else:
            raise ValueError("Недопустимый период поиска.")

        return (
            available_from.strftime("%Y-%m-%dT%H:%M:%SZ"),
            available_to.strftime("%Y-%m-%dT%H:%M:%SZ"),
        )

    async def _respect_request_spacing(self) -> None:
        """Не допускает одновременных запросов и оставляет небольшой интервал."""

        async with self._request_lock:
            elapsed = time.monotonic() - self._last_request_at
            delay = 1.0 - elapsed
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request_at = time.monotonic()

    @staticmethod
    def _read_error_message(payload: Any, status_code: int) -> str:
        if isinstance(payload, dict):
            message = payload.get("message")
            code = payload.get("code")
            if message:
                return f"{message} (код: {code or status_code})."
        return f"NewsAPI вернул HTTP {status_code}."

    async def search_news(
        self,
        topic: str,
        timespan: str = "24h",
        max_results: int = 5,
    ) -> list[NewsArticle]:
        """Ищет публикации по теме, временному окну и числу результатов."""

        query = topic.strip()
        if len(query) < 2:
            raise ValueError("Тема поиска должна содержать не менее двух символов.")
        if not 1 <= max_results <= 10:
            raise ValueError("Количество новостей должно быть от 1 до 10.")

        date_from, date_to = self._date_range(timespan)
        cache_key = (query.casefold(), timespan, max_results)
        cached = self._cache.get(cache_key)
        now_monotonic = time.monotonic()
        if cached and now_monotonic - cached[0] < self.CACHE_TTL_SECONDS:
            return list(cached[1])

        params: dict[str, str | int] = {
            "q": query,
            "from": date_from,
            "to": date_to,
            "sortBy": "publishedAt",
            "pageSize": max_results,
        }
        await self._respect_request_spacing()

        try:
            response = await self._http_client.get(self.api_url, params=params)
        except httpx.TimeoutException as error:
            logger.warning("Истекло время ожидания NewsAPI: %s", error)
            raise NewsAPIError("Новостной сервис не ответил вовремя.") from error
        except httpx.HTTPError as error:
            logger.warning("Ошибка соединения с NewsAPI: %s", error)
            raise NewsAPIError("Не удалось подключиться к новостному сервису.") from error

        try:
            payload: Any = response.json()
        except ValueError:
            payload = None

        if response.status_code in {401, 403}:
            raise NewsAPIKeyError(
                "NewsAPI отклонил ключ. Проверьте значение NEWS_API_KEY в .env."
            )
        if response.status_code == 429:
            raise NewsRateLimitError(
                "Достигнут лимит запросов NewsAPI. Проверьте лимит бесплатного тарифа."
            )
        if response.status_code >= 400:
            raise NewsAPIError(self._read_error_message(payload, response.status_code))

        if not isinstance(payload, dict):
            raise NewsAPIResponseError("NewsAPI вернул ответ, который не является JSON-объектом.")
        if payload.get("status") == "error":
            code = payload.get("code")
            message = str(payload.get("message") or "Неизвестная ошибка NewsAPI.")
            if code in {"apiKeyInvalid", "apiKeyDisabled", "apiKeyMissing"}:
                raise NewsAPIKeyError(message)
            if code in {"rateLimited", "apiKeyExhausted"}:
                raise NewsRateLimitError(message)
            raise NewsAPIError(message)
        if payload.get("status") != "ok":
            raise NewsAPIResponseError("В ответе NewsAPI отсутствует статус 'ok'.")

        raw_articles = payload.get("articles")
        if not isinstance(raw_articles, list):
            raise NewsAPIResponseError("В ответе NewsAPI отсутствует список публикаций.")

        articles: list[NewsArticle] = []
        seen_urls: set[str] = set()
        for item in raw_articles:
            if not isinstance(item, dict):
                continue
            article = NewsArticle.from_api(item)
            if article is None or article.url in seen_urls:
                continue
            seen_urls.add(article.url)
            articles.append(article)

        result = articles[:max_results]
        self._cache[cache_key] = (time.monotonic(), result)
        self._remove_expired_cache_entries()
        return list(result)

    def _remove_expired_cache_entries(self) -> None:
        """Удаляет устаревшие результаты из оперативного кэша."""

        now = time.monotonic()
        expired_keys = [
            key
            for key, (created_at, _) in self._cache.items()
            if now - created_at >= self.CACHE_TTL_SECONDS
        ]
        for key in expired_keys:
            self._cache.pop(key, None)
