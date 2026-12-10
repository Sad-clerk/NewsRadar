"""Загрузка и проверка конфигурации приложения."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Config:
    """Параметры запуска Telegram-бота и внешнего News API."""

    telegram_token: str
    news_api_key: str
    database_path: Path
    news_api_url: str = "https://newsapi.org/v2/everything"


def load_config() -> Config:
    """Считывает переменные окружения и проверяет обязательные значения."""

    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not telegram_token or telegram_token == "PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE":
        raise RuntimeError(
            "Не задан TELEGRAM_BOT_TOKEN. Создайте файл .env на основе .env.example "
            "и вставьте токен Telegram-бота."
        )

    news_api_key = os.getenv("NEWS_API_KEY", "").strip()
    if not news_api_key or news_api_key == "PASTE_YOUR_NEWS_API_KEY_HERE":
        raise RuntimeError(
            "Не задан NEWS_API_KEY. Получите ключ NewsAPI.org и добавьте его "
            "в файл .env. Ключ GNews для этого API не подходит."
        )

    database_value = os.getenv("DATABASE_PATH", "data/newsradar.db").strip()
    database_path = Path(database_value)
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path

    return Config(
        telegram_token=telegram_token,
        news_api_key=news_api_key,
        database_path=database_path,
    )
