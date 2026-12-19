import argparse
import html
from pathlib import Path

import markdown

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{
  max-width: 46rem;
  margin: 2rem auto;
  padding: 0 1rem;
  font: 17px/1.6 system-ui, sans-serif;
  color: #1d1d1f;
}}
a {{ color: #0a5bd8; }}
h1 {{ font-size: 1.7rem; }}
h2 {{ margin-top: 2rem; border-bottom: 1px solid #ddd; }}
h3 {{ font-size: 1.05rem; margin-bottom: 0; }}
nav {{ margin-bottom: 1.5rem; }}
@media (prefers-color-scheme: dark) {{
  body {{ background: #111; color: #eee; }}
  a {{ color: #6aa8ff; }}
}}
</style>
</head>
<body>
<nav><a href="index.html">Все выпуски</a></nav>
{body}
</body>
</html>
"""


def render_page(title: str, body: str) -> str:
    return PAGE.format(title=html.escape(title), body=body)


def digest_page(source: Path) -> str:
    text = source.read_text(encoding="utf-8")
    title = text.splitlines()[0].lstrip("# ").strip() if text else source.stem
    return render_page(title, markdown.markdown(text))


def link_text(name: str) -> str:
    if name.startswith("weekly-"):
        return f"{name.removeprefix('weekly-')}, главное за неделю"
    return name


def index_page(days: list[str]) -> str:
    links = "\n".join(f'<li><a href="{day}.html">{link_text(day)}</a></li>' for day in days)
    body = f"<h1>Ежедневный дайджест DE и ML</h1>\n<ul>\n{links}\n</ul>"
    return render_page("Ежедневный дайджест DE и ML", body)


def build_site(digests_dir: Path, site_dir: Path) -> list[str]:
    site_dir.mkdir(parents=True, exist_ok=True)
    sources = sorted(
        digests_dir.glob("*.md"),
        key=lambda path: (path.stem.removeprefix("weekly-"), path.stem.startswith("weekly-")),
        reverse=True,
    )
    for source in sources:
        (site_dir / f"{source.stem}.html").write_text(digest_page(source), encoding="utf-8")
    days = [source.stem for source in sources]
    (site_dir / "index.html").write_text(index_page(days), encoding="utf-8")
    return days


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Собрать сайт из дайджестов")
    parser.add_argument("digests", type=Path)
    parser.add_argument("site", type=Path)
    args = parser.parse_args(argv)
    build_site(args.digests, args.site)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
