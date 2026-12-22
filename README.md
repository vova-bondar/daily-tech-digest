# daily-tech-digest

[![CI](https://github.com/vova-bondar/daily-tech-digest/actions/workflows/ci.yml/badge.svg)](https://github.com/vova-bondar/daily-tech-digest/actions/workflows/ci.yml)
[![Daily digest](https://github.com/vova-bondar/daily-tech-digest/actions/workflows/digest.yml/badge.svg)](https://github.com/vova-bondar/daily-tech-digest/actions/workflows/digest.yml)

Ежедневный дайджест новостей из дата-инженерии и ML. Каждое утро в 07:17 по Москве GitHub Actions собирает свежие статьи с arXiv, Хабра, инженерных блогов, релизов на GitHub и Hacker News, выкидывает дубли и всё, что не по теме, и присылает выпуск в Telegram. Архив выпусков лежит на [GitHub Pages](https://vova-bondar.github.io/daily-tech-digest/).

Темы: LLM, AI, AI в математике, DWH, data lake, бигтех, IT-индустрия, ClickHouse, SQL, Python, C/C++ и computer science.

## Как выглядит выпуск

```markdown
# Дайджест за 20 декабря 2026

## LLM

### [Справка llama.cpp: параметры сэмплирования](https://habr.com/ru/articles/1114766)
_Хабр_

Коротко про основные параметры llama.cpp: что делает каждый, какие значения
ставить и чем они отличаются на практике.

## ClickHouse

### [ClickHouse/ClickHouse: v25.12](https://github.com/ClickHouse/ClickHouse/releases/...)
_GitHub Releases_

...

Просмотрено 303, новых 117, в выпуске 20.
```

По воскресеньям дополнительно выходит «Главное за неделю»: пять самых важных материалов за семь дней.

## Как это работает

```
источники ──> дедупликация ──> только новые ──> фильтр по темам ──> оценка LLM
                                   │                                    │
                              SQLite-история                            v
                                                    Markdown, сайт <── выжимки LLM ──> Telegram
```

1. **Сбор.** У каждого источника свой класс в `src/digest/sources`: RSS, arXiv API, хабы Хабра, GitHub Releases API, топ Hacker News. Если источник не ответил, выпуск всё равно собирается, а в конце пишется, кто молчал.
2. **Дубли.** Ссылки приводятся к одному виду (без `utm_*`, `www`, версий arXiv и pdf-ссылок), похожие заголовки склеиваются (`dedup.py`).
3. **История.** Всё, что уже попадало в выпуск, хранится в SQLite, поэтому одна статья не придёт дважды (`storage.py`).
4. **Фильтр.** Для каждой статьи считается балл по ключевым словам тем из `config.yaml` с весами (`filtering.py`).
5. **LLM.** Модель ставит оценку от 0 до 10 и пишет выжимку в две-три строки на русском (`rerank.py`, `summarize.py`). Работает с GigaChat или любым OpenAI-совместимым API. Если модель недоступна, порядок остаётся по баллам, а вместо выжимки берётся начало описания.
6. **Доставка.** Markdown-файл, страница на сайте и сообщение в Telegram (`render.py`, `delivery.py`, `site.py`).

## Запуск у себя

Нужен Python 3.12.

```bash
git clone https://github.com/vova-bondar/daily-tech-digest.git
cd daily-tech-digest
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

digest run --dry-run
```

`--dry-run` печатает выпуск в консоль и ничего не сохраняет. Без флага выпуск ляжет в `digests/`, история в `data/history.sqlite`.

Другие команды:

```bash
digest run --since-hours 48
digest weekly
python -m digest.site digests site
```

Тесты и линтер:

```bash
make test
make lint
```

То же самое в Docker. Ключи кладутся в `.env`, выпуски и история остаются в `digests/` и `data/` рядом с проектом:

```bash
make docker-build
make docker-run
```

## Настройка

Источники и темы задаются в [`config.yaml`](config.yaml). Чтобы добавить тему, достаточно имени, ключевых слов и веса:

```yaml
topics:
  - name: ClickHouse
    keywords: [clickhouse, mergetree]
    weight: 2.0
```

Короткие слова (до трёх букв, например `sql` или `c`) ищутся целиком, длинные ещё и как начало слова, так что `данн` найдёт «данные» и «данных».

Переменные окружения:

| Переменная | Зачем |
|---|---|
| `GIGACHAT_AUTH_KEY` | ключ авторизации GigaChat, по умолчанию модель `GigaChat-2-Pro` |
| `LLM_API_KEY` | ключ любого OpenAI-совместимого API, по умолчанию OpenRouter и `meta-llama/llama-3.3-70b-instruct:free` |
| `DIGEST_LLM_URL` | свой адрес chat completions |
| `DIGEST_MODEL` | своя модель |
| `TELEGRAM_BOT_TOKEN` | токен бота от @BotFather |
| `TELEGRAM_CHAT_ID` | куда слать; если пусто, бот берёт чат последнего, кто написал ему `/start` |
| `GITHUB_TOKEN` | для GitHub Releases API, чтобы не упираться в лимит запросов |

## Свой экземпляр на GitHub Actions

1. Сделайте форк.
2. В Settings → Pages выберите Source: **GitHub Actions**.
3. В Settings → Secrets and variables → Actions добавьте `TELEGRAM_BOT_TOKEN` и ключ модели: `GIGACHAT_AUTH_KEY` (ключ авторизации из [личного кабинета GigaChat API](https://developers.sber.ru/studio)) или `LLM_API_KEY` для OpenRouter и других OpenAI-совместимых сервисов. Без ключа выпуск тоже соберётся, только без выжимок.
4. Напишите своему боту `/start`.
5. Запустите workflow **Daily digest** вручную во вкладке Actions или дождитесь утра.

История и выпуски хранятся в отдельной ветке `data`, поэтому в `main` остаётся только код.

## Лицензия

[MIT](LICENSE)
