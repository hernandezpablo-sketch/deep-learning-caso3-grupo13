# RAG grupo 13 · energía — arranque
1. Instalar (una vez, en un entorno de ruta corta para evitar el límite de 260 caracteres de Windows): `python -m venv C:\venv13`, `C:\venv13\Scripts\python -m pip install torch --index-url https://download.pytorch.org/whl/cpu` y `C:\venv13\Scripts\python -m pip install -r rag/requirements.txt`; en adelante, `C:\venv13\Scripts\python` en lugar de `python`.
2. Corpus: `python rag/descargar_corpus.py` (lee `corpus/manifiesto.csv`; si `corpus/texto/` ya existe, no hace falta).
3. Preguntar (sistema final: e5 + reordenador, k=3): `python -m rag.preguntar "¿Cuánto tarda un cambio de comercializador?"` (sin texto: modo conversación).
4. Reproducir todas las cifras de `evaluacion/resultados.md`: `python -m rag.experimentos` (semilla 13, decodificación voraz; deja cada ejecución en `evaluacion/resultados/` y las tablas en `resumen.md`). `rag/_cache/respuestas.json` guarda las respuestas ya generadas; si se borra, se regeneran iguales en ~2 h de CPU.
5. Una sola configuración: `python -m rag.evaluar --nombre prueba --troceado secciones [--reranker] [--encoder minilm] [--sin-generar]`; antes/después y regresiones: `python -m rag.comparar base secciones`.
