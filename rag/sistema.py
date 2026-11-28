"""El sistema completo: recuperar -> generar con cita -> decidir si se responde.

REGLA DE ABSTENCIÓN (no es un umbral de similitud). El sistema se calla y responde
"No consta en la documentación que manejo" si se cumple CUALQUIERA de estas:

  1. El generador dice que no consta (se le pide que lo diga si no lo ve).
  2. Verificación de cifras: la respuesta contiene una cifra que no aparece en
     ninguno de los fragmentos que se le dieron (ni en la pregunta). Caza al
     modelo que se inventa un número.
  3. Sin respaldo: la respuesta no tiene cifras y menos de la mitad de sus
     palabras con contenido aparecen en el fragmento que más se le parece.
  4. Verificación de nombres: la pregunta nombra una empresa, un sitio o una
     sigla (Holaluz, Madrid...) que no aparece en ninguno de los fragmentos
     recuperados. Si pregunto por Holaluz y solo tengo delante a Endesa, la
     cifra de Endesa no es la respuesta, aunque esté bien copiada.

QUIÉN PONE LA CITA (dos modos, para poder medir el arreglo):
  - modo "modelo": vale la etiqueta [F2] que escribe el modelo; si no escribe
    ninguna, se abstiene. Es el diseño inicial.
  - modo "sistema": la cita la pone el sistema, no el modelo: para cada cifra de
    la respuesta, el fragmento (de los que se le dieron) que la contiene; sin
    cifras, el fragmento que más palabras comparte con la respuesta. Así la cita
    señala de verdad de dónde sale el dato, aunque el modelo de 1,5 B no siga el
    formato [F2].

Por qué no un umbral de similitud: el coseno de e5 comprime todo hacia arriba.
Ordena bien, pero no separa "está" de "no está" (ver la tabla de similitudes en
evaluacion/resultados.md).
"""

from __future__ import annotations

import re
import time

from . import config
from .corpus import Fragmento, cargar_fragmentos
from .indice import Indice

NO_CONSTA = "No consta en la documentación que manejo."
_CITA = re.compile(r"\[F(\d+)\]")
# Una cifra, opcionalmente seguida de "%" o "por ciento" (el porcentaje forma parte de la cifra).
_NUMERO = re.compile(r"(\d+(?:[.,]\d+)*)(\s*(?:%|por\s+ciento))?", re.I)
_VACIAS = set("""a al algo como con cual cuando de del desde donde el ella en entre era es esta
este esto hay la las le lo los más mas me mi muy no o para pero por que qué se según ser si sí
sin sobre su sus también te tiene un una uno unos y ya yo usted cada puede debe será están""".split())


def _canon(num: str, pct: str | None) -> str:
    """'4.140' -> '4140' ; '3,5' -> '3.5' ; '35 por ciento' -> '35%'."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", num):     # punto de miles
        num = num.replace(".", "")
    return num.replace(",", ".") + ("%" if pct else "")


def cifras(texto: str, todas: bool = False) -> set[str]:
    """Cifras del texto en forma canónica. Los enteros pequeños (0-12) sin "%" se
    escriben a menudo en letra ("un mes", "diez días"): no se verifican, para no
    abstenerse por eso. Decimales, porcentajes y números grandes sí."""
    texto = _CITA.sub(" ", texto)
    salida = set()
    for num, pct in _NUMERO.findall(texto):
        if not todas and not pct and num.isdigit() and int(num) <= 12:
            continue
        salida.add(_canon(num, pct))
        if pct:                                     # "35%" también respalda a "35"
            salida.add(_canon(num, None))
    return salida


def _palabras(texto: str) -> set[str]:
    return {w for w in re.findall(r"[a-záéíóúñü]{4,}", texto.lower()) if w not in _VACIAS}


def _sin_tildes(t: str) -> str:
    return t.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def nombres_propios(pregunta: str) -> set[str]:
    """Palabras con mayúscula que no empiezan frase: Holaluz, Endesa, CNMC, Madrid."""
    nombres = set()
    for frase in re.split(r"[.?!¿¡,;:]\s*", pregunta):
        for w in re.findall(r"[\wáéíóúñÁÉÍÓÚÑ]+", frase)[1:]:
            if len(w) >= 3 and w[0].isupper():
                nombres.add(w)
    return nombres


def decidir(respuesta: str, fragmentos: list[Fragmento], pregunta: str,
            modo_cita: str = "sistema") -> dict:
    if "NO CONSTA" in respuesta.upper():
        return {"abstiene": True, "motivo": "el generador dice que no consta", "citados": []}
    contexto = _sin_tildes(" ".join(f.titulo + " " + f.texto for f in fragmentos))
    ausentes = sorted(n for n in nombres_propios(pregunta) if _sin_tildes(n) not in contexto)
    if ausentes:
        return {"abstiene": True, "motivo": f"nombre ausente de los fragmentos: {', '.join(ausentes)}",
                "citados": []}

    del_modelo = sorted({int(n) for n in _CITA.findall(respuesta) if 1 <= int(n) <= len(fragmentos)})
    # El generador ve el título y la fecha de cada documento (p. ej. "Real Decreto
    # 88/2026"), así que esas cifras también cuentan como respaldo.
    respaldo_frag = [cifras(f"{f.titulo} {f.fecha} {f.texto}", todas=True) for f in fragmentos]
    de_la_pregunta = cifras(pregunta, todas=True)
    pedidas = cifras(respuesta) - de_la_pregunta

    if modo_cita == "modelo":
        if not del_modelo:
            return {"abstiene": True, "motivo": "respuesta sin cita válida", "citados": []}
        respaldo = set().union(*(respaldo_frag[i - 1] for i in del_modelo))
        sueltas = sorted(pedidas - respaldo)
        if sueltas:
            return {"abstiene": True, "motivo": f"cifra no respaldada: {', '.join(sueltas)}",
                    "citados": del_modelo}
        return {"abstiene": False, "motivo": "", "citados": del_modelo}

    # modo "sistema": el sistema busca qué fragmento sostiene cada cifra
    if pedidas:
        citados = set()
        for c in sorted(pedidas):
            # Preferimos el fragmento que citó el modelo; si no, el mejor clasificado.
            orden = del_modelo + [i for i in range(1, len(fragmentos) + 1) if i not in del_modelo]
            quien = next((i for i in orden if c in respaldo_frag[i - 1]), None)
            if quien is None:
                return {"abstiene": True, "motivo": f"cifra no respaldada: {c}", "citados": []}
            citados.add(quien)
        return {"abstiene": False, "motivo": "", "citados": sorted(citados)}

    palabras = _palabras(respuesta) - _palabras(pregunta)
    if not palabras:
        palabras = _palabras(respuesta)
    solape = [len(palabras & _palabras(f.texto)) / max(1, len(palabras)) for f in fragmentos]
    mejor = max(range(len(fragmentos)), key=lambda i: solape[i])
    if solape[mejor] < 0.5:
        return {"abstiene": True, "motivo": f"sin respaldo (solape {solape[mejor]:.0%})", "citados": []}
    return {"abstiene": False, "motivo": "", "citados": [mejor + 1]}


class RAG:
    def __init__(self, encoder: str = config.ENCODER_DEFECTO,
                 troceado: str = config.TROCEADO_DEFECTO,
                 reranker: bool = False, k: int = config.K_GENERACION,
                 con_generador: bool = True, modo_cita: str = config.MODO_CITA):
        config.fijar_semilla()
        self.k = k
        self.modo_cita = modo_cita
        self.fragmentos = cargar_fragmentos(troceado)
        self.indice = Indice(self.fragmentos, encoder, reranker)
        self.gen = None
        if con_generador:
            from .generador import Generador
            self.gen = Generador()

    def responder(self, pregunta: str) -> dict:
        t0 = time.perf_counter()
        recuperados = self.indice.recuperar(pregunta, self.k)
        ms_recuperar = (time.perf_counter() - t0) * 1000
        frags = [f for f, _ in recuperados]
        g = self.gen.generar(self.gen.prompt(pregunta, frags))
        d = decidir(g["texto"], frags, pregunta, self.modo_cita)

        if d["abstiene"]:
            texto_final, fuentes = NO_CONSTA, []
        else:
            # [F2] -> [1], [F3] -> [2]... y la lista de fuentes con documento y fecha
            mapa = {i: n for n, i in enumerate(d["citados"], start=1)}
            texto_final = _CITA.sub(lambda m: f"[{mapa.get(int(m.group(1)), '?')}]", g["texto"])
            fuentes = [{"n": mapa[i], "fragmento": frags[i - 1].id, "cita": frags[i - 1].cita}
                       for i in d["citados"]]
        return {
            "pregunta": pregunta,
            "respuesta": texto_final,
            "fuentes": fuentes,
            "abstiene": d["abstiene"],
            "motivo_abstencion": d["motivo"],
            "respuesta_bruta": g["texto"],
            "recuperados": [(f.id, round(s, 4)) for f, s in recuperados],
            "citados": [frags[i - 1].id for i in d["citados"]],
            "coste": {"ms_recuperar": round(ms_recuperar, 1),
                      "tokens_entrada": g["tokens_entrada"],
                      "tokens_salida": g["tokens_salida"],
                      "segundos_generar": g["segundos"],
                      "desde_cache": g["desde_cache"]},
        }


def imprimir(r: dict) -> None:
    print(f"\nPREGUNTA: {r['pregunta']}\n")
    print(r["respuesta"])
    if r["fuentes"]:
        print("\nFuentes:")
        for s in r["fuentes"]:
            print(f"  [{s['n']}] {s['cita']}  ({s['fragmento']})")
    else:
        print(f"\n(Se abstiene: {r['motivo_abstencion']})")
