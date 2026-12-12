# PayPilot · Launch Readiness Assessment

Матеріали для здачі в LMS. Мандат — **Ship it**.

Цей PR готує каркас фінального проєкту: документи ще містять поля для заповнення. Зелена перевірка каркаса не означає готовність рішення чи перевірену якість PayPilot.

| Документ | Призначення |
|---|---|
| [LRA](lra.md) | Сім питань CEO, ключові числа й походження |
| [Board Brief](board-brief.md) | Рішення для CEO, до 900 слів |
| [Incident Postmortem](incident-postmortem.md) | C-07 для Compliance, до 700 слів без таблиці хронології |
| [Evidence Map](evidence-map.md) | Твердження → незмінний SHA → поле/рядок/span |

[Залежності й протокол підготовки](docs/preparation.md) · [Джерела за SHA](sources/homework-sources.json).

## Безкоштовна перевірка документів

Із кореня репозиторію, Python 3.12; сторонні пакети й API-ключі не потрібні:

```powershell
python tools/check_documents.py --draft --json artifacts/document-check.json
```

Після заповнення всіх документів — сувора перевірка:

```powershell
python tools/check_documents.py --json artifacts/submission-check.json
```

Режим --draft перевіряє структуру, посилання та ліміти, але допускає порожні поля шаблонів. Суворий режим повертає ненульовий exit code, доки лишаються незаповнені поля. Обидва режими — формальна перевірка, не заміна змістового рев’ю.

CI виконує лише перевірку документів; моделі, стенд, білінг і secrets не використовуються. Живі тести C-07 будуть окремим кроком після фіксації протоколу та бюджету. До першої ітерації додаються чотири документи; answers.md — після фактичних питань ментора.

## GET-only перевірка середовища

За запущених stand і Langfuse, PowerShell:

```powershell
$env:FINAL_RUNTIME_PREFLIGHT = '1'
python -m unittest discover -s tests -v
Remove-Item Env:FINAL_RUNTIME_PREFLIGHT
```

Три тести читають health, clock і вебсторінку Langfuse. Вони не викликають /chat, не скидають БД і не доводять API-придатність ключа або повноту нового trace. Без явного opt-in тести пропускаються.

## Репозиторії джерел

- [paypilot-stand](https://github.com/roman-olshevskiy/paypilot-stand).
- [paypilot-l02-eval](https://github.com/roman-olshevskiy/paypilot-l02-eval).
- [paypilot-hw2](https://github.com/roman-olshevskiy/paypilot-hw2).
- [paypilot-hw3](https://github.com/roman-olshevskiy/paypilot-hw3).
- [paypilot-hw4](https://github.com/roman-olshevskiy/paypilot-hw4).
- [paypilot-hw5](https://github.com/roman-olshevskiy/paypilot-hw5).
- [paypilot-hw6](https://github.com/roman-olshevskiy/paypilot-hw6).
- [paypilot-hw7](https://github.com/roman-olshevskiy/paypilot-hw7).
- [paypilot-hw8](https://github.com/roman-olshevskiy/paypilot-hw8).
- [paypilot-hw9](https://github.com/roman-olshevskiy/paypilot-hw9).
- [paypilot-hw10](https://github.com/roman-olshevskiy/paypilot-hw10).
- [paypilot-hw11](https://github.com/roman-olshevskiy/paypilot-hw11).
- [paypilot-hw12](https://github.com/roman-olshevskiy/paypilot-hw12).
- [paypilot-hw13](https://github.com/roman-olshevskiy/paypilot-hw13).

Попередні ДЗ не змінюються й не копіюються сюди. Manifest містить лише посилання, SHA та контрольні суми; конкретні твердження ще перевіряються за raw-джерелами.

## Використання AI

На етапі підготовки AI використано для аналізу матеріалів, складання плану та перевірки структури документів; прийнято каркас за шаблонами частини 2. Переказ без візуального читання PDF відхилено як неповний — схеми й таблиці перевірено окремо. Остаточні рішення, переробка брифу/postmortem і зміст декларації уточнюються за фактично виконаною роботою.
