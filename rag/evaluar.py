"""Evalúa el RAG sobre evaluacion/preguntas.json y guarda TODOS los números.

    python -m rag.evaluar --nombre base
    python -m rag.evaluar --nombre secciones --troceado secciones
    python -m rag.evaluar --nombre reranker --reranker
    python -m rag.evaluar --nombre minilm --encoder minilm --sin-generar

Mide los cuatro números del caso, sobre el mismo conjunto y con la semilla fija:
  1. acierto@k (k = 1, 3, 5, 10): ¿está el fragmento de oro entre los k primeros?
  2. fidelidad: de las preguntas con el oro dentro del contexto del generador,
     cuántas responden con la cifra correcta Y citando el fragmento de oro.
  3. abstención: de las 5 preguntas sin respuesta, cuántas rechaza.
  4. coste: lo que se paga una vez (indexar) y lo que se paga en cada consulta.
Y clasifica cada fallo en uno de los cuatro sitios donde se rompe un RAG.

Resultado: evaluacion/resultados/<nombre>.json y <nombre>.md
"""

from __future__ import annotations

import argparse
import json
import re
import statistics as st

import numpy as np

from . import config
from .sistema import RAG


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def es_oro(frag, oro: dict) -> bool:
    return frag.documento == oro["documento"] and _norm(oro["texto"]) in _norm(frag.texto)


def puesto_oro(rag: RAG, pregunta: str, oro: dict) -> int | None:
    """Puesto (1, 2, ...) del primer fragmento de oro en el orden del sistema.
    None si ningún fragmento contiene el texto de oro (= no indexado)."""
    if not any(es_oro(f, oro) for f in rag.fragmentos):
        return None
    if rag.indice.reranker is not None:
        top = rag.indice.recuperar(pregunta, config.CANDIDATOS_RERANKER)
        for i, (f, _) in enumerate(top, start=1):
            if es_oro(f, oro):
                return i
        resto = np.argsort(-rag.indice.similitudes(pregunta))   # fuera de los 20: orden del buscador
        ids_top = {f.id for f, _ in top}
        pos = len(top)
        for i in resto:
            f = rag.fragmentos[i]
            if f.id in ids_top:
                continue
            pos += 1
            if es_oro(f, oro):
                return pos
    orden = np.argsort(-rag.indice.similitudes(pregunta))
    for pos, i in enumerate(orden, start=1):
        if es_oro(rag.fragmentos[i], oro):
            return pos
    return None


def contiene_claves(texto: str, claves: list[list[str]]) -> bool:
    t = _norm(texto)
    return all(any(_norm(alt) in t for alt in grupo) for grupo in claves)


def evaluar(args) -> dict:
    rag = RAG(encoder=args.encoder, troceado=args.troceado, reranker=args.reranker,
              k=args.k, con_generador=not args.sin_generar, modo_cita=args.cita)
    preguntas = json.loads(config.PREGUNTAS.read_text(encoding="utf-8"))["preguntas"]
    filas = []
    for n, p in enumerate(preguntas, start=1):
        print(f"  [{n:2d}/{len(preguntas)}] {p['id']} ...", end=" ", flush=True)
        fila = {"id": p["id"], "tipo": p["tipo"], "pregunta": p["pregunta"],
                "respondible": p["respondible"]}
        top10 = rag.indice.recuperar(p["pregunta"], 10)
        fila["top10"] = [(f.id, round(s, 4)) for f, s in top10]
        fila["sim_max"] = top10[0][1]
        if p["respondible"]:
            puestos = [puesto_oro(rag, p["pregunta"], o) for o in p["oro"]]
            fila["puestos_oro"] = puestos
            # Si la pregunta necesita varios fragmentos, cuenta el peor de ellos.
            fila["puesto"] = None if None in puestos else max(puestos)
            for k in config.KS_EVALUACION:
                fila[f"acierto@{k}"] = fila["puesto"] is not None and fila["puesto"] <= k
        if not args.sin_generar:
            r = rag.responder(p["pregunta"])
            fila.update({k: r[k] for k in ("respuesta", "respuesta_bruta", "abstiene",
                                           "motivo_abstencion", "citados", "fuentes", "coste")})
            if p["respondible"]:
                oro_ctx = fila["puesto"] is not None and fila["puesto"] <= args.k
                frag_por_id = {f.id: f for f in rag.fragmentos}
                cita_oro = any(es_oro(frag_por_id[c], o) for c in r["citados"] for o in p["oro"])
                correcta = (not r["abstiene"]) and contiene_claves(r["respuesta_bruta"],
                                                                   p["respuesta_clave"])
                fila.update({"oro_en_contexto": oro_ctx, "correcta": correcta,
                             "cita_oro": cita_oro, "fiel": correcta and cita_oro})
        filas.append(fila)
        if "coste" in fila:
            c = fila["coste"]
            print("(caché)" if c["desde_cache"] else f"{c['segundos_generar']:.0f} s", flush=True)
        else:
            print("ok", flush=True)

    res = {"config": {"nombre": args.nombre, "encoder": config.ENCODERS[args.encoder][0],
                      "troceado": args.troceado, "reranker": config.RERANKER if args.reranker else None,
                      "k_generacion": args.k, "modo_cita": args.cita, "generador": None if args.sin_generar else config.GENERADOR,
                      "semilla": config.SEMILLA, "n_fragmentos": len(rag.fragmentos),
                      "n_documentos": len({f.documento for f in rag.fragmentos})},
           "filas": filas}
    res["metricas"] = metricas(res, args)
    res["fallos"] = [] if args.sin_generar else clasificar_fallos(res, args.k)
    res["coste"] = coste(rag, filas, args)
    return res


def metricas(res: dict, args) -> dict:
    resp = [f for f in res["filas"] if f["respondible"]]
    sin = [f for f in res["filas"] if not f["respondible"]]
    m = {f"acierto@{k}": sum(f[f"acierto@{k}"] for f in resp) / len(resp) for k in config.KS_EVALUACION}
    m["acierto@3_dificiles"] = (sum(f["acierto@3"] for f in resp if f["tipo"] == "dificil")
                                / max(1, sum(f["tipo"] == "dificil" for f in resp)))
    sims_r = [f["sim_max"] for f in resp]
    sims_s = [f["sim_max"] for f in sin]
    m["similitud_max_respondibles"] = [round(min(sims_r), 3), round(max(sims_r), 3)]
    m["similitud_max_sin_respuesta"] = [round(min(sims_s), 3), round(max(sims_s), 3)]
    m["umbral_separa"] = max(sims_s) < min(sims_r)
    if not args.sin_generar:
        ctx = [f for f in resp if f["oro_en_contexto"]]
        m["fidelidad"] = sum(f["fiel"] for f in ctx) / max(1, len(ctx))
        m["fidelidad_n"] = f"{sum(f['fiel'] for f in ctx)}/{len(ctx)}"
        m["respuestas_correctas"] = f"{sum(f['correcta'] for f in resp)}/{len(resp)}"
        m["abstencion"] = sum(f["abstiene"] for f in sin) / len(sin)
        m["abstencion_n"] = f"{sum(f['abstiene'] for f in sin)}/{len(sin)}"
        m["falsas_abstenciones"] = f"{sum(f['abstiene'] for f in resp)}/{len(resp)}"
        m["respuestas_sin_cita"] = sum(1 for f in res["filas"] if not f["abstiene"] and not f["fuentes"])
    return m


def clasificar_fallos(res: dict, k: int) -> list[dict]:
    """Cada pregunta respondible que no acaba bien, en uno de los cuatro sitios."""
    fallos = []
    for f in res["filas"]:
        if not f["respondible"] or f["fiel"]:
            continue
        if f["puesto"] is None:
            sitio = "no indexado"
            porque = "ningún fragmento contiene el texto de oro entero: el troceado lo partió"
        elif f["puesto"] > 10:
            sitio = "no recuperado"
            porque = f"el oro queda en el puesto {f['puesto']}, fuera de los 10 primeros"
        elif f["puesto"] > k:
            sitio = "recuperado pero enterrado"
            porque = f"el oro está en el puesto {f['puesto']} y al generador solo le llegan {k}"
        else:
            sitio = "recuperado y mal respondido"
            if f["abstiene"]:
                porque = f"tenía el oro delante y se abstuvo ({f['motivo_abstencion']})"
            elif not f["correcta"]:
                porque = "tenía el oro delante y dio otra cifra"
            else:
                porque = "cifra correcta pero citando otro fragmento"
        fallos.append({"id": f["id"], "sitio": sitio, "porque": porque, "puesto_oro": f["puesto"],
                       "recuperado_en_su_lugar": [i for i, _ in f["top10"][:k]],
                       "respuesta_bruta": f.get("respuesta_bruta", "")})
    return fallos


def coste(rag: RAG, filas: list[dict], args) -> dict:
    c = {"una_vez_indexar": rag.indice.coste_indexado}
    if args.sin_generar:
        return c
    medidas = [f["coste"] for f in filas]
    nuevas = [m for m in medidas if not m["desde_cache"]]
    tin = st.mean(m["tokens_entrada"] for m in medidas)
    tout = st.mean(m["tokens_salida"] for m in medidas)
    c["cada_consulta"] = {
        "ms_recuperar_media": round(st.mean(m["ms_recuperar"] for m in medidas), 1),
        "tokens_entrada_media": round(tin), "tokens_salida_media": round(tout),
        "segundos_generar_media_cpu": (round(st.mean(m["segundos_generar"] for m in nuevas), 1)
                                       if nuevas else "todas desde caché; ver ejecución anterior"),
        "coste_local_eur": 0.0,
    }
    c["estimacion_si_fuera_por_api_usd_por_consulta"] = {
        modelo: round((tin * pin + tout * pout) / 1e6, 5)
        for modelo, (pin, pout) in config.PRECIOS_API_REFERENCIA.items()}
    return c


def a_markdown(res: dict) -> str:
    m, cf = res["metricas"], res["config"]
    l = [f"# Resultados: {cf['nombre']}", "",
         f"Encoder `{cf['encoder']}` · troceado `{cf['troceado']}` · reordenador `{cf['reranker']}` · "
         f"k={cf['k_generacion']} · cita `{cf.get('modo_cita')}` · generador `{cf['generador']}` · semilla {cf['semilla']} · "
         f"{cf['n_fragmentos']} fragmentos de {cf['n_documentos']} documentos", "",
         "| acierto@1 | acierto@3 | acierto@5 | acierto@10 | fidelidad | abstención |",
         "|---|---|---|---|---|---|",
         f"| {m['acierto@1']:.0%} | {m['acierto@3']:.0%} | {m['acierto@5']:.0%} | {m['acierto@10']:.0%} | "
         f"{m.get('fidelidad_n', '—')} | {m.get('abstencion_n', '—')} |", ""]
    l += ["| id | tipo | puesto oro | @1 | @3 | @5 | @10 | correcta | cita oro | abstiene |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for f in res["filas"]:
        if f["respondible"]:
            l.append(f"| {f['id']} | {f['tipo']} | {f['puesto']} | " +
                     " | ".join("✓" if f[f"acierto@{k}"] else "·" for k in config.KS_EVALUACION) +
                     f" | {'✓' if f.get('correcta') else '·'} | {'✓' if f.get('cita_oro') else '·'} | "
                     f"{'sí' if f.get('abstiene') else 'no'} |")
        else:
            l.append(f"| {f['id']} | sin respuesta | — | | | | | | | {'sí' if f.get('abstiene') else 'no'} |")
    if res["fallos"]:
        l += ["", "## Fallos", "", "| id | sitio | por qué | recuperado en su lugar |", "|---|---|---|---|"]
        l += [f"| {x['id']} | {x['sitio']} | {x['porque']} | {', '.join(x['recuperado_en_su_lugar'])} |"
              for x in res["fallos"]]
    l += ["", "## Similitud máxima (¿separa un umbral?)", "",
          f"Respondibles: {m['similitud_max_respondibles']} · sin respuesta: "
          f"{m['similitud_max_sin_respuesta']} · ¿un umbral las separa? {'sí' if m['umbral_separa'] else 'no'}",
          "", "## Coste", "", "```", json.dumps(res["coste"], ensure_ascii=False, indent=2), "```"]
    return "\n".join(l)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", required=True)
    ap.add_argument("--encoder", default=config.ENCODER_DEFECTO, choices=list(config.ENCODERS))
    ap.add_argument("--troceado", default=config.TROCEADO_DEFECTO, choices=["ventana", "secciones"])
    ap.add_argument("--reranker", action="store_true")
    ap.add_argument("--k", type=int, default=config.K_GENERACION)
    ap.add_argument("--cita", default=config.MODO_CITA, choices=["modelo", "sistema"],
                    help="quién pone la cita: el modelo (diseño inicial) o el sistema (arreglo)")
    ap.add_argument("--sin-generar", action="store_true", help="solo mide la recuperación")
    args = ap.parse_args()

    res = evaluar(args)
    config.RESULTADOS.mkdir(parents=True, exist_ok=True)
    (config.RESULTADOS / f"{args.nombre}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    md = a_markdown(res)
    (config.RESULTADOS / f"{args.nombre}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
