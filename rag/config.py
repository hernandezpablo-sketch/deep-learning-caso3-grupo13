"""Configuración del RAG del grupo 13 (sector energía). Un solo sitio para todo.

Si queréis cambiar de encoder, de troceado o de k, se cambia aquí o se pasa por
línea de comandos a evaluar.py. Nada más del código guarda números mágicos.
"""

from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np

# Windows sin permisos de administrador no crea enlaces simbólicos en la caché de
# Hugging Face: funciona igual copiando, así que silenciamos el aviso.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# --------------------------------------------------------------------------
# Rutas
# --------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[1]
CORPUS_TEXTO = RAIZ / "corpus" / "texto"
MANIFIESTO = RAIZ / "corpus" / "manifiesto.csv"
PREGUNTAS = RAIZ / "evaluacion" / "preguntas.json"
RESULTADOS = RAIZ / "evaluacion" / "resultados"
CACHE = RAIZ / "rag" / "_cache"          # vectores y respuestas ya calculadas

# --------------------------------------------------------------------------
# Modelos (todos abiertos, sin clave de API, corren en CPU)
# --------------------------------------------------------------------------
ENCODERS = {
    # nombre corto -> (modelo de Hugging Face, prefijo pregunta, prefijo pasaje)
    "e5": ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    "minilm": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "", ""),
}
ENCODER_DEFECTO = "e5"

# Reordenador (cross-encoder): lee pregunta y fragmento juntos. Multilingüe.
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
CANDIDATOS_RERANKER = 20       # el reordenador solo mira los 20 primeros del buscador

# El que redacta: el mismo del cuaderno de clase.
GENERADOR = "Qwen/Qwen2.5-1.5B-Instruct"
# float32 y no bfloat16: en un portátil Intel sin instrucciones bf16 nativas
# (i7-1255U), bfloat16 se emula y tardaba ~146 s por respuesta. 1,5 B en float32
# ocupa ~6 GB de RAM, que con 16 GB caben.
DTYPE_GENERADOR = "float32"
MAX_TOKENS_RESPUESTA = 120
MODO_CITA = "sistema"           # "modelo" (diseño inicial) o "sistema" (arreglo 1)

# --------------------------------------------------------------------------
# Troceado y recuperación
# --------------------------------------------------------------------------
TROCEADO_DEFECTO = "ventana"    # "ventana" (tamaño fijo) o "secciones" (por artículo/cláusula)
PALABRAS_POR_TROZO = 180        # ~300 tokens del encoder
SOLAPE_PALABRAS = 30            # ~17 % de solapamiento
MIN_PALABRAS_SECCION = 40       # secciones más cortas se unen a la siguiente
K_GENERACION = 3                # fragmentos que se le pasan al generador
KS_EVALUACION = (1, 3, 5, 10)   # barrido de acierto@k

# --------------------------------------------------------------------------
# Reproducibilidad
# --------------------------------------------------------------------------
SEMILLA = 13                    # grupo 13


def fijar_semilla(semilla: int = SEMILLA) -> None:
    random.seed(semilla)
    np.random.seed(semilla)
    try:
        import torch
        torch.manual_seed(semilla)
        # En CPU, usar la mitad de los hilos va más fino dentro de un portátil.
        torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    except ImportError:
        pass


# Precios de referencia para estimar qué costaría servir esto por API
# (USD por millón de tokens, entrada / salida). Fuente: diapositivas Tema A,
# precios de lista a 2026-10-02. Es una ESTIMACIÓN, no una medida.
PRECIOS_API_REFERENCIA = {
    "Claude Haiku 4.5": (1.0, 5.0),
    "Claude Sonnet 5": (3.0, 15.0),
}
