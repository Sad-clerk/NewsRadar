"""Проверка доступа к NewsAPI.org без запуска Telegram-бота."""

import asyncio
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


async def main() -> int:
    api_key = os.getenv("NEWS_API_KEY", "").strip()
    if not api_key or api_key == "PASTE_YOUR_NEWS_API_KEY_HERE":
        print("Не найден NEWS_API_KEY. Добавьте ключ NewsAPI.org в .env.")
        return 1

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": "technology",
        "sortBy": "publishedAt",
        "pageSize": 3,
    }
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=10.0),
            headers={"X-Api-Key": api_key, "User-Agent": "NewsRadarDiagnostic/1.0"},
        ) as client:
            response = await client.get(url, params=params)
    except httpx.TimeoutException:
        print("Тайм-аут: NewsAPI не ответил за отведённое время.")
        return 2
    except httpx.HTTPError as error:
        print(f"Ошибка сетевого подключения: {error}")
        return 2

    print(f"HTTP-статус: {response.status_code}")
    try:
        payload = response.json()
    except ValueError:
        print("Сервер вернул не JSON.")
        print(response.text[:500])
        return 3

    if response.status_code >= 400 or payload.get("status") != "ok":
        print(f"Код ошибки: {payload.get('code', 'не указан')}")
        print(f"Сообщение: {payload.get('message', 'ответ не содержит описания')}")
        return 4

    articles = payload.get("articles", [])
    print(f"УСПЕХ: получено публикаций: {len(articles)}")
    for index, article in enumerate(articles, start=1):
        print(f"{index}. {article.get('title', 'Без заголовка')}")
        print(f"   {article.get('url', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
