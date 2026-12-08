"""PDF-Export der Seiten (1.35): statt des Druckdialogs erzeugt Elite die PDF
selbst mit WeasyPrint.

Der Browser (static/pdf-export.js) schickt eine Kopie der gerade angezeigten
Seite, in der Diagramme, Karten und Bilder schon als data-URIs stecken. Das
Layout kommt aus den Druckregeln in style.css (@media print), wie beim
Drucken. Beim Rendern lädt WeasyPrint nur data-URIs und Dateien aus /static/,
nie etwas aus dem Netz oder andere Pfade des Servers."""
import logging
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

logger = logging.getLogger("pdf_export")

STATIC_DIR = (Path(__file__).resolve().parent / "static").resolve()
MAX_HTML_BYTES = 60 * 1024 * 1024
BASE_URL = "http://elite.local/"

# Ergänzungen fürs PDF, die es im Browser-Druck nicht braucht
EXTRA_CSS = """
@page { size: A4; margin: 12mm 12mm 14mm;
  @bottom-right { content: counter(page) " / " counter(pages); font-size: 8pt; color: #5f6570; } }
img.pdf-chart { display: block; width: 100%; height: auto; }
/* WeasyPrint kennt kein repeat(auto-fit/auto-fill, …) und bricht Flex-Zeilen
   schlecht um: Raster als Inline-Blöcke, die sich zeilenweise auf Seiten verteilen */
.stat-grid, .chart-grid, .panel-grid, .detail-grid, .checks, .bilder-grid, .einsatz-hero {
  display: block !important; font-size: 0; margin-left: -0.3rem; margin-right: -0.3rem;
  orphans: 1; widows: 1; }
.stat-grid > *, .chart-grid > *, .panel-grid > *, .detail-grid > *, .checks > *, .bilder-grid > *, .einsatz-hero > * {
  display: inline-block !important; vertical-align: top; box-sizing: border-box;
  font-size: 11pt; margin: 0 0.3rem 0.6rem; }
.stat-grid > *, .einsatz-hero > * { width: calc(25% - 0.6rem); }
.chart-grid > *, .checks > * { width: calc(50% - 0.6rem); }
.panel-grid > *, .bilder-grid > *, .detail-grid > * { width: calc(33.33% - 0.6rem); }
.chart-grid > .wide { width: calc(100% - 0.6rem); }
/* Karten, die im Browser Flex-Spalten sind: Beschriftung unter den Wert */
.detail-grid > * > *, .einsatz-hero > * > * { display: block; }
.chart-card img.pdf-chart { width: auto; max-width: 100%; max-height: 6cm; margin: 0 auto; }
.chart-card.wide img.pdf-chart { max-height: 7cm; }
.chart-card .chart-wrap { height: auto !important; }
img.pdf-map { display: block; width: 100%; height: auto; border-radius: 6px; }
"""


class BlockedResource(Exception):
    pass


def _fetcher():
    from weasyprint.urls import URLFetcher, URLFetcherResponse

    class StaticOnlyFetcher(URLFetcher):
        """Lässt nur data-URIs und Dateien aus app/static/ zu."""

        def fetch(self, url, headers=None):
            if url.startswith("data:"):
                return super().fetch(url, headers)
            parts = urlsplit(url)
            if parts.netloc == urlsplit(BASE_URL).netloc and parts.path.startswith("/static/"):
                path = (STATIC_DIR / unquote(parts.path[len("/static/"):])).resolve()
                if path.is_file() and path.is_relative_to(STATIC_DIR):
                    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                    return URLFetcherResponse(url, path.read_bytes(), {"Content-Type": mime})
            raise BlockedResource(f"nicht erlaubt im PDF: {url[:120]}")

    return StaticOnlyFetcher(allowed_protocols=("data", "http"))


def file_name(title: str) -> str:
    """Dateiname aus dem Seitentitel, nur harmlose Zeichen."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", title or "").strip(" .-") or "Fire Elite"
    return name[:150] + ".pdf"


def render(html: str) -> bytes:
    from weasyprint import CSS, HTML  # erst hier: braucht Pango im System

    # Darstellung immer wie im Ausdruck: helles Papier
    html = re.sub(r'\sdata-theme="[^"]*"', "", html, count=1)
    return HTML(string=html, base_url=BASE_URL, url_fetcher=_fetcher(), media_type="print").write_pdf(
        stylesheets=[CSS(string=EXTRA_CSS)])
