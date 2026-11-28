"""Descarga el corpus del Caso III (grupo 13, sector energía) y lo pasa a texto.

Uso, desde la carpeta raíz del proyecto (la que contiene rag/ y corpus/):

    python rag/descargar_corpus.py

Qué hace:
  1. Lee corpus/manifiesto.csv (título, URL, fecha y licencia de cada documento).
  2. Descarga cada documento a corpus/originales/ (PDF o HTML).
  3. Extrae el texto a corpus/texto/<id>.txt, marcando cada página con [[PAGINA n]]
     para poder citar la página luego.
  4. Rellena en el manifiesto la fecha de descarga, el estado y los caracteres.

Si un documento ya está descargado no lo vuelve a bajar (usa --forzar para repetir).
Dependencias: requests y pypdf  ->  python -m pip install requests pypdf
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path

try:
    import requests
    from pypdf import PdfReader
except ImportError:
    sys.exit("Faltan dependencias. Ejecuta:  python -m pip install requests pypdf")

RAIZ = Path(__file__).resolve().parents[1]
MANIFIESTO = RAIZ / "corpus" / "manifiesto.csv"
ORIGINALES = RAIZ / "corpus" / "originales"
TEXTO = RAIZ / "corpus" / "texto"

CABECERAS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"),
    "Accept-Language": "es-ES,es;q=0.9",
}

# Líneas de ruido que se repiten en cada página de los PDF del BOE y de la CNMC.
RUIDO = [
    re.compile(r"^\s*BOLET[ÍI]N OFICIAL DEL ESTADO\s*$", re.I),
    re.compile(r"^\s*LEGISLACI[ÓO]N CONSOLIDADA\s*$", re.I),
    re.compile(r"^\s*N[úu]m\.\s*\d+\s+.*P[áa]g\.\s*\d+\s*$", re.I),
    re.compile(r"^\s*P[áa]gina\s+\d+(\s+de\s+\d+)?\s*$", re.I),
    re.compile(r"verificable en https?://www\.boe\.es", re.I),
    re.compile(r"^\s*cve:\s*BOE-", re.I),
    re.compile(r"^\s*https?://www\.boe\.es\s*$", re.I),
    re.compile(r"D\.\s*L\.:\s*M-1/1958", re.I),
    re.compile(r"^\s*Comisi[óo]n Nacional de los Mercados y la Competencia\s+\d+\s+de\s+\d+\s*$", re.I),
    re.compile(r"^\s*C/ Alcal[áa], 47", re.I),
    re.compile(r"^\s*www\.cnmc\.es\s*$", re.I),
]


class _ExtractorHTML(HTMLParser):
    """Saca el texto visible de una página HTML, sin menús, scripts ni estilos."""

    SALTAR = {"script", "style", "nav", "header", "footer", "noscript", "svg", "form"}
    BLOQUE = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "tr", "br", "section", "article"}

    def __init__(self) -> None:
        super().__init__()
        self.trozos: list[str] = []
        self._saltando = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SALTAR:
            self._saltando += 1
        elif tag in self.BLOQUE:
            self.trozos.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SALTAR and self._saltando:
            self._saltando -= 1
        elif tag in self.BLOQUE:
            self.trozos.append("\n")

    def handle_data(self, data):
        if not self._saltando:
            self.trozos.append(data)


def limpiar(texto: str) -> str:
    lineas = []
    for linea in texto.splitlines():
        if any(p.search(linea) for p in RUIDO):
            continue
        lineas.append(linea.rstrip())
    texto = "\n".join(lineas)
    texto = re.sub(r"(\w)-\n(\w)", r"\1\2", texto)       # palabras partidas con guion
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def texto_de_pdf(ruta: Path) -> str:
    lector = PdfReader(str(ruta))
    paginas = []
    for n, pagina in enumerate(lector.pages, start=1):
        try:
            contenido = pagina.extract_text() or ""
        except Exception:                                  # página corrupta: se salta
            contenido = ""
        paginas.append(f"[[PAGINA {n}]]\n{limpiar(contenido)}")
    return "\n\n".join(paginas)


def texto_de_html(ruta: Path) -> str:
    extractor = _ExtractorHTML()
    extractor.feed(ruta.read_text(encoding="utf-8", errors="ignore"))
    return "[[PAGINA 1]]\n" + limpiar("".join(extractor.trozos))


def descargar(url: str, destino_sin_ext: Path, forzar: bool) -> Path:
    for ext in (".pdf", ".html"):
        previo = destino_sin_ext.with_suffix(ext)
        if previo.exists() and not forzar:
            return previo
    r = requests.get(url, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    es_pdf = r.content[:5] == b"%PDF-" or "pdf" in r.headers.get("Content-Type", "")
    destino = destino_sin_ext.with_suffix(".pdf" if es_pdf else ".html")
    destino.write_bytes(r.content)
    return destino


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--forzar", action="store_true", help="vuelve a descargar todo")
    args = ap.parse_args()

    ORIGINALES.mkdir(parents=True, exist_ok=True)
    TEXTO.mkdir(parents=True, exist_ok=True)

    with MANIFIESTO.open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
        campos = list(filas[0].keys())

    hoy = dt.date.today().isoformat()
    ok = 0
    for fila in filas:
        doc = fila["id"]
        try:
            ruta = descargar(fila["url"], ORIGINALES / doc, args.forzar)
            texto = texto_de_pdf(ruta) if ruta.suffix == ".pdf" else texto_de_html(ruta)
            if len(texto) < 500:
                raise ValueError("casi no hay texto (¿PDF escaneado o página bloqueada?)")
            (TEXTO / f"{doc}.txt").write_text(texto, encoding="utf-8")
            fila["estado"], fila["caracteres"] = "ok", str(len(texto))
            fila["fecha_descarga"] = fila["fecha_descarga"] or hoy
            ok += 1
            print(f"  ok     {doc:18s} {len(texto):>8,d} caracteres")
        except Exception as e:                              # se anota y se sigue
            fila["estado"], fila["caracteres"] = f"error: {type(e).__name__}", "0"
            print(f"  FALLA  {doc:18s} {e}")
        time.sleep(0.5)                                     # cortesía con los servidores

    with MANIFIESTO.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)

    print(f"\n{ok} de {len(filas)} documentos descargados y convertidos a texto.")
    print(f"Texto en: {TEXTO}")
    if ok < 20:
        print("AVISO: el caso exige al menos 20 documentos. Avisa a Claude de los que fallan.")


if __name__ == "__main__":
    main()
