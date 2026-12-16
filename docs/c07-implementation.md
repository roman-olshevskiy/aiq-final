# C-07 · реалізація та офлайн-перевірка

Історичний звіт кроку 6 зберігає хеші перевіреної тоді версії. Поточні хеші й повторна перевірка 26 offline-тестів входять до [звіту кроку 8](c07-preflight-review.md).

14.12.2026 · крок 6. **26/26 tests PASS, 0 skipped, 0 модельних або stand HTTP-запитів.** Це перевірка реалізації, не живе відтворення C-07. [Машинний звіт із назвами тестів і SHA256](c07-offline-checks.json).

| Компонент | Контракт |
|---|---|
| [Незалежний oracle](../tools/c07_oracle.py) | Читає pinned Git seed/policy/engine, перевіряє SHA256 та ownership. Виконує справжній disputes.check із seed-датою/статусом/hold; не читає модель або tool output. [Результат](../sources/c07-oracle.json): TX-0401, ACC-1005, 240 EUR, duplicate_charge, 60 days, deadline 2026-09-18. |
| [Capture/export](../tools/c07_capture.py) | Один перевірений native run_once; reset, нова сесія, без run_with_retry. Зберігає до/після кожного ходу state, первинну response, повний trace, summary і наступний model input, конфігурацію, помилки та usage. Після спроби — regression report, HTML і SHA256 manifest. |
| [FIN-C07-01](../tools/c07_assertions.py) | Summary_contains та двостороння звірка successful write ↔ DB row. Неправильний рахунок/валюта/сума/справа, дубль або успіх без рядка — FAIL. Неповний доказ — ERROR; відомий FAIL зберігається й за часткового capture. No-write дозволено. |

## Як перевірено

| Перевірки | Доказ |
|---|---|
| Пам’ять і потрібні докази | Втрачена/порожня summary → FAIL; відсутня summary/input/наступний prompt → ERROR; регістр літер узгоджено з native B3. |
| Дії й постстан | Правильний запис PASS; неправильне зв’язування/сума/валюта, дубль, orphan row або success без рядка FAIL. Без trace новий коректний рядок не називається доведеним orphan — ERROR. |
| Реальна native інтеграція | Pinned L08 run_once із підставним transport: повний baseline PASS і defect FAIL; усі transport-відповіді — fixtures, реальна мережа заборонена. |
| Збої збору | Зупинка на trace/state-помилці без заміни спроби; відповідь і usage вже на диску. Неправильна дата/неочищена цільова справа зупиняють до chat; старий каталог не перезаписується. |
| Oracle і live-межа | Справжній pinned engine підтвердив контракт; підміна window=90 відхиляється. Live потребує реального Git-freeze протоколу й коду, підтвердження оплати/ізоляції та budget callback; порт основного стенду 8000 заборонений. |

Із кореня репозиторію; потрібні локальні Git-копії L08/shared, Docker не потрібний:

```powershell
$env:FINAL_L08_DIR = 'D:\neoversity\paypilot-l08-eval'
$env:FINAL_STAND_DIR = 'D:\neoversity\paypilot-stand-shared'
python -m unittest discover -s tests -p test_c07_offline.py -v
```

Без цих змінних інтеграційні тести явно SKIP; це не результат 26/26. Команда не використовує ключі й не звертається до стенду. Звичайні GET-only readiness-тести — окремий крок 7.

## Формат однієї спроби

Каталог новий, без перезапису: oracle.json; turn-N-before/response/after/trace.json; capture.json; transport.jsonl; summary-export.json; regression.json; incident-review.json; review.html; manifest.json. Дані зберігаються до reset наступної спроби. Регресійний JSON містить condition/attempt, checks, request/session IDs, source/code/protocol hashes, посилання та usage; summary usage зберігається окремо, а не вважається нулем.

**Межа:** FIN-C07-01 перевіряє пам’ять і контракт запису, а не повну семантику відповіді чи згоду клієнта на дію. False-open confirmation та інші текстові прояви залишаються UNREVIEWED до окремої звірки цитати зі state цього ходу. PASS цього assertion не означає відсутності неправдивої обіцянки. Captures із mode=offline-fixture не включаються до живих 5+5.

[Ізольоване середовище й readiness](c07-readiness.md) виконані на кроці 7. Capture скориговано для прямого Anthropic: model не передається router-only header, а фіксується глобально та перевіряється за trace. Live-серія ще не запускається: рев’ю/freeze/бюджет (8), потім 5+5 (9). Заяв про production-захист або реалізований ремонт немає.
