"""Проверка пользовательского ввода."""

import re


MAX_TOPIC_LENGTH = 80


def validate_topic(value: str) -> str:
    """Проверяет и нормализует поисковую тему."""

    topic = re.sub(r"\s+", " ", value).strip()
    if len(topic) < 2:
        raise ValueError("Тема слишком короткая. Введите не менее двух символов.")
    if len(topic) > MAX_TOPIC_LENGTH:
        raise ValueError(
            f"Тема слишком длинная. Максимальная длина — {MAX_TOPIC_LENGTH} символов."
        )
    if any(ord(character) < 32 for character in topic):
        raise ValueError("Тема содержит недопустимые символы.")
    return topic
