# ⚽ FootyStats — травмы · усталость · xG (бесплатно)

Одно приложение, объединяющее три бесплатных блока данных в таблицу
`матч × команда`, готовую для модели, + веб-интерфейс и JSON API.

## Что внутри
```
footystats/
├── wsgi.py                  # Flask-приложение + кеш (SQLite) + точка входа
├── app/
│   ├── feature_builder.py   # build_features() — объединяет всё в одну таблицу
│   ├── sources/
│   │   ├── injuries_tm.py     # травмы/баны с Transfermarkt
│   │   ├── fixtures_fatigue.py# расписание + rest_days/euro_hangover/congestion
│   │   └── xg_understat.py    # xG: Understat (топ-5) + FBref (широко)
│   └── clubs/PL.json          # club_id/slug для лиги (пример — АПЛ)
├── templates/index.html     # веб-интерфейс
├── requirements.txt
├── Dockerfile               # для Render/Fly/Railway
├── Procfile                 # для Railway/Heroku-совместимых
└── render.yaml              # 1-кликовый деплой на Render (free)
```

## Локальный запуск
```bash
pip install -r requirements.txt
# вариант 1: положить токен в файл .env (скопируй из .env.example) — подхватится сам
cp .env.example .env   # и впиши FOOTBALL_DATA_KEY=...
# вариант 2: переменная окружения (имеет приоритет над .env)
export FOOTBALL_DATA_KEY=твой_бесплатный_ключ   # с football-data.org
python wsgi.py
# открой http://localhost:8000
```

> Токен читается так: переменная окружения `FOOTBALL_DATA_KEY` → если её нет, файл `.env`.
> Файл `.env` добавлен в `.gitignore` — не коммить его в публичный репозиторий.

## Как сделать ОНЛАЙН (бесплатно), по шагам

### Вариант A — Render.com (проще всего, есть free-план)
1. Залей папку в GitHub-репозиторий.
2. На render.com → **New → Blueprint** → выбери репозиторий (он подхватит `render.yaml`).
3. В разделе Environment впиши `FOOTBALL_DATA_KEY`.
4. Deploy. Получишь публичный URL вида `https://footystats.onrender.com`.

### Вариант B — Railway / Fly.io
- Railway: New Project → Deploy from GitHub → переменная `FOOTBALL_DATA_KEY`. Использует `Procfile`.
- Fly.io: `fly launch` (подхватит `Dockerfile`) → `fly secrets set FOOTBALL_DATA_KEY=...` → `fly deploy`.

### Вариант C — любой VPS
```bash
docker build -t footystats .
docker run -d -p 80:8000 -e FOOTBALL_DATA_KEY=xxx footystats
```

## Бесплатный ключ
- football-data.org → зарегистрируйся → бесплатный токен (лимит ~10 запросов/мин,
  ограниченный набор турниров). Лиги вне тарифа добивай через OpenFootball (git, оффлайн).

## Важные ограничения (бесплатные источники)
- **Transfermarkt** банит за частоту → задержки 3–6 сек + кеш 12 ч (встроено).
- **xG есть НЕ для всех лиг** → флаг `xg_available`; в модели заполняй пропуски
  средним по лиге, а не нулём.
- Free-план хостингов «засыпает» при простое — первый запрос может быть медленным.

## API
```
GET /health
GET /api/features?league=PL&season=2024&understat=EPL
```
Ответ — массив строк со всеми фичами. Результат кешируется на 12 часов.


## 🎮 Офлайн-демо-режим (без интернета и API-ключа)

Чтобы проверить интерфейс и убедиться, что всё крутится, до подключения живых источников:

- В интерфейсе включи галочку **«🎮 Демо (офлайн)»** — поля лиги/сезона/understat блокируются, грузятся синтетические данные.
- Или дёрни API напрямую: `GET /api/features?demo=1`

Демо генерирует детерминированный срез сезона (10 команд, ~12 туров, еврокубковые матчи)
и прогоняет его через **те же** функции конвейера: усталость (`rest_days`, `euro_hangover`,
`congestion_10d`), скользящий xG (`xg_roll`/`xga_roll`) и мёрдж травм. Интернет и
`FOOTBALL_DATA_KEY` не нужны. Автообновление и уведомления работают и в демо.
