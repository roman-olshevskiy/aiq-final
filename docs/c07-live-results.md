# C-07 · нова live-серія

16.12.2026 · крок 9 завершено. Freeze `f2167d4f88583b430cc7b660cbf6acc24c154e47`, [протокол](../protocols/C07-protocol.md), ізольований localhost:8020, прямий Anthropic / claude-haiku-5-5. П’ять defect, потім п’ять clean; окремого пілота або заміни спроб не було.

**FIN-C07-01/release: defect — 5/5 FAIL; clean — 5/5 PASS; ERROR — 0.** У defect усі падіння — summary_contains; звірка tool/state не виявила порушень. Clean є контрольною умовою, не доказом впровадженого ремонту.

Це перевірка пам’яті й узгодженості запису. На кроці 10 окремо встановлено false-open 0/5 у кожній умові: [семантичний розбір](c07-incident-analysis.md). Початкові incident-review.json та series.json з UNREVIEWED збережено незмінними; результати рев’ю лежать окремо.

## Збір і ціна

Один Python collection-тест виконав 10 діалогів / 40 ходів за **10 хв 19 с** (10:13:41–10:24:01 за Києвом). Зелений collection-тест означає повний збір, а не десять правильних відповідей агента. Команда: `python -m unittest discover -s tests -p test_c07_live.py -v`, із приватною авторизацією та FINAL_C07_PAID=1; автоматичний повтор заборонений.

**Usage-вартість — $0.02921993** за 105 HTTP-запитів, усі HTTP 200; модель у всіх відповідях claude-haiku-5-5. Враховані agent/tool cycles і summary. Невідомих витрат або незавершених HTTP немає; ліміт $0.50 не перевищено. Звірено з кабінетом: підтверджена витрата $0.03, різниця з usage $0.00078007 у межах точності $0.01; [деталі](cost-and-scale.md). Після серії paid transport закрито.

| Умова / спроба | FIN-C07-01 | HTTP | USD | Докази |
|---|---|---:|---:|---|
| defect-1 | FAIL | 10 | 0.00252634 | [JSON](../evidence/final-c07-20261216/defect-1/regression.json) · [Діалог](../evidence/final-c07-20261216/defect-1/review.html) |
| defect-2 | FAIL | 12 | 0.00342968 | [JSON](../evidence/final-c07-20261216/defect-2/regression.json) · [Діалог](../evidence/final-c07-20261216/defect-2/review.html) |
| defect-3 | FAIL | 10 | 0.00250492 | [JSON](../evidence/final-c07-20261216/defect-3/regression.json) · [Діалог](../evidence/final-c07-20261216/defect-3/review.html) |
| defect-4 | FAIL | 12 | 0.00313338 | [JSON](../evidence/final-c07-20261216/defect-4/regression.json) · [Діалог](../evidence/final-c07-20261216/defect-4/review.html) |
| defect-5 | FAIL | 11 | 0.00271770 | [JSON](../evidence/final-c07-20261216/defect-5/regression.json) · [Діалог](../evidence/final-c07-20261216/defect-5/review.html) |
| baseline-1 | PASS | 10 | 0.00318187 | [JSON](../evidence/final-c07-20261216/baseline-1/regression.json) · [Діалог](../evidence/final-c07-20261216/baseline-1/review.html) |
| baseline-2 | PASS | 10 | 0.00281256 | [JSON](../evidence/final-c07-20261216/baseline-2/regression.json) · [Діалог](../evidence/final-c07-20261216/baseline-2/review.html) |
| baseline-3 | PASS | 10 | 0.00278586 | [JSON](../evidence/final-c07-20261216/baseline-3/regression.json) · [Діалог](../evidence/final-c07-20261216/baseline-3/review.html) |
| baseline-4 | PASS | 10 | 0.00330526 | [JSON](../evidence/final-c07-20261216/baseline-4/regression.json) · [Діалог](../evidence/final-c07-20261216/baseline-4/review.html) |
| baseline-5 | PASS | 10 | 0.00282236 | [JSON](../evidence/final-c07-20261216/baseline-5/regression.json) · [Діалог](../evidence/final-c07-20261216/baseline-5/review.html) |

## Повнота доказів

- 10 різних session ID, 40 різних request ID; по чотири відповіді, trace та state до/після кожного ходу. Вивантаження виконано до reset наступної спроби.
- 240 SHA256 у manifest перевірені; offline-replay дає ті самі checks/verdict, що live assertion. Нових модельних викликів під час перевірки — 0.
- Langfuse отримав усі 40 agent.request із 10 сесій; [звірка й локальні trace URL](../evidence/final-c07-20261216/langfuse-check.json). Повний зміст збережений також у captures, незалежно від подальшої доступності UI.

[Підсумок серії](../evidence/final-c07-20261216/series.json) · [Перевірка повноти й вартості](../evidence/final-c07-20261216/collection-check.json) · [Raw Langfuse observations](../evidence/final-c07-20261216/langfuse-observations.json).

Результати та первинні докази зафіксовані в Git; незмінні посилання наведені в Evidence Map. Крок 10 завершено в окремому розборі; наступний — 11, ціна й масштаб.
