#!/usr/bin/env python3
"""Sincronizza l’header semantico delle pagine Health e le versioni degli asset."""
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'health/static'
HEADER = '''<header class="site-header course-nav">
    <a class="brand" href="/"><img src="/static/mark.svg" width="31" height="31" alt="">Health</a>
    <nav aria-label="Navigazione principale" class="macro-nav">
      <details name="health-menu"><summary>Progetto universitario</summary><ul>
        <li><a href="/#idea">L’idea del progetto</a></li><li><a href="/#dato">Il percorso del dato</a></li>
        <li><a href="/schema-er">Schema E‑R</a></li><li><a href="/schema-er#relazionale">Schema relazionale e DDL</a></li>
        <li><a href="/#fonti">Fonti della traccia</a></li>
      </ul></details>
      <details name="health-menu"><summary>Farmaci</summary><ul>
        <li><a href="/percorsi">Percorso regolatorio</a></li><li><a href="/workspace#updates">Versioni degli atti</a></li>
        <li><a href="/workspace#centers">Centri di cura</a></li><li><a href="/workspace#assistant">Assistente</a></li>
      </ul></details>
      <a href="/farmacie">Farmacie</a><a href="/ricerca">Farmaci in sviluppo</a>
      <a href="/analisi" data-analytics-link hidden>Scrivania analisi</a>
    </nav>
    <a class="course-account" id="account-link" href="/workspace#personal">Area personale</a>
  </header>'''


def version(match):
    path = STATIC / match[1]
    return f'/static/{match[1]}?v={sha256(path.read_bytes()).hexdigest()[:12]}' if path.is_file() else match[0]


def render(path):
    raw = path.read_text()
    if '<!-- HEALTH_NAV -->' in raw:
        raw = raw.replace('<!-- HEALTH_NAV -->', HEADER)
    else:
        raw = re.sub(r'<header class="site-header course-nav">.*?</header>', lambda _: HEADER, raw, count=1, flags=re.S)
    if '/static/navigation.js' not in raw:
        raw = raw.replace('</head>', '  <script src="/static/navigation.js" defer></script>\n</head>')
    raw = re.sub(r'/static/([\w.-]+\.(?:css|js|svg))(?:\?v=[0-9a-f]{12})?(?=["\'])', version, raw)
    path.write_text(raw)


if __name__ == '__main__':
    for name in ('index', 'workspace', 'schema-er', 'percorsi', 'farmacie', 'ricerca', 'analisi'):
        render(STATIC / (name + '.html'))
    render(ROOT / 'docs/schema-er.template.html')
