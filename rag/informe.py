"""Saca de los resultados guardados TODAS las tablas que cita evaluacion/resultados.md.

    python -m rag.informe            -> escribe evaluacion/resultados/resumen.md

No llama a ningún modelo: solo lee evaluacion/resultados/*.json. Así cualquier
cifra del informe se puede comprobar contra lo que salió al ejecutar.
Los tiempos de generación se dan en MEDIANA: una ejecución puede quedarse
parada horas si el portátil entra en suspensión, y la media lo esconde mal.
"""

from __future__ import annotations

import json
import statistics as st

from . import config
from .comparar import comparar
from .corpus import cargar_fragmentos
from .evaluar import contiene_claves

_FRAGS = {}


def fidelidad_laxa(r):
    """Como la fidelidad, pero acepta que la cita sea OTRO fragmento que también
    contiene la respuesta correcta (la anotación de oro marca un solo sitio, y
    algunos datos aparecen en dos documentos)."""
    t = r["config"]["troceado"]
    if t not in _FRAGS:
        _FRAGS[t] = {f.id: f for f in cargar_fragmentos(t)}
    frags = _FRAGS[t]
    claves = {p["id"]: p["respuesta_clave"] for p in
              json.loads(config.PREGUNTAS.read_text(encoding="utf-8"))["preguntas"]}
    ctx = [f for f in r["filas"] if f["respondible"] and f.get("oro_en_contexto")]
    ok = sum(f["correcta"] and any(contiene_claves(frags[c].texto, claves[f["id"]]) for c in f["citados"])
             for f in ctx)
    return f"{ok}/{len(ctx)}"

CONFIGS = ["base_citamodelo", "base", "base_reranker", "base_k1", "base_k5",
           "secciones", "secciones_reranker", "minilm", "minilm_secciones"]


def cargar(nombre):
    ruta = config.RESULTADOS / f"{nombre}.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def fila_resumen(nombre, r):
    m, cf = r["metricas"], r["config"]
    resp = [f for f in r["filas"] if f["respondible"]]
    gen = cf["generador"] is not None
    correctas = sum(f.get("correcta", False) for f in resp) if gen else None
    seg = [f["coste"]["segundos_generar"] for f in r["filas"]] if gen else []
    tin = [f["coste"]["tokens_entrada"] for f in r["filas"]] if gen else []
    return {
        "nombre": nombre,
        "encoder": cf["encoder"].split("/")[-1], "troceado": cf["troceado"],
        "reranker": "sí" if cf["reranker"] else "no", "k": cf["k_generacion"],
        "cita": cf.get("modo_cita") if gen else "—",
        **{f"@{k}": m[f"acierto@{k}"] for k in config.KS_EVALUACION},
        "fid": m.get("fidelidad_n", "—"), "fid_pct": m.get("fidelidad"),
        "fid_laxa": fidelidad_laxa(r) if gen else "—",
        "correctas": f"{correctas}/{len(resp)}" if gen else "—",
        "abst": m.get("abstencion_n", "—"), "falsas": m.get("falsas_abstenciones", "—"),
        "tokens_in": round(st.median(tin)) if tin else None,
        "seg_mediana": round(st.median(seg), 1) if seg else None,
        "ms_recuperar": (r["coste"].get("cada_consulta", {}) or {}).get("ms_recuperar_media"),
        "frag": cf["n_fragmentos"], "indexar_s": r["coste"]["una_vez_indexar"]["segundos_cpu"],
        "sim_r": m["similitud_max_respondibles"], "sim_s": m["similitud_max_sin_respuesta"],
        "separa": m["umbral_separa"],
    }


def pct(x):
    return "—" if x is None else f"{x:.0%}"


def main():
    res = {n: cargar(n) for n in CONFIGS}
    filas = [fila_resumen(n, r) for n, r in res.items() if r]
    l = ["# Resumen de todas las ejecuciones (generado por `python -m rag.informe`)", "",
         "## 1. Todas las configuraciones", "",
         "| ejecución | encoder | troceado | reord. | k | cita | @1 | @3 | @5 | @10 | fidelidad | fid. laxa | correctas | abstención | falsas abst. |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in filas:
        l.append(f"| {f['nombre']} | {f['encoder']} | {f['troceado']} | {f['reranker']} | {f['k']} | {f['cita']} | "
                 f"{pct(f['@1'])} | {pct(f['@3'])} | {pct(f['@5'])} | {pct(f['@10'])} | {f['fid']} | {f['fid_laxa']} | "
                 f"{f['correctas']} | {f['abst']} | {f['falsas']} |")

    l += ["", "## 2. Barrido de k (e5 + ventana, sin reordenador)", "",
          "| k | acierto@k | correctas | fidelidad | tokens de entrada (mediana) | s por respuesta en CPU (mediana) |",
          "|---|---|---|---|---|---|"]
    for n in ("base_k1", "base", "base_k5"):
        f = next((x for x in filas if x["nombre"] == n), None)
        if f:
            l.append(f"| {f['k']} | {pct(f['@' + str(f['k'])])} | {f['correctas']} | {f['fid']} | "
                     f"{f['tokens_in']} | {f['seg_mediana']} |")

    l += ["", "## 3. Coste", "",
          "| ejecución | fragmentos | indexar (s, una vez) | recuperar (ms/consulta) | tokens entrada (mediana) | generar (s, mediana) |",
          "|---|---|---|---|---|---|"]
    for f in filas:
        l.append(f"| {f['nombre']} | {f['frag']} | {f['indexar_s']} | {f['ms_recuperar'] or '—'} | "
                 f"{f['tokens_in'] or '—'} | {f['seg_mediana'] or '—'} |")

    l += ["", "## 4. ¿Separa un umbral de similitud? (similitud del mejor fragmento)", "",
          "| ejecución | con respuesta (mín–máx) | sin respuesta (mín–máx) | ¿separa? |", "|---|---|---|---|"]
    for f in filas:
        l.append(f"| {f['nombre']} | {f['sim_r'][0]}–{f['sim_r'][1]} | {f['sim_s'][0]}–{f['sim_s'][1]} | "
                 f"{'sí' if f['separa'] else 'no'} |")

    l += ["", "## 5. Antes y después, con regresiones", ""]
    for a, b in [("base_citamodelo", "base"), ("base", "base_reranker"), ("base", "secciones"),
                 ("secciones", "secciones_reranker"), ("base", "minilm")]:
        if res.get(a) and res.get(b):
            l += [comparar(a, b), ""]

    final = res.get("base_reranker")
    if final:
        l += ["## 6a. Por qué se calla la configuración final", "",
              "| id | ¿tenía respuesta? | motivo |", "|---|---|---|"]
        l += [f"| {f['id']} | {'sí' if f['respondible'] else 'no'} | {f['motivo_abstencion']} |"
              for f in final["filas"] if f.get("abstiene")]
        sims = sorted((f["sim_max"], f["id"]) for f in final["filas"])
        l += ["", "Similitud del mejor fragmento, de menor a mayor (las 10 primeras): " +
              ", ".join(f"{i} {s:.4f}" for s, i in sims[:10]), ""]
        l += ["## 6b. Fallos de la configuración final (base_reranker)", "",
              "| id | sitio | por qué | recuperado en su lugar |", "|---|---|---|---|"]
        l += [f"| {x['id']} | {x['sitio']} | {x['porque']} | {', '.join(x['recuperado_en_su_lugar'])} |"
              for x in final["fallos"]]
        l += ["", "Respuestas brutas de las preguntas que fallan:", ""]
        por_id = {f["id"]: f for f in final["filas"]}
        for x in final["fallos"]:
            f = por_id[x["id"]]
            l.append(f"- **{x['id']}** ({f['pregunta']}) → «{f.get('respuesta_bruta', '')[:220]}» "
                     f"· citados: {', '.join(f.get('citados', [])) or '—'}")

    salida = config.RESULTADOS / "resumen.md"
    salida.write_text("\n".join(l), encoding="utf-8")
    print("\n".join(l))
    print(f"\nEscrito en {salida}")


if __name__ == "__main__":
    main()
