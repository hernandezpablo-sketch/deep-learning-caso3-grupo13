"""Índice vectorial y recuperación.

El índice es una matriz numpy (n_fragmentos x 384) con los vectores normalizados:
el producto escalar es el coseno. Con ~2.000 fragmentos no hace falta FAISS.
Los vectores se guardan en rag/_cache/ para no recalcularlos en cada ejecución
(indexar es lo que se paga UNA vez; consultar es lo que se paga SIEMPRE).
"""

from __future__ import annotations

import hashlib
import time

import numpy as np

from . import config
from .corpus import Fragmento


class Indice:
    def __init__(self, fragmentos: list[Fragmento], encoder: str = config.ENCODER_DEFECTO,
                 reranker: bool = False):
        from sentence_transformers import SentenceTransformer

        self.fragmentos = fragmentos
        self.nombre_encoder = encoder
        modelo, self.pref_q, self.pref_p = config.ENCODERS[encoder]
        self.enc = SentenceTransformer(modelo)
        self.coste_indexado = {}           # se rellena en _vectorizar
        self.E = self._vectorizar()
        self.reranker = None
        if reranker:
            from sentence_transformers import CrossEncoder
            self.reranker = CrossEncoder(config.RERANKER, max_length=512)

    # ---------------------------------------------------------------- ingesta
    def _vectorizar(self) -> np.ndarray:
        textos = [self.pref_p + f.texto for f in self.fragmentos]
        huella = hashlib.sha1(("\n".join(f.id + f.texto for f in self.fragmentos)
                               + self.nombre_encoder).encode("utf-8")).hexdigest()[:12]
        ruta = config.CACHE / f"vectores_{self.nombre_encoder}_{huella}.npy"
        n_tokens = sum(len(self.enc.tokenizer(t, truncation=True, max_length=512)["input_ids"])
                       for t in textos)
        if ruta.exists():
            E = np.load(ruta)
            segundos = float(np.load(ruta.with_suffix(".seg.npy")))
            desde_cache = True
        else:
            t0 = time.perf_counter()
            E = self.enc.encode(textos, normalize_embeddings=True, batch_size=32,
                                show_progress_bar=True).astype("float32")
            segundos = time.perf_counter() - t0
            config.CACHE.mkdir(parents=True, exist_ok=True)
            np.save(ruta, E)
            np.save(ruta.with_suffix(".seg.npy"), np.array(segundos))
            desde_cache = False
        self.coste_indexado = {
            "fragmentos": len(textos),
            "tokens_embebidos": int(n_tokens),
            "segundos_cpu": round(segundos, 1),
            "medido_en_esta_ejecucion": not desde_cache,
        }
        return E

    # ---------------------------------------------------------------- consulta
    def similitudes(self, pregunta: str) -> np.ndarray:
        v = self.enc.encode([self.pref_q + pregunta], normalize_embeddings=True)[0]
        return self.E @ v

    def recuperar(self, pregunta: str, k: int) -> list[tuple[Fragmento, float]]:
        """Los k fragmentos más parecidos. Si hay reordenador, el buscador trae 20
        candidatos y el reordenador decide el orden final."""
        sims = self.similitudes(pregunta)
        if self.reranker is None:
            orden = np.argsort(-sims)[:k]
            return [(self.fragmentos[i], float(sims[i])) for i in orden]
        cand = np.argsort(-sims)[:max(k, config.CANDIDATOS_RERANKER)]
        puntos = self.reranker.predict([(pregunta, self.fragmentos[i].texto) for i in cand])
        orden = cand[np.argsort(-np.asarray(puntos))][:k]
        return [(self.fragmentos[i], float(sims[i])) for i in orden]
