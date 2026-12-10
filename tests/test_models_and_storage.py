"""Тесты модели новости и сохранения пользовательских настроек."""

import tempfile
import sqlite3
import unittest
from pathlib import Path

from models.news_article import NewsArticle
from repositories.settings_repository import SettingsRepository
from utils.validators import validate_topic


class NewsArticleTests(unittest.TestCase):
    def test_article_is_created_from_valid_api_record(self) -> None:
        article = NewsArticle.from_api(
            {
                "title": "Тестовая новость",
                "url": "https://example.com/news/1",
                "source": {"name": "Example News"},
                "publishedAt": "2026-11-29T10:00:00Z",
            }
        )

        self.assertIsNotNone(article)
        self.assertEqual(article.title, "Тестовая новость")
        self.assertEqual(article.domain, "Example News")
        self.assertIn("UTC", article.published_at)

    def test_invalid_article_is_ignored(self) -> None:
        article = NewsArticle.from_api(
            {"title": "Безопасная проверка", "url": "javascript:alert(1)"}
        )
        self.assertIsNone(article)


class SettingsRepositoryTests(unittest.TestCase):
    def test_default_settings_are_created_and_saved(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repository = SettingsRepository(Path(folder) / "settings.db")

            first_settings = repository.get_settings(12345)
            self.assertEqual(first_settings.default_topic, "технологии")
            self.assertEqual(first_settings.max_results, 5)
            self.assertFalse(hasattr(first_settings, "language"))

            repository.update_setting(12345, "default_topic", "космос")
            repository.update_setting(12345, "max_results", 10)

            saved_settings = repository.get_settings(12345)
            self.assertEqual(saved_settings.default_topic, "космос")
            self.assertEqual(saved_settings.max_results, 10)

    def test_unknown_setting_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repository = SettingsRepository(Path(folder) / "settings.db")
            with self.assertRaises(ValueError):
                repository.update_setting(12345, "unknown_column", "value")

    def test_language_setting_is_no_longer_supported(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            repository = SettingsRepository(Path(folder) / "settings.db")
            with self.assertRaises(ValueError):
                repository.update_setting(12345, "language", "english")

    def test_existing_database_with_old_language_column_still_works(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database_path = Path(folder) / "settings.db"
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    """
                    CREATE TABLE user_settings (
                        user_id INTEGER PRIMARY KEY,
                        default_topic TEXT NOT NULL DEFAULT 'технологии',
                        language TEXT NOT NULL DEFAULT 'russian',
                        timespan TEXT NOT NULL DEFAULT '24h',
                        max_results INTEGER NOT NULL DEFAULT 5
                    )
                    """
                )

            repository = SettingsRepository(database_path)
            settings = repository.get_settings(12345)
            self.assertEqual(settings.default_topic, "технологии")
            self.assertEqual(settings.timespan, "24h")
            self.assertEqual(settings.max_results, 5)
            self.assertFalse(hasattr(settings, "language"))


class TopicValidationTests(unittest.TestCase):
    def test_whitespace_is_normalized(self) -> None:
        topic = validate_topic("  искусственный   интеллект ")
        self.assertEqual(topic, "искусственный интеллект")

    def test_too_short_topic_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_topic("x")


if __name__ == "__main__":
    unittest.main()
