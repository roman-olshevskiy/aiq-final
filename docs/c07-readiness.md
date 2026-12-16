# C-07 · ізольоване середовище й readiness

Історичний результат кроку 7; актуальна перевірка після додавання аудиту — [крок 8: 44/44, з них readiness 10/10](c07-preflight-review.md).

14.12.2026 · **9/9 readiness PASS**, 0 skipped. [Результати, image ID і пакети](c07-readiness.json). Модельних запитів, /chat і reset — **0**. Capture compatibility після виправлення header: **26/26 offline PASS на Python 3.12.14** ([звіт](c07-offline-checks.json)).

## Що готове

| Перевірка | Результат |
|---|---|
| Ізольований сервіс | localhost:8020, Compose aiq-final-c07; власні c07-data/c07-traces; томи не перетинаються з основним стендом |
| Код у контейнері | SHA256 встановлених app/prompts/profiles/scripts/specs/requirements відповідають Git archive 74f1995; image ID й 40 package versions записано |
| Provider/model | Прямий Anthropic, claude-haiku-5-5; ключ наявний і збігається з локальним джерелом, значення не публікується |
| Умови B3 | GET health із request settings активує clean або lesson-05/D06/D07 і summarize_after=2; глобальні налаштування після GET незмінні |
| Clock/prompt | 2026-09-15T10:00:00Z; base.v1 |
| Стан/seed | TX-0401 → ACC-1005 → CUS-0004, 240 EUR; початкових спорів за TX-0401 немає |
| Trace/Langfuse | TRACE_CAPTURE_CONTENT=1, TRACE_TAG=final-c07; UI й автентифіковане читання observations API доступні |
| Export | Тимчасовий локальний файл успішно записано/прочитано в artifacts; значення секретів у звіт не потрапляють |
| Основні сервіси | IDs, startup times і mounts основного стенду та Langfuse незмінні |

## Відтворення

Docker і наявний локальний Langfuse мають працювати. Із кореня aiq-final; підготовка відмовляється перезаписувати існуючий .runtime:

```powershell
python tools/prepare_c07_runtime.py --stand-repo D:\neoversity\paypilot-stand-shared --env-source D:\neoversity\paypilot-stand-shared\.env
$env:FINAL_STAND_SOURCE = (Resolve-Path .runtime/stand).Path
$env:FINAL_STAND_ENV = (Resolve-Path .runtime/stand.env).Path
$env:FINAL_TRACE_NETWORK = 'paypilot-stand-shared_default'
$env:FINAL_PROJECT_ROOT = (Get-Location).Path
docker compose -f infra/compose.c07.yaml up -d --build stand
$env:FINAL_C07_READINESS = '1'
$env:SERVICE_URL = 'http://localhost:8020'
python -m unittest discover -s tests -p test_c07_readiness.py -v
Remove-Item Env:FINAL_C07_READINESS
```

Після вже виконаної підготовки першу команду пропустити; не видаляти дані заради повторного readiness. Приватний .runtime/stand.env і копія pinned-джерела ігноруються Git. У прикладі використовується ключ зі shared .env локально, без зміни цього файла. Для зупинки лише ізольованого контейнера — `docker compose -f infra/compose.c07.yaml stop stand` із чотирма FINAL_* змінними з прикладу; не використовувати volume cleanup після збору доказів.

Git archive на Windows спершу дав CRLF-байти. Експорт переведено на явні core.autocrlf=false/core.eol=lf: Git-джерело та критерії не змінені. Requirements кіта містять відкриті >= версії: повторний build може встановити інші пакети. До платного freeze використовувати перевірений image ID й записані версії; rebuild потребує повторної readiness.

## Виявлені несумісності

1. Початкова серія: 7 PASS, 2 ERROR. Перевірка X-Stand-Settings із прямим Anthropic model ID дала 400: цей header перевіряє router whitelist. Capture виправлено — передаються лише оригінальні B3 settings; модель задається глобально в ізольованому контейнері й перевіряється за env/trace. Модель або репліки не змінювалися.
2. Legacy GET /api/public/traces дав 404 у локальному Langfuse 4.69.0/events_only. Друга серія: 8 PASS, 1 ERROR. Readiness переведено на bounded GET /api/public/v2/observations; третя серія 9/9 PASS. Це відповідає [документації API v4](https://langfuse.com/docs/api-and-data-platform/features/public-api#v2). Pinned exporter уже використовує OTLP і x-langfuse-ingestion-version:4; [вимоги до v4 ingestion](https://langfuse.com/integrations/native/opentelemetry/migration-to-v4.md) перевірено без модифікації стенду.

## Що цим не доведено

API-авторизацію моделі, її фактичну відповідь, запис нового agent trace у Langfuse, частоту інциденту й live FIN-C07-01 ще не перевіряли. Ці перевірки належать платній серії після freeze та нового бюджету фіналу. Успіх GET/readiness не є green регресійним C-07 або production approval.
