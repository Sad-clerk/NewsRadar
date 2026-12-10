"""Форматирование новостных публикаций для Telegram."""

from html import escape

from models.news_article import NewsArticle


TELEGRAM_SAFE_MESSAGE_LENGTH = 3500


def format_articles(topic: str, articles: list[NewsArticle]) -> list[str]:
    """Формирует одно или несколько HTML-сообщений с новостями."""

    if not articles:
        return [
            f"По теме <b>{escape(topic)}</b> ничего не найдено. "
            "Попробуйте изменить формулировку или период поиска."
        ]

    messages: list[str] = []
    current = f"<b>Новости по теме: {escape(topic)}</b>\n\n"

    for index, article in enumerate(articles, start=1):
        block = (
            f"<b>{index}. <a href=\"{escape(article.url, quote=True)}\">"
            f"{escape(article.title)}</a></b>\n"
            f"Источник: {escape(article.domain)}\n"
            f"Дата: {escape(article.published_at)}\n\n"
        )

        if len(current) + len(block) > TELEGRAM_SAFE_MESSAGE_LENGTH and current.strip():
            messages.append(current.rstrip())
            current = ""
        current += block

    if current.strip():
        messages.append(current.rstrip())

    return messages
