# Caso III · Grupo 13 · RAG sobre el contrato y la factura de la luz

**Grupo 13:** Santiago Gairín Tardós, Nicolás Gómez Pérez del Molino y Pablo Hernández Lago.
**Sector:** energía (hogares y pymes), el mismo del proyecto final.
**Corpus:** 24 documentos públicos (7 BOE, 5 CNMC, 3 IDAE y las condiciones generales de 9 comercializadoras), detallados en `corpus/manifiesto.csv`.
**Sistema final:** `multilingual-e5-small`, troceado en ventana de 180 palabras con 30 de solapamiento (1.699 fragmentos), reordenador `mmarco-mMiniLMv2`, **k = 3** y `Qwen2.5-1.5B-Instruct` en CPU, con semilla 13 y decodificación voraz.
**Reproducción:** cada cifra de este documento sale de `python -m rag.experimentos` seguido de `python -m rag.informe` (ver `evaluacion/resultados/resumen.md`).

## 1. Resultado final (25 preguntas: 20 con respuesta, 6 de ellas difíciles, y 5 sin respuesta)

| | acierto@1 | acierto@3 | acierto@5 | acierto@10 | fidelidad | correctas | abstención | falsas abst. |
|---|---|---|---|---|---|---|---|---|
| Diseño inicial (`base_citamodelo`) | 30 % | 65 % | 80 % | 80 % | 1/13 | 2/20 | 5/5 | 18/20 |
| + arreglo 1: cita el sistema (`base`) | 30 % | 65 % | 80 % | 80 % | 11/13 | 14/20 | 5/5 | 2/20 |
| **+ arreglo 2: reordenador (`base_reranker`) = FINAL** | **45 %** | **75 %** | 80 % | 80 % | **12/15** | **15/20** | **5/5** | 2/20 |

**Cómo se mide la fidelidad.** Se cuentan solo las preguntas cuyo fragmento de oro llegó al generador, es decir, que estaba entre los k primeros. Una respuesta es fiel si da la cifra correcta **y** la cita sale del fragmento de oro. Con un criterio laxo, que acepta otro fragmento que también contiene el dato, la configuración final llega a **15/15**. Las tres diferencias (P13, P17 y P18) se explican en el §4.

## 2. Por qué k = 3 (barrido sobre e5 con troceado en ventana)

| k | acierto@k | correctas | fidelidad | tokens de entrada (mediana) | s por respuesta en CPU (mediana) |
|---|---|---|---|---|---|
| 1 | 30 % | 8/20 | 6/6 | 529 | 17,0 |
| **3** | **65 %** | **14/20** | 11/13 | 1.183 | 28,8 |
| 5 | 80 % | 14/20 | 11/16 | 1.845 | 43,5 |

**Qué ganamos y qué pagamos:**
- **De k = 1 a k = 3** se ganan 6 respuestas correctas. Con k = 1, el oro queda fuera del contexto en 14 de las 20 preguntas y el sistema se calla en 9.
- **De k = 3 a k = 5** no se gana ninguna respuesta correcta (14/20 en los dos casos). En cambio, se pagan un 56 % más de tokens y un 51 % más de tiempo, y la fidelidad baja de 85 % a 69 %. Con más fragmentos delante, el modelo cita el que no es (P13, P17, P18) o se pierde (P16 pasa a abstenerse).
- **k = 3 es el punto donde deja de compensar.**
- El hueco entre acierto@3 (65 %) y acierto@5 (80 %) no se cubre subiendo k. Se cubre **reordenando** (arreglo 2): el oro sube a los 3 primeros sin que crezca el prompt.

## 3. Abstención: qué hace el sistema cuando la respuesta no está

**Un umbral de similitud no basta.** En el diseño base, la similitud del mejor fragmento va de 0,868 a 0,929 en las preguntas con respuesta y de 0,841 a 0,883 en las que no la tienen. Los rangos se solapan, y pasa lo mismo en 8 de las 9 configuraciones probadas.
- La única excepción es `base_reranker`. Ahí la pregunta sin respuesta con más similitud (S01, 0,8568) queda por debajo de la respondible con menos (P05, 0,8571) por **3 diezmilésimas**. Un umbral ajustado a esa distancia sobre 25 preguntas se rompe con la siguiente.
- El motivo es que el coseno de e5 comprime todo hacia 0,8–0,9: **ordena bien pero no calibra**.

**La regla que usamos.** El sistema se calla si se cumple cualquiera de estas condiciones:
1. El generador responde «NO CONSTA».
2. La respuesta contiene una cifra que no aparece en ninguno de los fragmentos que recibió ni en la pregunta (verificación de cifras).
3. La respuesta no tiene cifras y menos de la mitad de sus palabras aparecen en el fragmento más parecido.
4. La pregunta nombra una empresa o un lugar que no aparece en ningún fragmento recuperado.

**Resultado: 5/5 preguntas sin respuesta rechazadas.**
- S01, S03, S04 y S05: el generador dice que no consta.
- S02 (Iberdrola): la detiene la regla 4.
- En `base`, el generador contestó a S03 (Holaluz) con «una penalización del 10 %» sacada de la cláusula de otra comercializadora. La detuvo la regla 4, porque «Holaluz» no aparece en ningún fragmento. Es el caso de libro del «fragmento de al lado».

**Coste de la regla:** 2 falsas abstenciones de 20, en P05 y P08.

## 4. Diagnóstico de cada fallo de la configuración final

Cada fallo se clasifica mirando qué recuperó el sistema en su lugar (`resumen.md`, §6b).

| id | Sitio | Justificación |
|---|---|---|
| P03 «dejo de pagar… ¿cuándo me la cortan? ¿Y con bono social?» | **No recuperado** (oro en el puesto 72) | Trae 3 fragmentos del RD 897/2017 sobre *cómo pedir* el bono social. Las palabras «bono social» dominan el vector y «suspensión por impago», que es el término del documento, no aparece en la pregunta. La respuesta sale vacía («a partir del día [fecha]») y no tiene cifra que verificar, así que la regla 3 no la para. |
| P05 «me quiero ir antes del año, ¿cuánto me cobran?» | **No recuperado** (199) | Sinónimo puro: «irme» y «cobrarme» frente a «rescisión anticipada» y «penalización». Recupera cláusulas de Integra y la guía de la CNMC. El sistema se abstiene (solape del 22 %), que es lo correcto si no tiene el dato. |
| P08 «no está en el bono social y no paga… preaviso» | **No recuperado** (42) | La pregunta dice «bono social» en negativo y el encoder no entiende la negación: trae el RD del bono social. Con el diseño base acertaba «un mes» desde una cláusula de Integra; ahora se abstiene (solape del 38 %). Es la única regresión del arreglo 2. |
| P14 «casa del pueblo sin contrato… derechos» | **No recuperado** (107) | El dato está en una nota al pie de la guía de la CNMC («3 años» de derechos de extensión) y la pregunta no dice «extensión». Además el generador inventa «4 meses» y la verificación no lo detecta, porque los enteros de 0 a 12 no se verifican (límite conocido de la regla, §5). |
| P09 «peaje 2026 por kW en horas punta, 2.0TD» | **Recuperado pero enterrado** (puesto 4, k = 3) | El oro es una fila de tabla («2.0 TD 23,324952…») y la pregunta dice «horas punta» donde la tabla dice «Periodo 1». El generador copia 0,003283 €/kWh, el término de **energía** de la tabla vecina: la cifra existe, así que pasa la verificación. |
| P13, P17, P18 | **Recuperado y «mal respondido»** solo con la métrica estricta | La cifra es correcta (dos años, 15 kW, 14 días), pero el sistema cita otro fragmento que **también la contiene**: el art. 9 del RD 897/2017, la guía de autoconsumo colectivo del IDAE que reproduce el RD 244/2019 y otra cláusula de Endesa. No es un error del sistema, sino de anotar un único oro. |

**Ningún fallo es «no indexado»:** las 20 frases de oro aparecen enteras en algún fragmento con los dos troceados probados.

## 5. Los dos arreglos, con su antes y después

**Arreglo 1: la cita la pone el sistema** (ataca «recuperado y mal respondido»).
- *Problema:* el Qwen de 1,5 B respondía bien pero no escribía la etiqueta [F2], así que el sistema se callaba en 18 de 20 preguntas.
- *Solución:* para cada cifra de la respuesta, el sistema cita el fragmento que la contiene.
- *Resultado:* fidelidad de 1/13 a **11/13**, correctas de 2/20 a **14/20** y abstención igual (5/5).
- *Regresiones: ninguna.* Las respuestas son las mismas, sacadas de la caché; solo cambia la regla.

**Arreglo 2: reordenador sobre los 20 primeros** (ataca «recuperado pero enterrado»).
- *Problema:* en P09, P10 y P18 el oro estaba en el puesto 5.
- *Resultado:* acierto@1 de 30 % a **45 %**, acierto@3 de 65 % a **75 %** y correctas de 14 a **15/20**. P10 sube del puesto 5 al 1 y pasa a ser fiel, P18 sube del 5 al 3 y P12 pasa a ser correcta.
- *Regresiones:* P08 deja de ser correcta (§4) y en P13 la cita pasa a otro fragmento que también contiene el dato.
- *Coste:* 2,7 s más de CPU por consulta, frente a unos 34 s de generación.

**Probado y descartado (bonus):**
- **Troceado por artículo o cláusula** (2.083 fragmentos): acierto@1 sube de 30 % a 40 %, pero acierto@3 baja a 60 % y acierto@5 a 65 %, y la fidelidad cae a 7/12. Nuestra lectura: al cortar por apartado salen muchos fragmentos cortos de un mismo artículo, casi iguales entre sí, que se quitan los primeros puestos unos a otros (en P01, P07 y P16 el oro baja de puesto). Con el reordenador recupera algo (70 % en @3, 15/20 correctas), pero no supera a la ventana con reordenador.
- **Otro encoder** (`paraphrase-multilingual-MiniLM-L12-v2`, mismo tamaño de vector): acierto@3 de 65 % a 40 % y acierto@10 de 80 % a 50 %. Cambiar de encoder es la palanca más barata y aquí confirma que e5 es la elección correcta.

**Límite conocido:** la verificación de cifras no revisa enteros de 0 a 12, porque suelen escribirse en letra («un mes», «diez días»). Por ahí se cuela el «4 meses» de P14. Los siguientes pasos serían verificar también los números escritos en letra y añadir búsqueda por palabras (BM25) para los sinónimos de P03, P05 y P14.

**Prueba en vivo, fuera del conjunto de evaluación.** Preguntamos *«¿Cuánto tarda un cambio de comercializador?»* con `python -m rag.preguntar`. El sistema respondió «21 días hábiles», citando el RD 216/2014, pág. 12 (v. 2023-06-14). Pasan dos cosas:
- La cifra es fiel a esa fuente, pero el RD 88/2026, también en el corpus, fija «diez días hábiles». El sistema recupera por parecido, no por vigencia, y cuando dos normas se contradicen **no sabe cuál manda**. P04 acierta solo porque la pregunta dice «según el reglamento de 2026».
- Además, «hábiles» lo añade el modelo: la fuente dice «21 días». La verificación revisa cifras, no palabras.

Arreglo propuesto: reordenar dando prioridad a la fecha más reciente cuando dos fragmentos tratan el mismo tema, y pedir al generador que avise si encuentra un conflicto.

## 6. Coste

| | Una vez (ingesta) | Cada consulta |
|---|---|---|
| Trocear y vectorizar 24 documentos | 205 s de CPU · 1.699 fragmentos · 428.252 tokens | — |
| Recuperar (e5 + reordenador) | — | 2,7 s (e5 solo: 20 ms) |
| Generar (Qwen 1,5 B en CPU, i7-1255U) | — | mediana de 33,6 s · 1.205 tokens de entrada y unos 54 de salida · **0 €** |
| El mismo prompt por API (estimación con precios del Tema A, 2026-10-02) | — | 0,0016 $ con Haiku 4.5 · 0,0048 $ con Sonnet 5 (≈ 80 $ o 240 $ al mes a 50.000 consultas) |

El modelo local no cuesta dinero, pero **33 s por respuesta no sirven en producción**. Para el prototipo del proyecto final, el generador pasará a una API, manteniendo k = 3 y la regla de abstención.

---
*Uso de IA:* el código, las ejecuciones y la redacción se han hecho con ayuda de Claude (Anthropic). La elección del sector, la revisión de las preguntas y del diagnóstico, y las conclusiones son del grupo, que responde de todo lo entregado.
