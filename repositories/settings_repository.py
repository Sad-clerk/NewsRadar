"""Репозиторий для сохранения настроек в SQLite."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from models.user_settings import UserSettings


class SettingsRepository:
    """Создаёт и читает пользовательские настройки из локальной базы SQLite."""

    ALLOWED_FIELDS = {"default_topic", "timespan", "max_results"}

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_table()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Открывает соединение с гарантированным закрытием после операции."""

        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _create_table(self) -> None:
        """Создаёт таблицу настроек при первом запуске."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS user_settings (
                    user_id INTEGER PRIMARY KEY,
                    default_topic TEXT NOT NULL DEFAULT 'технологии',
                    timespan TEXT NOT NULL DEFAULT '24h',
                    max_results INTEGER NOT NULL DEFAULT 5
                )
                """
            )

    def get_settings(self, user_id: int) -> UserSettings:
        """Возвращает настройки; при первом обращении создаёт запись."""

        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)",
                (user_id,),
            )
            row = connection.execute(
                "SELECT * FROM user_settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()

        if row is None:
            raise RuntimeError("Не удалось прочитать настройки пользователя.")

        return UserSettings(
            user_id=row["user_id"],
            default_topic=row["default_topic"],
            timespan=row["timespan"],
            max_results=row["max_results"],
        )

    def update_setting(self, user_id: int, field: str, value: str | int) -> None:
        """Обновляет одно поле; имя столбца сверяется с белым списком."""

        if field not in self.ALLOWED_FIELDS:
            raise ValueError("Недопустимое поле настроек.")

        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)",
                (user_id,),
            )
            connection.execute(
                f"UPDATE user_settings SET {field} = ? WHERE user_id = ?",
                (value, user_id),
            )
