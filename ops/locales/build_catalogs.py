import json
import subprocess
from pathlib import Path

catalog = json.loads(Path("frontend/src/i18n/catalog.json").read_text())
for lang in ["en", "fr", "pt"]:
    root = Path("backend/locale") / lang / "LC_MESSAGES"
    root.mkdir(parents=True, exist_ok=True)
    header = f"Content-Type: text/plain; charset=UTF-8\nLanguage: {lang}\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
    entries = ['msgid ""\nmsgstr ' + json.dumps(header) + "\n"]
    for source, translations in sorted(catalog.items()):
        entries.append(
            "msgid "
            + json.dumps(source, ensure_ascii=False)
            + "\nmsgstr "
            + json.dumps(translations[lang], ensure_ascii=False)
            + "\n"
        )
    (root / "django.po").write_text("\n".join(entries))
    subprocess.run(
        ["msgfmt", "--check", "-o", str(root / "django.mo"), str(root / "django.po")],
        check=True,
        capture_output=True,
    )
for lang in ["en", "fr", "pt"]:
    target = Path("frontend/src/i18n") / (lang + ".json")
    target.write_text(
        json.dumps(
            {key: values[lang] for key, values in catalog.items()},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
print("Compiled local catalogs and lazy language bundles; no network translation")
