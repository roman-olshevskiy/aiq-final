"""Offline structural checks. Draft mode never certifies submission readiness."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "README.md": [],
    "lra.md": ["## Рішення"],
    "board-brief.md": ["## Що може зашкодити бізнесу", "## Чи можна вірити цим цифрам", "## Скільки коштує", "## Як ми не пропустимо погіршення", "## Обмін", "## Що потрібно від вас", "## Що лишилося невиміряним"],
    "incident-postmortem.md": ["## 1. Що сталося", "## 2. Вплив", "## 3. Хронологія", "## 4. Коренева причина", "## 5. Чому контур якості не зловив", "## 6. Що змінили", "## 7. Залишковий ризик"],
    "evidence-map.md": [],
}


def words(text):
    return len(re.findall(r"\S+", text))


def audit(root, draft=False):
    errors, pending = [], []
    counts = {}
    for filename, headings in REQUIRED.items():
        path = root / filename
        if not path.is_file():
            errors.append(f"Missing {filename}")
            continue
        content = path.read_text(encoding="utf-8-sig")
        for heading in headings:
            if heading not in content:
                errors.append(f"{filename}: missing heading {heading}")
        for line_no, line in enumerate(content.splitlines(), 1):
            if re.search(r"<[^<>\n]+>", line):
                pending.append(f"{filename}:{line_no}: template field")
            if line.startswith("|"):
                cells = [x.strip() for x in line.strip().strip("|").split("|")]
                if cells and cells[0].isdigit() and any(not c for c in cells):
                    pending.append(f"{filename}:{line_no}: empty table cells")
        for target in re.findall(r"\]\(([^)]+)\)", content):
            target = target.strip("<>")
            if re.match(r"[a-zA-Z][\w+.-]*:|#", target):
                continue
            location = unquote(target.split("#", 1)[0])
            if location and not (path.parent / location).exists():
                errors.append(f"{filename}: broken link {target}")
        if filename == "lra.md":
            rows = re.findall(r"^\|\s*([1-7])\s*\|", content, re.M)
            if sorted(rows) != list("1234567"):
                errors.append("lra.md: expected seven distinct numbered rows")
        if filename == "board-brief.md":
            counts[filename] = words(content)
            if counts[filename] > 900:
                errors.append("board-brief.md: exceeds 900 words")
        if filename == "incident-postmortem.md":
            # Exclude only the timeline table, not prose in that section.
            before, sep, tail = content.partition("## 3. Хронологія")
            timeline, sep4, after = tail.partition("## 4. Коренева причина")
            timeline = "\n".join(x for x in timeline.splitlines() if not x.lstrip().startswith("|"))
            counts[filename] = words(before + sep + timeline + sep4 + after)
            if counts[filename] > 700:
                errors.append("incident-postmortem.md: exceeds 700 words excluding timeline table")
    manifest = root / "sources/homework-sources.json"
    if not manifest.is_file():
        errors.append("Missing source manifest")
    else:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for repo in data["sources"]:
            if not re.fullmatch(r"[a-f0-9]{40}", repo["head"]):
                errors.append(f"Invalid SHA: {repo['name']}")
            for item in repo["files"]:
                if f"/blob/{repo['head']}/" not in item["permalink"]:
                    errors.append(f"Unpinned source: {item['path']}")
    if not draft:
        errors.extend(pending)
    return {"mode": "draft" if draft else "strict", "ok": not errors,
            "word_counts": counts, "pending_fields": pending, "errors": errors,
            "scope": "Structure, local links and word limits only; semantic review and live incident evidence are separate."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true", help="Allow pending template fields; does not certify readiness")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    result = audit(ROOT, args.draft)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{result['mode']}: {'PASS' if result['ok'] else 'FAIL'}; pending fields: {len(result['pending_fields'])}")
    print(json.dumps(result["word_counts"], ensure_ascii=False))
    for error in result["errors"]:
        print(error)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
