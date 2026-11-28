# Resumen de todas las ejecuciones (generado por `python -m rag.informe`)

## 1. Todas las configuraciones

| ejecución | encoder | troceado | reord. | k | cita | @1 | @3 | @5 | @10 | fidelidad | fid. laxa | correctas | abstención | falsas abst. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base_citamodelo | multilingual-e5-small | ventana | no | 3 | modelo | 30% | 65% | 80% | 80% | 1/13 | 1/13 | 2/20 | 5/5 | 18/20 |
| base | multilingual-e5-small | ventana | no | 3 | sistema | 30% | 65% | 80% | 80% | 11/13 | 12/13 | 14/20 | 5/5 | 2/20 |
| base_reranker | multilingual-e5-small | ventana | sí | 3 | sistema | 45% | 75% | 80% | 80% | 12/15 | 15/15 | 15/20 | 5/5 | 2/20 |
| base_k1 | multilingual-e5-small | ventana | no | 1 | sistema | 30% | 65% | 80% | 80% | 6/6 | 6/6 | 8/20 | 5/5 | 9/20 |
| base_k5 | multilingual-e5-small | ventana | no | 5 | sistema | 30% | 65% | 80% | 80% | 11/16 | 14/16 | 14/20 | 5/5 | 3/20 |
| secciones | multilingual-e5-small | secciones | no | 3 | sistema | 40% | 60% | 65% | 70% | 7/12 | 9/12 | 11/20 | 5/5 | 4/20 |
| secciones_reranker | multilingual-e5-small | secciones | sí | 3 | sistema | 40% | 70% | 75% | 80% | 11/14 | 13/14 | 15/20 | 5/5 | 4/20 |
| minilm | paraphrase-multilingual-MiniLM-L12-v2 | ventana | no | 3 | — | 25% | 40% | 50% | 50% | — | — | — | — | — |
| minilm_secciones | paraphrase-multilingual-MiniLM-L12-v2 | secciones | no | 3 | — | 25% | 35% | 35% | 45% | — | — | — | — | — |

## 2. Barrido de k (e5 + ventana, sin reordenador)

| k | acierto@k | correctas | fidelidad | tokens de entrada (mediana) | s por respuesta en CPU (mediana) |
|---|---|---|---|---|---|
| 1 | 30% | 8/20 | 6/6 | 529 | 17.0 |
| 3 | 65% | 14/20 | 11/13 | 1183 | 28.8 |
| 5 | 80% | 14/20 | 11/16 | 1845 | 43.5 |

## 3. Coste

| ejecución | fragmentos | indexar (s, una vez) | recuperar (ms/consulta) | tokens entrada (mediana) | generar (s, mediana) |
|---|---|---|---|---|---|
| base_citamodelo | 1699 | 205.4 | 22.4 | 1183 | 28.8 |
| base | 1699 | 205.4 | 20.3 | 1183 | 28.8 |
| base_reranker | 1699 | 205.4 | 2699.3 | 1205 | 33.6 |
| base_k1 | 1699 | 205.4 | 25.9 | 529 | 17.0 |
| base_k5 | 1699 | 205.4 | 24.7 | 1845 | 43.5 |
| secciones | 2083 | 189.4 | 68.0 | 1065 | 31.7 |
| secciones_reranker | 2083 | 189.4 | 3946.9 | 1127 | 30.1 |
| minilm | 1699 | 76.1 | — | — | — |
| minilm_secciones | 2083 | 82.6 | — | — | — |

## 4. ¿Separa un umbral de similitud? (similitud del mejor fragmento)

| ejecución | con respuesta (mín–máx) | sin respuesta (mín–máx) | ¿separa? |
|---|---|---|---|
| base_citamodelo | 0.868–0.929 | 0.841–0.883 | no |
| base | 0.868–0.929 | 0.841–0.883 | no |
| base_reranker | 0.857–0.928 | 0.826–0.857 | sí |
| base_k1 | 0.868–0.929 | 0.841–0.883 | no |
| base_k5 | 0.868–0.929 | 0.841–0.883 | no |
| secciones | 0.868–0.929 | 0.834–0.872 | no |
| secciones_reranker | 0.858–0.929 | 0.834–0.872 | no |
| minilm | 0.533–0.867 | 0.487–0.711 | no |
| minilm_secciones | 0.51–0.865 | 0.449–0.734 | no |

## 5. Antes y después, con regresiones

## base_citamodelo → base

| métrica | base_citamodelo | base | cambio |
|---|---|---|---|
| acierto@1 | 30% | 30% | +0 pp |
| acierto@3 | 65% | 65% | +0 pp |
| acierto@5 | 80% | 80% | +0 pp |
| acierto@10 | 80% | 80% | +0 pp |
| acierto@3_dificiles | 33% | 33% | +0 pp |
| fidelidad | 8% | 85% | +77 pp |
| abstencion | 100% | 100% | +0 pp |

Mejoran: P01 (correcta), P01 (fiel), P02 (correcta), P02 (fiel), P04 (correcta), P04 (fiel), P06 (correcta), P06 (fiel), P07 (correcta), P07 (fiel), P11 (correcta), P11 (fiel), P13 (correcta), P13 (fiel), P15 (correcta), P15 (fiel), P16 (correcta), P16 (fiel), P17 (correcta), P18 (correcta), P19 (correcta), P19 (fiel)
Regresiones (iban bien y ahora van mal): ninguna

## base → base_reranker

| métrica | base | base_reranker | cambio |
|---|---|---|---|
| acierto@1 | 30% | 45% | +15 pp |
| acierto@3 | 65% | 75% | +10 pp |
| acierto@5 | 80% | 80% | +0 pp |
| acierto@10 | 80% | 80% | +0 pp |
| acierto@3_dificiles | 33% | 33% | +0 pp |
| fidelidad | 85% | 80% | -5 pp |
| abstencion | 100% | 100% | +0 pp |

Mejoran: P07 (acierto@1), P10 (acierto@1), P10 (acierto@3), P10 (correcta), P10 (fiel), P12 (correcta), P12 (fiel), P15 (acierto@1), P18 (acierto@3)
Regresiones (iban bien y ahora van mal): P08 (correcta), P13 (fiel)

## base → secciones

| métrica | base | secciones | cambio |
|---|---|---|---|
| acierto@1 | 30% | 40% | +10 pp |
| acierto@3 | 65% | 60% | -5 pp |
| acierto@5 | 80% | 65% | -15 pp |
| acierto@10 | 80% | 70% | -10 pp |
| acierto@3_dificiles | 33% | 33% | +0 pp |
| fidelidad | 85% | 58% | -26 pp |
| abstencion | 100% | 100% | +0 pp |

Mejoran: P06 (acierto@1), P09 (acierto@3), P10 (acierto@1), P10 (acierto@3), P10 (correcta), P10 (fiel), P12 (correcta), P12 (fiel), P15 (acierto@1), P19 (acierto@1)
Regresiones (iban bien y ahora van mal): P01 (acierto@1), P01 (acierto@3), P01 (correcta), P01 (fiel), P04 (fiel), P06 (correcta), P06 (fiel), P07 (acierto@3), P07 (correcta), P07 (fiel), P08 (correcta), P13 (fiel), P16 (acierto@1), P16 (acierto@3), P16 (correcta), P16 (fiel)

## secciones → secciones_reranker

| métrica | secciones | secciones_reranker | cambio |
|---|---|---|---|
| acierto@1 | 40% | 40% | +0 pp |
| acierto@3 | 60% | 70% | +10 pp |
| acierto@5 | 65% | 75% | +10 pp |
| acierto@10 | 70% | 80% | +10 pp |
| acierto@3_dificiles | 33% | 33% | +0 pp |
| fidelidad | 58% | 79% | +20 pp |
| abstencion | 100% | 100% | +0 pp |

Mejoran: P01 (acierto@3), P01 (correcta), P01 (fiel), P04 (fiel), P06 (correcta), P06 (fiel), P07 (acierto@1), P07 (acierto@3), P07 (correcta), P07 (fiel), P08 (correcta)
Regresiones (iban bien y ahora van mal): P06 (acierto@1)

## base → minilm

| métrica | base | minilm | cambio |
|---|---|---|---|
| acierto@1 | 30% | 25% | -5 pp |
| acierto@3 | 65% | 40% | -25 pp |
| acierto@5 | 80% | 50% | -30 pp |
| acierto@10 | 80% | 50% | -30 pp |
| acierto@3_dificiles | 33% | 17% | -17 pp |

Mejoran: P04 (acierto@1), P15 (acierto@1), P18 (acierto@3)
Regresiones (iban bien y ahora van mal): P06 (acierto@3), P07 (acierto@3), P11 (acierto@1), P13 (acierto@3), P16 (acierto@1), P16 (acierto@3), P17 (acierto@3), P19 (acierto@3), P20 (acierto@1)

## 6a. Por qué se calla la configuración final

| id | ¿tenía respuesta? | motivo |
|---|---|---|
| P05 | sí | sin respaldo (solape 22%) |
| P08 | sí | sin respaldo (solape 38%) |
| S01 | no | el generador dice que no consta |
| S02 | no | nombre ausente de los fragmentos: Iberdrola, Plan |
| S03 | no | el generador dice que no consta |
| S04 | no | el generador dice que no consta |
| S05 | no | el generador dice que no consta |

Similitud del mejor fragmento, de menor a mayor (las 10 primeras): S03 0.8257, S04 0.8509, S05 0.8525, S02 0.8557, S01 0.8568, P05 0.8571, P06 0.8613, P10 0.8671, P14 0.8691, P16 0.8757

## 6b. Fallos de la configuración final (base_reranker)

| id | sitio | por qué | recuperado en su lugar |
|---|---|---|---|
| P03 | no recuperado | el oro queda en el puesto 72, fuera de los 10 primeros | BOE-BONOSOCIAL#0106, BOE-BONOSOCIAL#0112, BOE-BONOSOCIAL#0101 |
| P05 | no recuperado | el oro queda en el puesto 199, fuera de los 10 primeros | INT-CCGG#0055, CNMC-GUIA-ELEC#0017, CNMC-GUIA-ELEC#0019 |
| P08 | no recuperado | el oro queda en el puesto 42, fuera de los 10 primeros | BOE-BONOSOCIAL#0108, BOE-BONOSOCIAL#0101, INT-CCGG#0022 |
| P09 | recuperado pero enterrado | el oro está en el puesto 4 y al generador solo le llegan 3 | CNMC-NP-PEAJES26#0002, BOE-PEAJES-2026#0022, BOE-PEAJES-2026#0025 |
| P13 | recuperado y mal respondido | cifra correcta pero citando otro fragmento | BOE-BONOSOCIAL#0041, BOE-BONOSOCIAL#0040, CNMC-GUIA-ELEC#0025 |
| P14 | no recuperado | el oro queda en el puesto 107, fuera de los 10 primeros | BOE-BONOSOCIAL#0112, REP-CCGG#0023, BOE-BONOSOCIAL#0106 |
| P17 | recuperado y mal respondido | cifra correcta pero citando otro fragmento | IDAE-COLECTIVO#0066, IDAE-COLECTIVO#0065, BOE-AUTOCONSUMO#0051 |
| P18 | recuperado y mal respondido | cifra correcta pero citando otro fragmento | END-CCGG#0055, END-CCGG#0020, END-CCGG#0052 |

Respuestas brutas de las preguntas que fallan:

- **P03** (Si dejo de pagar los recibos de la luz, ¿cuánto tiempo tiene que pasar para que me la corten? ¿Y si tengo el bono social?) → «Si dejas de pagar los recibos de la luz, a partir del día [fecha] la empresa distribuidora podrá suspender tu suministro de electricidad. Si tienes el bono social, puedes solicitarlo a tu comercializadora de referencia p» · citados: BOE-BONOSOCIAL#0106
- **P05** (Tengo una tarifa a precio fijo y me quiero ir antes de que se cumpla el primer año, ¿cuánto me pueden cobrar como máximo por marcharme?) → «Como cliente de Integra Energía, tienes derecho a cancelar tu contrato sin penalización después de un mes de antelación. Sin embargo, si no sigues el acuerdo establecido en tus condiciones de servicio, podrías enfrentart» · citados: —
- **P08** (Para un consumidor que no está en el régimen de protección del bono social y no paga, ¿qué preaviso mínimo hay que darle antes de cortarle la luz en su vivienda habitual?) → «Para un consumidor que no está en el régimen de protección del bono social y no paga, debe dar un preaviso mínimo de un mes antes de cortarle la luz en su vivienda habitual.» · citados: —
- **P09** (¿Cuánto vale en 2026 el peaje de las redes por cada kW de potencia en horas punta para una casa con tarifa 2.0TD?) → «En 2026, el peaje de las redes por cada kW de potencia en horas punta para una casa con tarifa 2.0TD será de aproximadamente 0,003283 €/kW hora.» · citados: BOE-PEAJES-2026#0022
- **P13** (Una vez que me conceden el bono social, ¿durante cuánto tiempo se aplica?) → «El bono social se aplica durante dos años, salvo que con anterioridad se produzca la pérdida de alguna de las condiciones que dan derecho a su percepción.» · citados: BOE-BONOSOCIAL#0041
- **P14** (Mi casa del pueblo lleva años sin contrato de luz. ¿Durante cuánto tiempo se conservan los derechos para no tener que volver a pagarlos al dar de alta otra vez la luz?) → «Según el documento [F1], los derechos para no tener que volver a pagar la luz después de dar de alta otra vez la luz pueden durar hasta 4 meses desde la recepción del requerimiento fehaciente de pago. Por lo tanto, si ya» · citados: BOE-BONOSOCIAL#0106
- **P17** (Con autoconsumo con excedentes, ¿hasta qué potencia está la instalación exenta de pedir permisos de acceso y conexión?) → «La instalación de producción de potencia igual o inferior a 15 kW que se ubique en suelo urbano con las dotaciones y servicios requeridos por la legislación urbanística estará exenta de solicitar permisos de acceso y con» · citados: IDAE-COLECTIVO#0066
- **P18** (¿Cuántos días tengo para desistir del contrato de luz con Endesa después de firmarlo?) → «Para desistir del contrato de luz con Endesa, tienes un plazo de 14 días naturales desde la celebración del contrato.» · citados: END-CCGG#0055