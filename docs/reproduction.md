# Відтворення локального кандидата

16.12.2026 · крок 14. **П’ять груп перевірок PASS, 0 мережевих спроб, 0 платних викликів.** [Результат](../evidence/reproduction-20261216/reproduction.json) · [Manifest кандидата](../evidence/reproduction-20261216/candidate-manifest.json).

## Що саме клоновано

Незалежний `git clone --no-hardlinks` локальної freeze-бази `f2167d4f88583b430cc7b660cbf6acc24c154e47` і явний snapshot поточного незакоміченого набору: **305 файлів, 7 810 316 байтів**, усі байти звірені за SHA256. Додатково 16 незалежних bare Git-клонів джерел; shared objects/alternates немає. Перевірка зайняла близько 45 секунд разом із клонуванням.

**Межа:** результати ще не опубліковані, тому це перевірка локального кандидата через свіжий клон бази + manifest overlay, а не перевірка повного комплекту з GitHub. Після власної переробки висновків і погодженої публікації треба перевірити точний опублікований SHA. Публічний main зараз не видається за цей snapshot.

Ключі, .env, .runtime, .venv і локальні billing/artifacts не переносилися. Використано Python **3.12.14**, стандартну бібліотеку та очищене від секретів середовище. Live/readiness flags вимкнені, socket-з’єднання Python заблоковані; Docker, стенд і модель не викликалися. Незмінний provider ledger підтверджує відсутність додаткових платних запитів.

## Результати

| Група | Результат | Доказ |
|---|---|---|
| Тести | **34 PASS, 14 SKIP, 0 FAIL/ERROR**, 48 виявлено | [JSON](../evidence/reproduction-20261216/tests.json), [log](../evidence/reproduction-20261216/logs/tests.log) |
| Документи | Strict PASS, незаповнених полів 0; бриф 715 слів, postmortem 430 без timeline | [JSON](../evidence/reproduction-20261216/documents.json) |
| Pinned-джерела | 43 файли, 150 raw judge captures, 20 історичних фактів збігаються | [JSON](../evidence/reproduction-20261216/sources.json) |
| C-07 replay | 255 хешів серії; незмінні verdicts, цитати/state, summary transform і наступний model input | [JSON](../evidence/reproduction-20261216/incident.json) |
| Ціна й масштаб | $0.02921993; формули й стан звірки на момент snapshot збігаються; актуальну звірку оновлено пізніше | [JSON](../evidence/reproduction-20261216/cost.json) |
| Посилання | 127 локальних Markdown-посилань у 13 авторських документах, помилок 0 | [Звірка](../evidence/reproduction-20261216/cross-checks.json) |

14 SKIP — це 10 readiness, 3 початкові runtime-preflight та 1 paid collection test. Вони потребують явного opt-in і **не перевірялися заново**. 34 PASS — budget fake HTTP, незалежний oracle та native capture/assertions із підставним transport. Успішний offline-replay не є новим живим доказом якості моделі. Benchmark мілісекунд закономірно відрізняється; usage, ціни та решта даних збігаються.

Секретів у клоні не було; жоден файл кандидата не змінений перевірками. Під час перевірки початкові файли також не змінювалися. Тимчасовий каталог із 17 клонами видалений після збереження JSON і logs; оригінальні репозиторії збережені.

## Повтор без API

За Python 3.12 і Git-історії потрібних джерел у сусідніх папках, із кореня aiq-final:

```powershell
$env:FINAL_C07_PAID = '0'
$env:FINAL_C07_READINESS = '0'
$env:FINAL_RUNTIME_PREFLIGHT = '0'
$env:FINAL_L08_DIR = 'D:\neoversity\paypilot-l08-eval'
$env:FINAL_STAND_DIR = 'D:\neoversity\paypilot-stand-shared'
python -m unittest discover -s tests -v
python tools/check_documents.py --json artifacts/document-check.json
python tools/verify_sources.py --source-root D:\neoversity --json artifacts/source-check.json
python -m tools.analyze_c07 --json artifacts/incident-replay.json
python -m tools.c07_costs --json artifacts/cost-replay.json
```

У цьому доказі всі ці перевірки виконані в окремому клоні з блокуванням мережі; команди вище — звичайне offline-відтворення за явно вимкнених live flags. Значення балансів у публічний комплект не включені. Авторську переробку й звірку білінгу завершено після цього snapshot; публікація та перевірка опублікованого SHA залишаються окремими кроками.


Після наданої власної переробки виконано окрему документну перевірку: strict PASS, Board Brief 801 слово, postmortem 469 без timeline. Ці тексти новіші за snapshot клонування вище; первинні докази C-07 незмінні. Перевірка опублікованого SHA лишається наступною після погодженої публікації.


Оновлення білінгу після snapshot: підтверджена витрата $0.03 узгоджується з usage $0.02921993 із точністю до цента. [Актуальна звірка](../evidence/c07-cost/billing-reconciliation.json). Історичний cost.json і logs відтворення не переписані.


Публікація: незмінні докази закріплено в [Evidence Map](../evidence-map.md). Точний SHA опублікованої гілки, результат її чистого клонування та документного CI наведені в описі PR; первинний локальний snapshot вище збережено без переписування.
