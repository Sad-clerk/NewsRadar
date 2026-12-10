# NewsRadar — Telegram-бот для поиска новостей

Учебный проект по лабораторной работе «Разработка Telegram-бота с использованием API».

## Возможности

- получение новостных публикаций по сохранённой теме;
- поиск по произвольной теме через `/search тема` или обычное сообщение;
- выбор периода поиска: доступное окно за 24 часа или за 7 дней;
- выбор количества публикаций: 5 или 10;
- изменение темы поиска по умолчанию;
- хранение пользовательских настроек в SQLite;
- обработка ошибок сети, тайм-аутов, неправильного API-ключа, превышения лимита и некорректного ответа;
- кэширование одинакового поискового запроса на 60 секунд.

## Используемые технологии

- Python 3.10+;
- `python-telegram-bot` — работа с Telegram Bot API;
- `httpx` — асинхронные HTTP-запросы к NewsAPI.org;
- NewsAPI.org — внешний REST API новостных публикаций;
- SQLite — хранение пользовательских настроек;
- `python-dotenv` — чтение секретных ключей из `.env`.

## Важное ограничение бесплатного тарифа

NewsAPI.org указывает для Developer-плана до 100 запросов в сутки и задержку публикаций около 24 часов. Этот тариф предназначен для разработки и тестирования, поэтому проект рассчитан на локальный запуск и учебную демонстрацию, а не на публичное промышленное использование. Из-за задержки бот запрашивает интервал, заканчивающийся примерно 24 часа назад.

Документация: <https://newsapi.org/docs>
Тарифы: <https://newsapi.org/pricing>
Условия: <https://newsapi.org/terms>

**Ключ GNews не подходит для NewsAPI.org.** Это разные сервисы с разной авторизацией. Нужен отдельный ключ NewsAPI.org.

## Установка и запуск в PyCharm (Windows)

1. Распакуйте архив и откройте папку `NewsRadar` в PyCharm.
2. Выберите Python 3.10 или новее.
3. Откройте Terminal в PyCharm и выполните:

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. Создайте Telegram-бота через `@BotFather` и получите токен.
5. Получите отдельный API-ключ на <https://newsapi.org/register>.
6. Скопируйте `.env.example` в `.env` и заполните две переменные:

   ```env
   TELEGRAM_BOT_TOKEN=ваш_токен_telegram
   NEWS_API_KEY=ваш_ключ_newsapi
   DATABASE_PATH=data/newsradar.db
   ```

7. Сначала проверьте доступ к новостному API:

   ```powershell
   python diagnose_news_api.py
   ```

8. Если диагностика показала успешный ответ, запустите `main.py` в PyCharm.
9. Откройте Telegram-бота и отправьте `/start`.

Не отправляйте API-ключи в чат и не добавляйте `.env` в Git. Файл уже указан в `.gitignore`.

## Команды бота

| Команда | Назначение |
|---|---|
| `/start` | Запуск и приветствие |
| `/news` | Новости по сохранённой теме |
| `/search тема` | Поиск по указанной теме |
| `/settings` | Изменение темы по умолчанию, периода и количества публикаций |
| `/help` | Справка |

Также можно отправить боту обычное текстовое сообщение — оно станет темой поиска.

## Структура проекта

```text
NewsRadar/
├── bot/
│   ├── handlers.py
│   ├── keyboards.py
│   └── formatters.py
├── models/
│   ├── news_article.py
│   └── user_settings.py
├── repositories/
│   └── settings_repository.py
├── services/
│   └── news_api_client.py
├── tests/
│   ├── test_news_api_client.py
│   └── test_models_and_storage.py
├── utils/
│   └── validators.py
├── data/
├── .env.example
├── config.py
├── diagnose_news_api.py
├── main.py
└── requirements.txt
```

## Автоматические тесты

Из корневой папки проекта:

```powershell
python -m unittest discover -s tests -v
```

Тесты используют имитацию HTTP-ответов и не расходуют лимит реального API.
