"""El que redacta: Qwen2.5-1.5B-Instruct en local, sin clave de API ni GPU.

Decodificación voraz (do_sample=False): la misma entrada da siempre la misma salida,
así que las cifras de resultados.md se reproducen. Cada respuesta se guarda en una
caché (rag/_cache/respuestas.json) indexada por la huella del prompt: si se repite la
evaluación con el mismo prompt no se vuelve a generar, y si cambia una sola letra del
prompt se genera de nuevo.
"""

from __future__ import annotations

import hashlib
import json
import time

from . import config

SISTEMA = (
    "Eres un asistente que responde dudas sobre la factura y los contratos de luz "
    "usando SOLO los fragmentos de documentos que se te dan.\n"
    "Reglas:\n"
    "1. Responde únicamente con información que aparezca en los FRAGMENTOS.\n"
    "2. Copia las cifras tal y como aparecen en el fragmento, con sus unidades.\n"
    "3. Después de cada dato pon entre corchetes la etiqueta del fragmento del que sale, "
    "por ejemplo [F2].\n"
    "4. Si los FRAGMENTOS no contienen la respuesta, responde exactamente: "
    "NO CONSTA. y nada más.\n"
    "5. Responde en español, en una o dos frases."
)


class Generador:
    def __init__(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(config.GENERADOR)
        self.mod = AutoModelForCausalLM.from_pretrained(
            config.GENERADOR, dtype=getattr(torch, config.DTYPE_GENERADOR), low_cpu_mem_usage=True)
        self.mod.eval()
        self.ruta_cache = config.CACHE / "respuestas.json"
        self.cache = (json.loads(self.ruta_cache.read_text(encoding="utf-8"))
                      if self.ruta_cache.exists() else {})

    def prompt(self, pregunta: str, fragmentos: list) -> str:
        bloques = "\n\n".join(
            f"[F{i}] (Documento: {f.titulo}; fecha {f.fecha})\n{f.texto}"
            for i, f in enumerate(fragmentos, start=1))
        mensajes = [
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": f"FRAGMENTOS:\n{bloques}\n\nPREGUNTA: {pregunta}"},
        ]
        return self.tok.apply_chat_template(mensajes, add_generation_prompt=True, tokenize=False)

    def generar(self, texto_prompt: str) -> dict:
        huella = hashlib.sha1((config.GENERADOR + config.DTYPE_GENERADOR + str(config.MAX_TOKENS_RESPUESTA) + texto_prompt).encode("utf-8")).hexdigest()
        if huella in self.cache:
            return {**self.cache[huella], "desde_cache": True}
        ent = self.tok(texto_prompt, return_tensors="pt", add_special_tokens=False)
        t0 = time.perf_counter()
        with self.torch.no_grad():
            out = self.mod.generate(**ent, max_new_tokens=config.MAX_TOKENS_RESPUESTA,
                                    do_sample=False, pad_token_id=self.tok.eos_token_id)
        segundos = time.perf_counter() - t0
        nuevos = out[0, ent.input_ids.shape[1]:]
        r = {
            "texto": self.tok.decode(nuevos, skip_special_tokens=True).strip(),
            "tokens_entrada": int(ent.input_ids.shape[1]),
            "tokens_salida": int(len(nuevos)),
            "segundos": round(segundos, 2),
        }
        self.cache[huella] = r
        config.CACHE.mkdir(parents=True, exist_ok=True)
        self.ruta_cache.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
        return {**r, "desde_cache": False}
