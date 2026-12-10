"""Изолированные тесты клиента NewsAPI.org без реальных сетевых запросов."""

import unittest

import httpx

from services.news_api_client import (
    NewsAPIClient,
    NewsAPIKeyError,
    NewsRateLimitError,
)


class NewsAPIClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.client = NewsAPIClient("test-api-key", "https://api.example.test/v2/everything")
        await self.client._http_client.aclose()

    async def asyncTearDown(self) -> None:
        await self.client.close()

    async def test_search_parses_newsapi_article(self) -> None:
        def api_response(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.headers.get("X-Api-Key"), "test-api-key")
            self.assertEqual(request.url.params["q"], "космос")
            self.assertNotIn("language", request.url.params)
            self.assertEqual(request.url.params["pageSize"], "5")
            return httpx.Response(
                200,
                json={
                    "status": "ok",
                    "totalResults": 1,
                    "articles": [
                        {
                            "source": {"id": "example", "name": "Example News"},
                            "author": "Редакция",
                            "title": "Новости космоса",
                            "description": "Описание",
                            "url": "https://example.com/space",
                            "urlToImage": None,
                            "publishedAt": "2026-12-02T12:30:00Z",
                            "content": "Текст",
                        }
                    ],
                },
            )

        self.client._http_client = httpx.AsyncClient(
            transport=httpx.MockTransport(api_response),
            headers={"X-Api-Key": "test-api-key"},
        )
        articles = await self.client.search_news("космос")
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].title, "Новости космоса")
        self.assertEqual(articles[0].domain, "Example News")
        self.assertIn("UTC", articles[0].published_at)

    async def test_invalid_key_raises_key_error(self) -> None:
        def api_response(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                401,
                json={"status": "error", "code": "apiKeyInvalid", "message": "Invalid API key"},
            )

        self.client._http_client = httpx.AsyncClient(
            transport=httpx.MockTransport(api_response),
            headers={"X-Api-Key": "test-api-key"},
        )
        with self.assertRaises(NewsAPIKeyError):
            await self.client.search_news("космос")

    async def test_rate_limit_raises_specific_error(self) -> None:
        def api_response(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"status": "error", "code": "rateLimited"})

        self.client._http_client = httpx.AsyncClient(
            transport=httpx.MockTransport(api_response),
            headers={"X-Api-Key": "test-api-key"},
        )
        with self.assertRaises(NewsRateLimitError):
            await self.client.search_news("космос")

    async def test_cache_avoids_repeated_http_requests(self) -> None:
        calls = 0

        def api_response(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json={"status": "ok", "articles": []})

        self.client._http_client = httpx.AsyncClient(
            transport=httpx.MockTransport(api_response),
            headers={"X-Api-Key": "test-api-key"},
        )
        await self.client.search_news("космос")
        await self.client.search_news("космос")
        self.assertEqual(calls, 1)

    def test_free_plan_window_accounts_for_24_hour_delay(self) -> None:
        date_from, date_to = NewsAPIClient._date_range("24h")
        self.assertLess(date_from, date_to)
        self.assertEqual(len(date_from), 20)
        self.assertEqual(len(date_to), 20)


if __name__ == "__main__":
    unittest.main()
