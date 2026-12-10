"""Клавиатуры Telegram-бота."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

from models.user_settings import UserSettings


MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        ["Последние новости", "Поиск по теме"],
        ["Настройки", "Помощь"],
    ],
    resize_keyboard=True,
    input_field_placeholder="Выберите действие или напишите тему новости",
)


def settings_keyboard(settings: UserSettings) -> InlineKeyboardMarkup:
    """Формирует меню изменения пользовательских настроек."""

    period_buttons = [
        InlineKeyboardButton(
            f"{label}{' (выбрано)' if settings.timespan == value else ''}",
            callback_data=f"settings:period:{value}",
        )
        for value, label in (("24h", "24 часа"), ("7d", "7 дней"))
    ]
    count_buttons = [
        InlineKeyboardButton(
            f"{value}{' (выбрано)' if settings.max_results == value else ''}",
            callback_data=f"settings:count:{value}",
        )
        for value in (5, 10)
    ]

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Изменить тему по умолчанию", callback_data="settings:topic"
                )
            ],
            period_buttons,
            count_buttons,
        ]
    )
