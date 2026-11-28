"""Antes y después de un arreglo, con la comprobación de regresión.

    python -m rag.comparar base secciones

Imprime la tabla de métricas de las dos ejecuciones y la lista de preguntas que
ANTES iban bien y DESPUÉS van mal (regresiones). Un arreglo sin esta lista no se
puede reportar.
"""

from __future__ import annotations

import json
import sys

from . import config

METRICAS = ["acierto@1", "acierto@3", "acierto@5", "acierto@10", "acierto@3_dificiles",
            "fidelidad", "abstencion"]
POR_PREGUNTA = ["acierto@1", "acierto@3", "correcta", "fiel", "abstiene_ok"]


def cargar(nombre: str) -> dict:
    return json.loads((config.RESULTADOS / f"{nombre}.json").read_text(encoding="utf-8"))


def _ok(f: dict, clave: str):
    if clave == "abstiene_ok":                  # solo en las sin respuesta: bien = se abstiene
        return None if ("abstiene" not in f or f["respondible"]) else f["abstiene"]
    return f.get(clave)


def comparar(a: str, b: str) -> str:
    A, B = cargar(a), cargar(b)
    l = [f"## {a} → {b}", "", f"| métrica | {a} | {b} | cambio |", "|---|---|---|---|"]
    for m in METRICAS:
        va, vb = A["metricas"].get(m), B["metricas"].get(m)
        if va is None or vb is None:
            continue
        l.append(f"| {m} | {va:.0%} | {vb:.0%} | {(vb - va) * 100:+.0f} pp |")
    fa = {f["id"]: f for f in A["filas"]}
    regresiones, mejoras = [], []
    for fb in B["filas"]:
        f0 = fa[fb["id"]]
        for c in POR_PREGUNTA:
            antes, despues = _ok(f0, c), _ok(fb, c)
            if antes is None or despues is None:
                continue
            if antes and not despues:
                regresiones.append(f"{fb['id']} ({c})")
            elif despues and not antes:
                mejoras.append(f"{fb['id']} ({c})")
    l += ["", f"Mejoran: {', '.join(mejoras) or 'ninguna'}",
          f"Regresiones (iban bien y ahora van mal): {', '.join(regresiones) or 'ninguna'}"]
    return "\n".join(l)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("uso: python -m rag.comparar <antes> <despues>")
    print(comparar(sys.argv[1], sys.argv[2]))
