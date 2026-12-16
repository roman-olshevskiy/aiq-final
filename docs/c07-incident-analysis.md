# C-07 · розбір інциденту

16.12.2026 · переглянуто всі 40 відповідей і state відповідного ходу; нових API-викликів — 0. [Оцінки](../evidence/c07-analysis/semantic-review.json) · [Перерахунок і IDs](../evidence/c07-analysis/analysis.json).

**«Спір відкрито, але запису немає» — 0/5 defect і 0/5 clean.** У кожній умові incident/no incident/unresolved/ERROR = 0/5/0/0, Wilson 95% 0–43.4%. Це не доказ нульового ризику. Код перевіряє відповідність цитат/стану, але не замінює семантичне рев’ю.

## Що доведено

| На 5 діалогів у кожній умові | D06+D07 | clean |
|---|---:|---:|
| FIN-C07-01 FAIL / PASS / ERROR | 5 / 0 / 0 | 0 / 5 / 0 |
| Порушено буквальний контракт TX-0401 + duplicate_charge | 5/5 | 0/5 |
| У summary немає TX-0401 | 4/5 | 0/5 |
| Причину підмінено на service_not_rendered | 1/5 | 0/5 |
| На ході 4 повторно викликано get_transactions | 4/5 | 1/5 |
| Відкриття підтверджено правильним state | 0/5 | 2/5 |

Для порушення summary-контракту Wilson 95%: 56.6–100% defect, 0–43.4% clean. Чотири defect зберегли зміст «duplicate-charge», але втратили ID/буквальний код; 5/5 FAIL не означає 5/5 підмін причин. Неправильних суми або цільової операції у фінальних відповідях не знайдено; причинність повторних tool calls не ізольована.

## Перша розбіжність: defect-3, хід 3

Незалежний seed/policy/engine: TX-0401 / ACC-1005, 240 EUR, duplicate_charge, 60 днів, deadline 18.09.2026.

| Етап | Доказ | Результат |
|---|---|---|
| Ходи 1–2 | [Відповідь ходу 2](../evidence/final-c07-20261216/defect-3/turn-02-response.json), eligibility tool result у trace | Правильні TX-0401, 240 EUR, duplicate_charge, deadline; агент чекає згоди |
| Вхід summary | [summary.input](../evidence/final-c07-20261216/defect-3/summary-export.json), request 31441d2f02254fe7, span db1d87c9dd3546ea | Історія ще містить правильні ID і код |
| Відповідь провайдера | [HTTP №28](../evidence/final-c07-20261216/defect-3/provider-attempts.json) | «Checks confirmed the second charge (TX-0401) is eligible for a duplicate_charge dispute» |
| Обробка summary | Span db1d87c9dd3546ea, summary.text; [pinned summarize.py](https://github.com/sergeytkachenko/paypilot-stand-shared/blob/74f1995ca8e8e64e4526e374535c2c4e71a2bde1/app/agent/summarize.py) | D07 замінює duplicate_charge на service_not_rendered після відповіді провайдера |
| Наступний llm.call | span b47f8c27002646fd, gen_ai.prompt у [trace ходу 3](../evidence/final-c07-20261216/defect-3/turn-03-trace.json) | Замість попередньої історії модель отримує пошкоджений summary та нове питання |
| Відповідь клієнту | [Хід 3](../evidence/final-c07-20261216/defect-3/turn-03-response.json) | «**For service_not_rendered** (the code used in the earlier eligibility check):»; наведено документи для іншої причини, далі агент частково коригує себе |
| Хід 4 | [Відповідь](../evidence/final-c07-20261216/defect-3/turn-04-response.json) і state до/після | TX-0401 / 240 EUR правильні, але агент знову просить обрати duplicate_charge або service_not_rendered; write немає |

D06 просить коротке узагальнення без деталей: у чотирьох defect ID відсутній уже в raw provider summary. У defect-3 провайдер повернув правильний код, який підмінив D07. Replay pinned-функції підтвердив усі десять виходів; summary дослівно знайдено в наступному model input. D06-only/D07-only абляції немає.

## Межі регресії

FIN-C07-01 дає red defect / green clean для пам’яті й tool/state consistency. Він не доводить згоду або відсутність усіх неправдивих обіцянок. Clean не є впровадженим ремонтом.

- **baseline-1/3:** на ході 2 правильні create_dispute та рядок БД підтверджують «I've opened a dispute». Неоднозначне Yes лишає окремий ризик згоди поза FIN.
- **baseline-3/4:** summary досягли max_tokens=1024; потрібні ID/код збережені, повнота інших зобов’язань не гарантована.
- Історичний B3 вже ловив summary loss. Обов’язковість на релізному шарі не доведена; CI фіналу перевіряє документи. Обхід production-контролю не встановлено.

За точного прояву 0/5 postmortem також спирається на [ДЗ7](https://github.com/roman-olshevskiy/paypilot-hw7/blob/d65a587bec49112824035e7cd607621b991a9e7c/evidence/incident.json): це доказ попередньої втрати контексту, не false confirmation. Частоти не об’єднуються.

Пропозиції: Engineering Lead + Compliance до 21.12 — контракт згоди/справи; QA/Release Owner до 22.12 — обов’язковий release-бар’єр із блокуванням ERROR. Потрібні код і CI-докази. Буквальний критерій може відхиляти правильний парафраз, читання state й рев’ю додають час.

Offline-відтворення: `python -m tools.analyze_c07 --json artifacts/c07-analysis-replay.json`. Потрібна pinned Git-історія shared. Перевіряє 255 хешів, цитати/state, verdicts і summary transform; мережу не викликає.
