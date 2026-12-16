# PayPilot · Launch Readiness Assessment

Матеріали для здачі в LMS. Мандат — **Ship it**.

Заповнено робочу LRA та Evidence Map на джерелах попередніх ДЗ. Бриф і postmortem пройшли змістову редактуру; власну переробку ключових висновків інтегровано. Новий C-07 виконано: defect 5/5 FAIL, clean 5/5 PASS, без ERROR; семантичний розбір завершено: false-open 0/5 в обох умовах, виявлено окремий ризик згоди. Попереднє рішення потребує перевірки умов, а не лише зеленого документного CI.

| Документ | Призначення |
|---|---|
| [LRA](lra.md) | Сім питань CEO, ключові числа й походження |
| [Board Brief](board-brief.md) | Рішення для CEO, до 900 слів |
| [Incident Postmortem](incident-postmortem.md) | C-07 для Compliance, до 700 слів без таблиці хронології |
| [Evidence Map](evidence-map.md) | Твердження → незмінний SHA → поле/рядок/span |

[Відтворення кандидата: 34 PASS, без API](docs/reproduction.md) · [Єдиний реєстр чисел](sources/final-claim-register.json) · [Ціна й масштаб](docs/cost-and-scale.md) · [Розбір C-07](docs/c07-incident-analysis.md) · [C-07: live 5+5](docs/c07-live-results.md) · [Рев’ю й бюджет: 44/44, без оплати](docs/c07-preflight-review.md) · [Readiness кроку 7: 9/9, localhost:8020](docs/c07-readiness.md) · [Capture/oracle/FIN-C07-01: 26 offline-тестів](docs/c07-implementation.md) · [Протокол C-07](protocols/C07-protocol.md) · [FIN-C07-01](protocols/FIN-C07-01.json) · [Залежності й протокол підготовки](docs/preparation.md) · [Джерела за SHA](sources/homework-sources.json).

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

CI виконує лише перевірку документів; моделі, стенд, білінг і secrets не використовуються. Живі тести C-07 виконано після freeze та погодження бюджету; CI їх не запускає. До першої ітерації додаються чотири документи; answers.md — після фактичних питань ментора.

## Read-only звірка джерел

За наявності локальних репозиторіїв попередніх ДЗ з їхньою Git-історією:

```powershell
python tools/verify_sources.py --source-root D:\neoversity --json artifacts/source-check.json
```

Перевіряє 43 pinned-файли, 150 сирих judge captures і 20 фактів. Не виконує fetch, checkout, HTTP, /chat або запис у джерела; новий JSON пишеться лише за заданим --json. Для читання висновків достатньо готового [перерахунку](sources/verified-facts.json); це не live-перевірка продукту.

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

Попередні ДЗ не змінюються й не копіюються сюди. Manifest містить лише посилання, SHA та контрольні суми; 20 опорних тверджень звірено з первинними даними. [Вхідні файли й хеші](sources/verified-evidence.json) · [перераховані факти](sources/verified-facts.json).

## Використання AI

AI використано для аналізу Markdown/PDF, звірки джерел і арифметики, підготовки та редактури LRA, брифу, postmortem і супровідного коду. До робочого комплекту включено висновки, що відтворюються за raw, та уточнення мовою рішення; відхилено переказ без читання зображень, ототожнення втрати пам’яті з неправдивим відкриттям і непідтверджений виняток з Gate Policy. Витрату за usage звірено з підтвердженим зменшенням балансу з точністю до цента, без твердження про точну виписку. Авторську переробку висновків інтегровано: вибір тижня прив’язано до контрольних дат, тимчасове відкриття спорів через оператора названо пропозицією, прийнятий ризик — довша ручна черга. Це не твердження про самостійне написання всіх документів; людський час і його економія не вимірювались.
