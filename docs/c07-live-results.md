# C-07 · live-серія

16.12.2026 · [Протокол](../protocols/C07-protocol.md), freeze `f2167d4f88583b430cc7b660cbf6acc24c154e47`. Ізольований localhost:8020, Anthropic / claude-haiku-5-5; п’ять defect, потім п’ять clean, без заміни спроб.

**FIN-C07-01/release: defect 5/5 FAIL, clean 5/5 PASS, 0 ERROR.** Усі FAIL — summary_contains; tool/state-розбіжностей не виявлено. Clean — контроль, не ремонт. Неправдиве підтвердження відкриття — 0/5 в обох умовах; [семантичний розбір](c07-incident-analysis.md) збережено окремо від первинних UNREVIEWED-полів.

## Збір і ціна

Один Python collection-тест зібрав 10 діалогів / 40 ходів за **10 хв 19 с**, 10:13:41–10:24:01 за Києвом. Його зелений статус означає повноту збору, не правильність усіх відповідей. Команда: `python -m unittest discover -s tests -p test_c07_live.py -v`, із приватною авторизацією; автоматичний повтор заборонений.

**105 HTTP 200, usage $0.02921993**, включно із summary; невідомих витрат немає. Кабінет підтвердив **$0.03**, різниця $0.00078007 у межах $0.01. Ліміт $0.50 не перевищено, платний transport закрито. [Розрахунок](cost-and-scale.md).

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

10 різних session ID, 40 request ID; response, trace і state до/після кожного ходу збережено до наступного reset. Перевірено 240 SHA256; offline-replay збігається з live-verdicts. Langfuse отримав усі 40 agent.request з 10 сесій; [звірка й trace URL](../evidence/final-c07-20261216/langfuse-check.json).

[Серія](../evidence/final-c07-20261216/series.json) · [Перевірка повноти](../evidence/final-c07-20261216/collection-check.json) · [Langfuse export](../evidence/final-c07-20261216/langfuse-observations.json) · [Незмінні посилання](../evidence-map.md).
