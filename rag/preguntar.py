"""Hazle una pregunta nueva al asistente (lo que os pueden pedir en la defensa).

    python -m rag.preguntar "¿Cuánto tarda un cambio de comercializador?"
    python -m rag.preguntar                      (modo conversación; 'salir' para terminar)

Usa la configuración final elegida en resultados.md (ver FINAL abajo).
"""

from __future__ import annotations

import sys

from .sistema import RAG, imprimir

# Configuración final del sistema entregado (la que gana en resultados.md).
FINAL = {"encoder": "e5", "troceado": "ventana", "reranker": True, "k": 3}


def main():
    print("Cargando modelos (la primera vez se descargan, tarda unos minutos)...")
    rag = RAG(**FINAL)
    if len(sys.argv) > 1:
        imprimir(rag.responder(" ".join(sys.argv[1:])))
        return
    while True:
        q = input("\nPregunta ('salir' para terminar): ").strip()
        if q.lower() in {"salir", "exit", "q"}:
            break
        if q:
            imprimir(rag.responder(q))


if __name__ == "__main__":
    main()
