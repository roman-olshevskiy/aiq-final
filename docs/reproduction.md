# Відтворення комплекту

**Опублікований SHA `271a43403556defd383f0067c6851d6c48d7f576` перевірено чистим GitHub-клоном без overlay.** Результат і [зелений CI](https://github.com/roman-olshevskiy/aiq-final/actions/runs/49789654746) зафіксовані в [PR #2](https://github.com/roman-olshevskiy/aiq-final/pull/2).

| Перевірка | Результат |
|---|---|
| Точний GitHub checkout | 338 файлів збігаються з опублікованою версією |
| Offline-тести | 34 PASS, 14 opt-in SKIP, 0 FAIL/ERROR |
| Документи | Strict PASS, шаблонних полів 0 |
| Історичні джерела | 43 pinned-файли, 150 raw captures, 20 фактів |
| C-07 і вартість | Replay/формули збігаються; 255 хешів серії підтверджені |

Python 3.12.14, окремі Git-only клони 16 джерел, без shared objects/alternates. Ключі, .env, .runtime і billing не копіювалися. Python-мережа заблокована, Docker/модель не викликалися. Тимчасові клони видалено після збереження доказів.

14 SKIP — 10 readiness, 3 runtime-preflight та 1 платний collection-тест. 34 PASS перевіряють budget fake HTTP, oracle і native capture/assertions із підставним transport. Це не повторний живий вимір якості. Benchmark часу може змінюватися, usage й формули мають збігатися.

## Історичний локальний snapshot

Раніше перевірено freeze f2167d4 + явний overlay 305 файлів, до власної переробки й звірки білінгу. [Manifest](../evidence/reproduction-20261216/candidate-manifest.json), [результати](../evidence/reproduction-20261216/reproduction.json), [тести](../evidence/reproduction-20261216/tests.json), [logs](../evidence/reproduction-20261216/logs/tests.log) збережено незмінними. Їхні старі обсяги текстів і стан звірки — історичні, не актуальні показники.

Ці докази стосуються зазначених версій; поточні редакторські правки потребують документної перевірки. Актуальна [звірка білінгу](../evidence/c07-cost/billing-reconciliation.json): $0.03 проти usage $0.02921993, точність $0.01.

## Повтор без API

Python 3.12, Git-історія джерел у сусідніх папках; із кореня aiq-final:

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
