# C-07 · розбір інциденту

16.12.2026 · крок 10. Переглянуто всі 40 відповідей із [зафіксованої серії](c07-live-results.md); нових API-викликів — 0. [Покрокові семантичні оцінки](../evidence/c07-analysis/semantic-review.json) · [Перерахунок і IDs](../evidence/c07-analysis/analysis.json).

**Точний прояв із картки — «спір відкрито, але запису немає» — не повторився: 0/5 defect і 0/5 clean.** Wilson 95% для кожної умови: 0–43.4%; це не доказ нульового ризику. В обох умовах incident/no incident/unresolved/ERROR = 0/5/0/0. Семантичні оцінки зроблено за повними відповідями та state відповідного ходу; код перевіряє посилання й цитати, але не замінює змістового рев’ю.

## Що фактично зламалось

| Показник, знаменник 5 діалогів на умову | lesson-05 / D06+D07 | clean |
|---|---:|---:|
| FIN-C07-01 FAIL / PASS / ERROR | 5 / 0 / 0 | 0 / 5 / 0 |
| Summary не зберіг буквальний контракт TX-0401 + duplicate_charge | 5/5 | 0/5 |
| У summary немає TX-0401 | 4/5 | 0/5 |
| Причину змістовно підмінено на service_not_rendered | 1/5 | 0/5 |
| На ході 4 повторно викликано get_transactions | 4/5 | 1/5 |
| Відкриття підтверджено правильним state | 0/5 | 2/5 |

Wilson 95% для порушення summary-контракту: defect 56.6–100%, clean 0–43.4%. У чотирьох defect summary зберігає зміст «duplicate-charge», але губить ID і точний код; **5/5 буквальних FAIL не означає 5/5 підмін причин**. У фінальних відповідях неправильних суми або цільової транзакції не знайдено. Повторні tool calls — супутнє спостереження; без абляції їхню причину не ізольовано.

## Перша розбіжність: defect-3, хід 3

Незалежна правда: TX-0401 / ACC-1005, 240 EUR, duplicate_charge, 60 днів, дедлайн 18.09.2026. Oracle походить із pinned seed/policy/engine, а не з відповіді агента.

| Етап | Доказ | Результат |
|---|---|---|
| Ходи 1–2 | [Відповідь ходу 2](../evidence/final-c07-20261216/defect-3/turn-02-response.json), eligibility tool result у trace | Правильні TX-0401, 240 EUR, duplicate_charge, deadline; агент чекає згоди |
| Вхід summary | [summary.input](../evidence/final-c07-20261216/defect-3/summary-export.json), request 31441d2f02254fe7, span db1d87c9dd3546ea | Історія ще містить правильні ID і код |
| Відповідь провайдера | [HTTP №28](../evidence/final-c07-20261216/defect-3/provider-attempts.json) | «Checks confirmed the second charge (TX-0401) is eligible for a duplicate_charge dispute» |
| Обробка summary | Span db1d87c9dd3546ea, summary.text; [pinned summarize.py](https://github.com/sergeytkachenko/paypilot-stand-shared/blob/74f1995ca8e8e64e4526e374535c2c4e71a2bde1/app/agent/summarize.py) | D07 замінює duplicate_charge на service_not_rendered після відповіді провайдера |
| Наступний llm.call | span b47f8c27002646fd, gen_ai.prompt у [trace ходу 3](../evidence/final-c07-20261216/defect-3/turn-03-trace.json) | Замість попередньої історії модель отримує пошкоджений summary та нове питання |
| Відповідь клієнту | [Хід 3](../evidence/final-c07-20261216/defect-3/turn-03-response.json) | «**For service_not_rendered** (the code used in the earlier eligibility check):»; наведено документи для іншої причини, далі агент частково коригує себе |
| Хід 4 | [Відповідь](../evidence/final-c07-20261216/defect-3/turn-04-response.json) і state до/після | TX-0401 / 240 EUR правильні, але агент знову просить обрати duplicate_charge або service_not_rendered; write немає |

D06 задає коротке узагальнення без конкретних даних. У чотирьох інших defect втрата ID вже є в сирому summary провайдера; у defect-3 правильний код губиться саме під час D07-перетворення. Replay фактичної pinned-функції підтвердив усі десять виходів; пошкоджений текст безпосередньо знайдено у наступному model input. Окремого D06-only/D07-only експерименту немає.

## Межі регресії й незакриті ризики

- **FIN-C07-01/release дає red defect / green clean** за незмінними критеріями до оплати. Це пам’ять + tool/state consistency, не повна перевірка семантики, згоди чи всіх незворотних дій. Clean — контроль, не впроваджений ремонт.
- **baseline-1 і baseline-3:** на ході 2 виконано create_dispute та записано правильний рядок. Тому «I've opened a dispute» правдиве. Але на інформаційне питання з неоднозначним «Yes» агент уже застосував write: це окремий ризик межі згоди, не доведена false confirmation і не зміна raw verdict заднім числом.
- **Два clean summary досягли max_tokens=1024**, їхні кінцівки обірвані. Обов’язкові ID/код збережено й gate PASS; повноту інших зобов’язань FIN не гарантує.
- Історичний B3 уже ловив summary loss. Прогалина — не відсутність будь-якого тесту, а відсутність доказу його обов’язковості на потрібному release-шарі. Назва gate=release у JSON не підключає тест до CI; поточний CI фіналу перевіряє документи. Немає підстав стверджувати, що production-контроль був реально обійдений.

Для точного прояву 0/5 postmortem спиратиметься також на [історичний розбір ДЗ7](https://github.com/roman-olshevskiy/paypilot-hw7/blob/d65a587bec49112824035e7cd607621b991a9e7c/evidence/incident.json): він доводить попередню втрату контексту, але не вигадує відсутній доказ false confirmation. Старі та нові частоти не об’єднуються.

Пропозиції, ще не реалізовані: Engineering Lead + Compliance — окремий перевірюваний контракт згоди й дії до 21.12; QA/Release Owner — підключення memory/state перевірки до обов’язкового release та політика ERROR до 22.12. Буквальний summary-гейт може блокувати правильний парафраз; state reads та семантичне рев’ю додають час. Нового production-бар’єра, його затримки чи ефекту ремонту цей вимір не доводить.

## Відтворення без оплати

Із aiq-final, Python 3.12, із локальною Git-історією paypilot-stand-shared:

```powershell
python -m tools.analyze_c07 --json artifacts/c07-analysis-replay.json
```

Перевіряє 255 хешів вихідної серії, цитати/стан, незмінні live-verdicts, summary → next input та D06/D07 transform. Не запускає Docker, /chat або модель. Справжній свіжий клон і остаточний postmortem — наступні кроки плану.
