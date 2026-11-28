"""Lanza todas las evaluaciones del caso una detrás de otra y las compara.

    python -m rag.experimentos

Cada ejecución guarda su resultado en evaluacion/resultados/. La primera vez
descarga los modelos (unos 3,5 GB) y genera las 25 respuestas de cada
configuración en CPU: cuenta con una hora u hora y media en total. Las siguientes veces
reutiliza la caché y tarda un par de minutos.
"""

from __future__ import annotations

import os
import subprocess
import sys

from . import config
from .comparar import comparar

EJECUCIONES = [
    # (nombre, argumentos)
    ("base_citamodelo", ["--cita", "modelo"]),                      # diseño inicial: cita el modelo
    ("base", []),                                                    # arreglo 1: cita el sistema (mismas respuestas, caché)
    ("base_reranker", ["--reranker"]),                               # arreglo 2: reordenador (contra "enterrado")
    ("base_k1", ["--k", "1"]),                                       # barrido de k para justificar k
    ("base_k5", ["--k", "5"]),
    ("secciones", ["--troceado", "secciones"]),                      # bonus: troceado por estructura
    ("secciones_reranker", ["--troceado", "secciones", "--reranker"]),  # extra: reordenador
    ("minilm", ["--encoder", "minilm", "--sin-generar"]),            # bonus: otro encoder (solo recuperación)
    ("minilm_secciones", ["--encoder", "minilm", "--troceado", "secciones", "--sin-generar"]),
]
COMPARACIONES = [("base_citamodelo", "base"), ("base", "base_reranker"),
                 ("base", "base_k1"), ("base", "base_k5"), ("base", "secciones"),
                 ("secciones", "secciones_reranker"), ("base", "minilm"),
                 ("secciones", "minilm_secciones")]


def main():
    entorno = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    solo = set(sys.argv[1:])                    # p. ej. python -m rag.experimentos base secciones
    for nombre, extra in EJECUCIONES:
        if solo and nombre not in solo:
            continue
        print(f"\n{'=' * 70}\n  Ejecutando: {nombre}\n{'=' * 70}", flush=True)
        subprocess.run([sys.executable, "-m", "rag.evaluar", "--nombre", nombre, *extra],
                       cwd=config.RAIZ, env=entorno, check=True)

    hechos = {p.stem for p in config.RESULTADOS.glob("*.json")}
    texto = "\n\n".join(comparar(a, b) for a, b in COMPARACIONES if a in hechos and b in hechos)
    (config.RESULTADOS / "comparaciones.md").write_text(texto, encoding="utf-8")
    print("\n" + texto)
    from . import informe
    informe.main()                              # tablas de resultados.md -> resumen.md
    print(f"\nTodo guardado en {config.RESULTADOS}")


if __name__ == "__main__":
    main()
