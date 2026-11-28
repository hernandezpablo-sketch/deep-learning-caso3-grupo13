"""Carga el corpus y lo trocea. Dos troceados, para poder compararlos:

- ventana:   trozos de tamaño fijo (180 palabras) con solapamiento (30 palabras).
             Es el troceado "a ciegas" del cuaderno de clase.
- secciones: corta por la estructura del documento (artículo, apartado, cláusula,
             anexo) y pone delante de cada trozo el título de su artículo o cláusula,
             para que el trozo se entienda leído solo. Si una sección es muy larga,
             se subdivide; si es muy corta, se junta con la siguiente.

Cada fragmento guarda documento, título, fecha y página: eso es lo que luego se
enseña como cita.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass

from . import config

_MARCA_PAGINA = re.compile(r"\[\[PAGINA (\d+)\]\]")


@dataclass(frozen=True)
class Fragmento:
    id: str            # p. ej. "BOE-RD88-2026#0153"
    documento: str     # id del manifiesto
    titulo: str        # título del documento
    fecha: str         # fecha del documento (o de descarga si no consta)
    pagina: int        # página donde empieza el fragmento
    seccion: str       # título del artículo o cláusula (solo en troceado por secciones)
    texto: str

    @property
    def cita(self) -> str:
        donde = f"{self.seccion[:70]}, " if self.seccion else ""
        return f"{self.titulo} — {donde}pág. {self.pagina} ({self.fecha})"


# --------------------------------------------------------------------------
# Lectura
# --------------------------------------------------------------------------
def leer_manifiesto() -> list[dict]:
    with config.MANIFIESTO.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _palabras_con_pagina(texto: str) -> list[tuple[str, int]]:
    """Convierte el texto en (palabra, página), quitando las marcas [[PAGINA n]]."""
    salida, pagina = [], 1
    for linea in texto.splitlines():
        m = _MARCA_PAGINA.fullmatch(linea.strip())
        if m:
            pagina = int(m.group(1))
            continue
        salida.extend((p, pagina) for p in linea.split())
    return salida


# --------------------------------------------------------------------------
# Troceado 1: ventana fija
# --------------------------------------------------------------------------
def trocear_ventana(doc: dict, texto: str,
                    tam: int = config.PALABRAS_POR_TROZO,
                    solape: int = config.SOLAPE_PALABRAS) -> list[Fragmento]:
    palabras = _palabras_con_pagina(texto)
    paso = tam - solape
    frags = []
    for n, i in enumerate(range(0, len(palabras), paso)):
        trozo = palabras[i:i + tam]
        if len(trozo) < solape:          # cola minúscula que ya está en el anterior
            break
        frags.append(_nuevo(doc, n, trozo[0][1], "", " ".join(p for p, _ in trozo)))
    return frags


# --------------------------------------------------------------------------
# Troceado 2: por secciones del documento
# --------------------------------------------------------------------------
_ORDINALES = ("Primero|Segundo|Tercero|Cuarto|Quinto|Sexto|Séptimo|Octavo|Noveno|"
              "Décimo|Undécimo|Duodécimo")
_TITULO = re.compile(                    # encabezados que abren un artículo o cláusula
    r"^(Artículo \d+|Disposición (adicional|transitoria|derogatoria|final)|"
    r"ANEXO|Anexo [IVX]+|CAPÍTULO|TÍTULO|Sección \d|"
    rf"({_ORDINALES})\.\s*$|"
    r"(PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|SÉPTIMA|OCTAVA|NOVENA|DÉCIMA)\b|"
    r"\d{1,2}\.-?\s*[A-ZÁÉÍÓÚÑ¿][A-ZÁÉÍÓÚÑ¿ ,]{4,})"   # "6. MODIFICACIÓN DE LAS CONDICIONES"
)
_APARTADO = re.compile(r"^\d{1,2}(\.\d{1,2})*\.-?\s+[A-ZÁÉÍÓÚÑ¿a-z]")   # "3. El contrato..."


def _es_titulo(linea: str) -> bool:
    if _TITULO.match(linea):
        return True
    letras = [c for c in linea if c.isalpha()]
    # Línea corta casi toda en mayúsculas y sin cifras: encabezado de guía (IDAE, CNMC).
    return 8 <= len(linea) <= 90 and len(letras) >= 10 and \
        len(re.findall(r"\d", linea)) <= 2 and "%" not in linea and \
        sum(c.isupper() for c in letras) / len(letras) > 0.8


def _es_apartado(linea: str) -> bool:
    # Fila de tabla ("2.0 TD 3,23 0,003"): muchos números, no es un apartado.
    if len(re.findall(r"\d", linea)) > 8:
        return False
    return bool(_APARTADO.match(linea))


def trocear_secciones(doc: dict, texto: str,
                      tam: int = config.PALABRAS_POR_TROZO,
                      minimo: int = config.MIN_PALABRAS_SECCION) -> list[Fragmento]:
    # 0) Las cabeceras de página que se repiten (p. ej. "GUÍA INFORMATIVA" en cada
    #    página de la guía de la CNMC) no son títulos de nada: se quitan.
    frecuencia: dict[str, int] = {}
    for l in texto.splitlines():
        l = l.strip()
        if 0 < len(l) <= 90:
            frecuencia[l] = frecuencia.get(l, 0) + 1
    repetidas = {l for l, n in frecuencia.items() if n >= 4 and not _MARCA_PAGINA.fullmatch(l)}

    # 1) Partir en secciones: (título vigente, página de inicio, líneas)
    secciones, titulo, pagina = [], "", 1
    actual = {"titulo": "", "pagina": 1, "lineas": []}
    for linea in texto.splitlines():
        linea = linea.strip()
        m = _MARCA_PAGINA.fullmatch(linea)
        if m:
            pagina = int(m.group(1))
            continue
        if not linea or linea in repetidas:
            continue
        if _es_titulo(linea) or _es_apartado(linea):
            if actual["lineas"]:
                secciones.append(actual)
            if _es_titulo(linea):
                titulo = linea[:120]
            actual = {"titulo": titulo, "pagina": pagina, "lineas": []}
        actual["lineas"].append(linea)
    if actual["lineas"]:
        secciones.append(actual)

    # 2) Juntar las demasiado cortas con la siguiente
    juntas = []
    for s in secciones:
        n_pal = sum(len(l.split()) for l in s["lineas"])
        if juntas and sum(len(l.split()) for l in juntas[-1]["lineas"]) < minimo:
            juntas[-1]["lineas"].extend(s["lineas"])
        else:
            juntas.append({**s, "lineas": list(s["lineas"]), "n": n_pal})

    # 3) Subdividir las demasiado largas, repitiendo el título delante
    frags, n = [], 0
    for s in juntas:
        palabras = " ".join(s["lineas"]).split()
        cabeza = s["titulo"].rstrip(" .")
        empieza_con_titulo = " ".join(palabras[:len(cabeza.split())]).rstrip(" .") == cabeza
        paso = tam - config.SOLAPE_PALABRAS
        for i in range(0, max(1, len(palabras)), paso):
            cuerpo = " ".join(palabras[i:i + tam])
            if not cuerpo:
                break
            if cabeza and not (i == 0 and empieza_con_titulo):
                cuerpo = f"{cabeza}. {cuerpo}"
            frags.append(_nuevo(doc, n, s["pagina"], cabeza, cuerpo))
            n += 1
            if i + tam >= len(palabras):
                break
    return frags


def _nuevo(doc: dict, n: int, pagina: int, seccion: str, texto: str) -> Fragmento:
    return Fragmento(
        id=f"{doc['id']}#{n:04d}",
        documento=doc["id"],
        titulo=doc["titulo"],
        fecha=doc.get("fecha_documento") or doc.get("fecha_descarga") or "s/f",
        pagina=pagina,
        seccion=seccion,
        texto=texto,
    )


# --------------------------------------------------------------------------
# Punto de entrada
# --------------------------------------------------------------------------
def cargar_fragmentos(troceado: str = config.TROCEADO_DEFECTO) -> list[Fragmento]:
    """Todos los fragmentos del corpus, en orden estable (reproducible)."""
    trocear = {"ventana": trocear_ventana, "secciones": trocear_secciones}[troceado]
    frags = []
    for doc in leer_manifiesto():
        ruta = config.CORPUS_TEXTO / f"{doc['id']}.txt"
        if doc.get("estado", "ok") != "ok" or not ruta.exists():
            continue
        frags.extend(trocear(doc, ruta.read_text(encoding="utf-8")))
    return frags


if __name__ == "__main__":
    for t in ("ventana", "secciones"):
        fr = cargar_fragmentos(t)
        docs = {f.documento for f in fr}
        largos = [len(f.texto.split()) for f in fr]
        print(f"{t:10s}: {len(fr):5d} fragmentos de {len(docs)} documentos · "
              f"palabras por fragmento: media {sum(largos)/len(largos):.0f}, "
              f"máx {max(largos)}")
