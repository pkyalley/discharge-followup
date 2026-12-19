"""Combine src/ and data/model.json into one offline file.

    python build.py

Writes Open_Demo.html (double-click to open) and an identical index.html (what GitHub Pages serves).
"""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Open_Demo.html"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def build(out=OUT, pages_copy=True):
    model = json.loads(read("data/model.json"))
    model_json = json.dumps(model, separators=(", ", ": ")).replace("</", "<\\/")
    pdf = base64.b64encode((ROOT / "Reviewer_Feedback_Form.pdf").read_bytes()).decode("ascii")
    body = read("src/body.html").replace("{{FEEDBACK_PDF}}", pdf)
    html = (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
        "<meta name=\"theme-color\" content=\"#0e1726\">\n<title>Discharge Follow-up</title>\n"
        f"<style>\n{read('src/styles.css')}</style>\n</head>\n<body>\n{body}"
        f"<script id=\"model-data\" type=\"application/json\">{model_json}</script>\n"
        f"<script>\n{read('src/workflow.js')}{read('src/app.js')}</script>\n</body>\n</html>\n"
    )
    out = Path(out)
    out.write_text(html, encoding="utf-8")
    if pages_copy and out.resolve() == OUT.resolve():
        (ROOT / "index.html").write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    path = build()
    print(f"Built {path.name} and index.html ({path.stat().st_size // 1024} KB). Double-click Open_Demo.html to open.")
