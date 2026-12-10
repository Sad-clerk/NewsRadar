"""Модель пользовательских настроек."""

from dataclasses import dataclass


@dataclass(frozen=True)
class UserSettings:
    """Настройки новостной выдачи отдельного пользователя Telegram."""

    user_id: int
    default_topic: str = "технологии"
    timespan: str = "24h"
    max_results: int = 5

    def period_label(self) -> str:
        """Возвращает название выбранного периода поиска."""

        labels = {
            "24h": "За доступные 24 часа (задержка около 24 ч)",
            "7d": "За доступные 7 дней (задержка около 24 ч)",
        }
        return labels.get(self.timespan, "За последние 24 часа")
