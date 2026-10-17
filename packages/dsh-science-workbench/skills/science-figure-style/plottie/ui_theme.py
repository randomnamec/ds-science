"""Apply the workbench interface theme to standalone studio HTML."""
from pathlib import Path
import re


def themed_page(page: str) -> str:
    assets = Path(__file__).resolve().parents[3] / "src" / "workspace"
    css = "\n".join((assets / name).read_text(encoding="utf-8")
                    for name in ("theme.css", "studio-theme.css"))
    # Old pages had a few inline status/input colors. Replace those interface
    # declarations only, leaving chart controls and embedded figure data intact.
    colors = {"#38bdf8": "var(--science-accent)", "#94a3b8": "var(--science-muted)",
              "#cbd5e1": "var(--science-muted)", "#e2e8f0": "var(--science-ink)",
              "#93c5fd": "var(--science-muted)", "#334155": "var(--science-line)",
              "#0f172a": "var(--science-paper)"}
    def inline(match):
        value = match.group(0)
        for old, new in colors.items():
            value = value.replace(old, new)
        return value
    page = re.sub(r'style="[^\"]*"', inline, page)
    if 'name="viewport"' not in page:
        page = page.replace("</head>", '<meta name="viewport" content="width=device-width,initial-scale=1"></head>', 1)
    script = (assets / "theme.js").read_text(encoding="utf-8")
    return page.replace("</head>", "<style>" + css + "</style><script>" + script + "</script></head>", 1)


def reference_preview(path: Path) -> tuple[bytes, str]:
    """Keep optional archived images optional without rendering a broken image."""
    if path.is_file():
        return path.read_bytes(), "image/webp"
    return (Path(__file__).with_name("reference-unavailable.svg").read_bytes(),
            "image/svg+xml; charset=utf-8")
