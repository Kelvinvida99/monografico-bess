# Estudio de flujo de potencia: BESS en la cabecera del circuito TIM208 (12.47 kV)

**Subestación:** Timbeque II (Edeeste), República Dominicana
**Modelo:** proyecto PowerFactory "TIM208 an" (archivo `TIM208 an.pfd`), exportado en formato DGS 7.0 (`TIM208_an.dgs`, PowerFactory 2026 SP1, 08/11/2026).
**Archivos de resultados:** `Resultados_flujo_TIM208_v1.xlsx`, `Perfil_tension_troncal_TIM208_casos_0A_1_2.png`, `Perfil_tension_troncal_TIM208_casos_0A_1_2_con_TIM2-T01.png`.

---

## 1. Inventario del modelo (sin modificaciones)

| Elemento | Contenido del modelo |
|---|---|
| Red externa | "External Grid", conectada directamente a la barra de cabecera `Term_TIM208_295` (12.47 kV). Tensión de operación 1.00 p.u. (12.47 kV), ángulo 0°. Sk" máx. = 10 000 MVA (R/X = 0.1); Sk" mín. = 8 000 MVA (R/X = 0.1). |
| Transformador | **No está modelado.** El proyecto no tiene objetos de transformador (ElmTr2/TypTr2). TIM2-T01 no forma parte de la red calculada. |
| Cambiador de tomas | No aplica, porque no hay transformador en el modelo. |
| Alimentador | ElmFeeder "TIM208", que sale de `Term_TIM208_295` por el tramo `Line_TIM208_224`. Escalamiento de carga del alimentador desactivado. |
| Barras | 579 terminales de 12.47 kV (309 energizadas). |
| Cargas | 262 cargas generales (252 monofásicas y 10 trifásicas), entrada por P y cos φ, factor de escala 1. Las 3 cargas tipo (1, 2 y 3 fases) tienen dependencia de tensión de impedancia constante (exponente 2), pero el cálculo del caso de estudio tiene desactivada la opción "Considerar las cargas dependientes de la tensión". |
| Líneas | 578 tramos, todos aéreos (no hay tramos de cable). Longitud total 16.785 km: 6.055 km trifásicos y 10.730 km monofásicos (fase + neutro). 72 tipos de conductor definidos. |
| Elementos de maniobra | 1 419 interruptores de cubículo. **Uno está abierto:** el del tramo `Line_TIM208_444`. |
| Otros | No hay generadores, compensación shunt ni reguladores de tensión. |

**Zona desenergizada.** La red es radial (579 barras y 578 tramos). Con el interruptor abierto de `Line_TIM208_444` quedan sin alimentación 270 barras, 270 tramos (8.43 km) y 141 cargas (6.280 MW). PowerFactory lo reporta al calcular: "Red dividida en 2 áreas aisladas; 1 área no tiene alimentación". Esa zona no participa en ningún caso de este estudio, y el estado del interruptor no se modificó.

**Suma de cargas**

| Conjunto | P (MW) | Q (Mvar) | S (MVA) | FP |
|---|---|---|---|---|
| Todas las cargas del modelo (262) | 13.125 | 3.828 | 13.672 | 0.960 |
| Cargas energizadas (121) | 6.845 | 1.996 | 7.130 | 0.960 |

Con las cargas a escala 1, la cabecera entrega 6.966 MW + j2.127 Mvar (7.283 MVA). Las corrientes por fase son A = 367.4 A, B = 222.0 A y C = 422.2 A, lo que muestra un desbalance marcado: la fase B lleva el 60 % de la corriente de la fase C.

**Troncal.** La barra de tensión mínima (`Term_TIM208_312`, a 2.24 km) está en un ramal y no sobre el troncal graficado. Se toma como troncal el camino trifásico que lleva la mayor corriente desde la cabecera: `Term_TIM208_295` → `Term_TIM208_334`, de 1.565 km.

| Conductor del troncal | Longitud (km) | I nominal (A) |
|---|---|---|
| 900 MCM ×3+N | 0.005 | 779 |
| 465.4 MCM ×3+N | 0.316 | 590 |
| 4/0 AAAC ×3+N | 0.507 | 395 |
| 4 AWG ×3+N | 0.039 | 115 |
| 6 AWG ×3+N | 0.699 | 107 |

El conductor de salida de 465.4 MCM (590 A) es la referencia de cargabilidad del troncal.

**Características de tiempo.** El conjunto de variables usado en la exportación no incluye objetos de característica (ChaTime, ChaVec, ChaProfile, ChaMat, ChaRef). Ninguna carga tiene escala distinta de 1 ni la carpeta "Características" aparece entre las carpetas exportadas, pero eso no basta para afirmar que no existen en la Library del proyecto. Todavía no se dispone de una curva horaria de demanda del circuito, ni medida ni típica, asignada al modelo. Por eso el estudio se limita a los dos estados de demanda (máxima y mínima de referencia). Ver la sección 7.

---

## 2. Supuestos y método

1. **Método de cálculo.** Flujo de carga trifásico desbalanceado (ABC) por fase, con el mismo planteamiento que el caso de estudio del modelo (método "CA desbalanceado, trifásico (ABC)", cargas de potencia constante, sin escalamiento de alimentador). La red es radial y se resuelve con barrido iterativo regresivo-progresivo (corrientes hacia la cabecera, tensiones hacia los extremos), con tolerancia de 1·10⁻⁹ kV. Todos los casos convergieron en 8 a 10 iteraciones. La solución es la misma que la de un método de Newton-Raphson sobre la misma red.
2. **Datos de la red.** Se usaron exactamente los datos del modelo exportado: topología, estado de interruptores, conexión de fases de cada cubículo, longitudes, parámetros R, X, R0 y X0 de cada tipo de línea, y P y Q de cada carga. Las líneas trifásicas usan la matriz de fases obtenida de las secuencias (Zs = (2Z1 + Z0)/3; Zm = (Z0 − Z1)/3). El neutro no se representa como conductor explícito: se supone retorno por neutro sólidamente puesto a tierra. Las cargas monofásicas están conectadas entre fase y neutro, en la fase indicada en su cubículo. Las susceptancias de línea del modelo son nulas.
3. **Tensiones.** Se calculan como tensión fase-neutro de cada fase presente en la barra. Para compararlas con las bandas línea-línea se usa la tensión L-L equivalente (V fase-neutro × √3), y una barra se cuenta como fuera de banda si cualquiera de sus fases lo está. Las barras desenergizadas se excluyen.
4. **Escalado de demanda.** Todas las cargas se multiplican por el mismo factor, hasta que la potencia aparente trifásica que sale de la barra de cabecera hacia el alimentador sea la objetivo. Se mantiene el factor de potencia de cada carga, que es 0.96 en todas. El resultado es FP = 0.956 en la cabecera.
   - Demanda máxima, 7.449 MVA (máximo mensual, agosto 2026): **factor 1.0222**.
   - Demanda mínima de referencia, 5.418 MVA (marzo 2026): **factor 0.7481**.
5. **Modelo del BESS.** Generador estático trifásico balanceado en la barra de cabecera `Term_TIM208_295`, de 6 MW y 6.6 MVA nominales, con factor de potencia unitario (Q = 0). Potencia positiva = descarga y negativa = carga.
6. **Transformador TIM2-T01 (sensibilidad).** El modelo no incluye el transformador. Por eso, además de los casos con el modelo tal como está, se hizo una sensibilidad con TIM2-T01 aguas arriba de la barra de cabecera. Datos de placa usados: ABB 40/50 MVA ONAN/ONAF, 138 ±13×1 % / 12.5 kV, YNyn0(d), Z = 11.38 % en base 40 MVA (toma principal), X = 0.4445 Ω referida a 12.5 kV. La resistencia se despreció porque la placa no da las pérdidas en el cobre. La toma queda fija, con la fuente equivalente ajustada para que el caso 0A dé 1.00 p.u. (secuencia positiva) en la barra de 12.47 kV, y se mantiene igual en los demás casos. Se usó la misma reactancia para todas las secuencias (Z0 = Z1); con la conexión YNyn0 y terciario en delta la Z0 real es menor, lo que puede subestimar un poco el desequilibrio de tensión en la cabecera. La sensibilidad solo incluye la carga del TIM208; el resto de los circuitos de TIM2-T01 no está modelado.
7. **Cargabilidad de TIM2-T01.** Como el transformador no está modelado, el indicador es la potencia aparente que el circuito TIM208, incluido el BESS, le pide al transformador, comparada con 50 MVA (ONAF) y 40 MVA (ONAN). Es el aporte del TIM208, no la carga total del transformador.
8. **Caso 4 (isla).** Se abre la conexión con la red externa y el BESS pasa a ser la referencia de tensión (1.00 p.u.) y de frecuencia. Para que el BESS sostenga el circuito se exige P ≤ 6 MW, S ≤ 6.6 MVA y, como el circuito es desbalanceado, potencia por fase ≤ 2.2 MVA (6.6 MVA / 3, misma corriente máxima por fase del inversor).

---

## 3. Tabla resumen. Modelo tal como está (red externa en la barra de 12.47 kV)

| Indicador | 0A | 0B | 1 | 2 | 3 | 4 (isla, dem. máx.) | 4b (isla, dem. sostenible) |
|---|---|---|---|---|---|---|---|
| Demanda | Máx. | Mín. | Máx. | Máx. | Mín. | Máx. | Máx. sostenible |
| Factor de escala | 1.0222 | 0.7481 | 1.0222 | 1.0222 | 0.7481 | 1.0222 | 0.7311 |
| P BESS (MW) | 0 | 0 | +6.000 | −6.000 | −6.000 | 7.124 | 5.068 |
| S cabecera (MVA) | 7.449 | 5.418 | 7.449 | 7.449 | 5.418 | 7.449 | 5.293 |
| P / Q cabecera (MW / Mvar) | 7.124 / 2.177 | 5.187 / 1.565 | 7.124 / 2.177 | 7.124 / 2.177 | 5.187 / 1.565 | 7.124 / 2.177 | 5.068 / 1.528 |
| Vmin (kV L-L eq. / p.u.) | 11.736 / 0.9411 | 11.941 / 0.9576 | 11.736 / 0.9411 | 11.736 / 0.9411 | 11.941 / 0.9576 | 11.736 / 0.9411 | 11.953 / 0.9586 |
| Barra Vmin | Term_TIM208_312 (C) | Term_TIM208_312 (C) | Term_TIM208_312 (C) | Term_TIM208_312 (C) | Term_TIM208_312 (C) | Term_TIM208_312 (C) | Term_TIM208_312 (C) |
| Vmax (kV / p.u.) | 12.470 / 1.000 | 12.470 / 1.000 | 12.470 / 1.000 | 12.470 / 1.000 | 12.470 / 1.000 | 12.470 / 1.000 | 12.470 / 1.000 |
| Barra Vmax | Term_TIM208_295 | Term_TIM208_295 | Term_TIM208_295 | Term_TIM208_295 | Term_TIM208_295 | Term_TIM208_295 | Term_TIM208_295 |
| Barras fuera Ley 125-01 (11 535–13 405 V) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Barras fuera ANSI A (12 160–13 090 V) | 87 | 60 | 87 | 87 | 60 | 87 | 60 |
| Barras fuera ANSI B (11 850–13 200 V) | 46 | 0 | 46 | 46 | 0 | 46 | 0 |
| I salida A / B / C (A) | 375.6 / 227.0 / 432.0 | 274.3 / 165.4 / 312.9 | ídem 0A | ídem 0A | ídem 0B | ídem 0A | 268.0 / 161.6 / 305.6 |
| Cargabilidad troncal (I máx. / 590 A) | 73.2 % | 53.0 % | 73.2 % | 73.2 % | 53.0 % | 73.2 % | 51.8 % |
| Tramo de mayor cargabilidad | Line_TIM208_212 (4 AWG ×3+N): 318.4 % | Line_TIM208_212: 230.3 % | 318.4 % | 318.4 % | 230.3 % | 318.4 % | 224.9 % |
| Tramos con cargabilidad > 100 % | 29 | 12 | 29 | 29 | 12 | 29 | 12 |
| S TIM2-T01 atribuible al TIM208 (MVA) | 7.449 | 5.418 | 2.450 | 13.303 | 11.296 | 0 | 0 |
| Aporte a TIM2-T01 vs 50 MVA ONAF | 14.9 % | 10.8 % | 4.9 % | 26.6 % | 22.6 % | 0 % | 0 % |
| Aporte a TIM2-T01 vs 40 MVA ONAN | 18.6 % | 13.5 % | 6.1 % | 33.3 % | 28.2 % | 0 % | 0 % |
| Pérdidas del alimentador (kW / kvar) | 126.8 / 136.5 | 66.5 / 71.8 | 126.8 / 136.5 | 126.8 / 136.5 | 66.5 / 71.8 | 126.8 / 136.5 | 63.4 / 68.5 |
| Potencia de la red externa (MW / Mvar) | 7.124 / 2.177 | 5.187 / 1.565 | 1.124 / 2.177 | 13.124 / 2.177 | 11.187 / 1.565 | 0 / 0 | 0 / 0 |

Las corrientes exactas por fase y los demás valores de cada caso están en la hoja "Resumen" del Excel.

## 4. Sensibilidad con TIM2-T01 aguas arriba (toma fija)

| Indicador | 0A | 0B | 1 | 2 | 3 |
|---|---|---|---|---|---|
| V cabecera A / B / C (p.u.) | 0.9994 / 1.0024 / 0.9982 | 1.0015 / 1.0035 / 1.0006 | 0.9997 / 1.0025 / 0.9985 | 0.9989 / 1.0020 / 0.9976 | 1.0010 / 1.0032 / 1.0002 |
| Vmin (p.u.), Term_TIM208_312 fase C | 0.9391 | 0.9582 | 0.9395 | 0.9385 | 0.9577 |
| Barras fuera Ley 125-01 / ANSI A / ANSI B | 0 / 79 / 46 | 0 / 60 / 0 | 0 / 79 / 46 | 0 / 80 / 47 | 0 / 60 / 0 |
| S que el TIM208 pide a TIM2-T01 (MVA) | 7.50 | 5.44 | 2.47 | 13.40 | 11.35 |

Con factor de potencia unitario, el BESS mueve la tensión de la barra de 12.47 kV muy poco: entre +0.03 % y −0.05 % respecto al caso sin BESS. La impedancia de TIM2-T01 es casi puramente inductiva, y una inyección de potencia activa a través de una reactancia cambia sobre todo el ángulo de la tensión, no su magnitud.

---

## 5. Conclusiones técnicas

1. **Tensiones respecto al Reglamento de la Ley 125-01 (±7.5 %).** Ningún caso tiene barras fuera de banda. La tensión mínima, 0.9411 p.u. (11.74 kV L-L eq.) en la fase C de `Term_TIM208_312` a 2.24 km de la cabecera con demanda máxima, está por encima del límite de 11.535 kV.
2. **Tensiones respecto a ANSI C84.1-2020.** Con demanda máxima, 87 barras quedan bajo el Rango A y 46 bajo el Rango B. Con demanda mínima, 60 barras quedan bajo el Rango A y ninguna bajo el Rango B. Las barras afectadas están casi todas en la fase C. Es consecuencia del desbalance de carga del circuito: la fase C lleva un 15 % más de corriente que la A y casi el doble que la B. El BESS no lo corrige, por dos razones: es balanceado y está en la cabecera.
3. **Efecto del BESS en la red de 12.47 kV.** En el modelo tal como está, la red externa fija la tensión de la barra de cabecera, así que el BESS no cambia ninguna tensión ni corriente del alimentador. Los casos 1, 2 y 3 dan los mismos perfiles y cargas que 0A y 0B; solo cambia la potencia que entrega la red externa. Con TIM2-T01 representado (sensibilidad), el efecto en la tensión es menor de 0.1 %. **Tanto la inyección (6 MW) como la carga (−6 MW) del BESS respetan los límites de tensión del Reglamento** en todos los casos, y no agravan el número de barras fuera de las bandas ANSI más allá de una barra (caso 2 con transformador: 80 frente a 79 en el Rango A).
4. **Cargabilidad del troncal.** La corriente de salida máxima (fase C) es 432.0 A con demanda máxima, el 73.2 % de 590 A. Como el BESS está en la misma barra que la red externa, no cambia la corriente que sale hacia el alimentador.
5. **Tramos sobrecargados.** El modelo tiene tramos cortos de conductor pequeño en el camino de mayor corriente. Cinco tramos de 4 AWG ×3+N (`Line_TIM208_198`, `199`, `206`, `212` y `213`, que suman 39 m) llevan hasta 366 A frente a 115 A nominales (318 %), y siete tramos de 6 AWG ×3+N llegan al 126 %. En total, 29 tramos superan el 100 % con demanda máxima y 12 con demanda mínima, independientemente del BESS. Conviene revisar esos tramos, porque pueden ser puentes o derivaciones mal tipificados en el modelo, o una sobrecarga real del circuito.
6. **Transformador TIM2-T01.** Con el BESS cargando a 6 MW y demanda máxima (caso 2, peor caso), el TIM208 le pide a TIM2-T01 13.3 MVA (13.4 MVA con el transformador representado). Eso es el 26.6 % de 50 MVA (ONAF) y el 33.3 % de 40 MVA (ONAN). No se puede verificar la carga total del transformador porque los demás circuitos de la subestación no están modelados.
7. **Operación en isla (caso 4).** El BESS no alcanza a sostener el circuito con demanda máxima: haría falta P = 7.12 MW (más de 6 MW), S = 7.45 MVA (más de 6.6 MVA) y 3.11 MVA en la fase C (más de 2.2 MVA por fase). Factores de escala máximos sostenibles:
   - por potencia activa total (P = 6 MW): factor 0.8635, S = 6.27 MVA;
   - por potencia aparente total (S = 6.6 MVA): factor 0.9081;
   - **por potencia por fase (fase C = 2.2 MVA): factor 0.7311, S = 5.29 MVA. Este es el límite que manda, por el desbalance.**

   Con ese factor, la tensión mínima es 0.9586 p.u. (11.95 kV), sin barras fuera de la Ley 125-01 ni del Rango B, y con 60 barras bajo el Rango A. Además, en isla el BESS tiene que entregar la corriente de secuencia negativa del desbalance, y su capacidad para eso depende del inversor.
8. Los escenarios C (6 MW / 30 MWh) y D (6 MW / 40 MWh) tienen la misma potencia, así que en flujo de potencia son los mismos casos 1 a 4.

---

## 6. Validación contra PowerFactory

El caso base del modelo, sin escalar y sin modificaciones, se comparó elemento por elemento con el flujo de carga desbalanceado ABC de PowerFactory (Newton-Raphson, convergencia en 2 iteraciones). Los resultados de PowerFactory se exportaron desde los datos flexibles de líneas y terminales (`Validacion_lineas_PF.xlsx`, `Validacion_barras_PF.xlsx`), con resolución de 1 A en corriente y de 0.001 p.u. en tensión.

| Variable (escala 1) | Este cálculo | PowerFactory | Diferencia máxima |
|---|---|---|---|
| Barras energizadas | 309 | 309 | 0 |
| I salida (Line_TIM208_224) fase A / B / C | 367.4 / 222.0 / 422.2 A | 367 / 222 / 422 A | 0.4 A |
| Corriente por fase en todos los tramos (1 040 valores) | n/a | n/a | 0.51 A (eficaz 0.21 A) |
| Tensión por fase en todas las barras energizadas (657 valores) | n/a | n/a | 0.0006 p.u. (media −0.000003 p.u.) |
| Tensión mínima | 0.9425 p.u., fase C (Term_TIM208_312) | 0.942 p.u., fase C (Term_TIM208_309) | < 0.001 p.u. (barras contiguas con la misma tensión redondeada) |
| P en la cabecera | 6.966 MW | 7.0 MW (redondeado) | n/a |
| Cargabilidad máxima por tramo (peor fase) | 311.2 % (Line_TIM208_198/199/206/212/213) | 311.2 % ("Máx. cargabilidad") | 0.07 % |
| Tramos con cargabilidad > 100 % | 29 | 29 | 0 |

Todas las diferencias son del orden del redondeo de los valores exportados, así que el cálculo reproduce el flujo de carga de PowerFactory para este modelo.

Nota: la columna "Cargabilidad" de PowerFactory en los tramos trifásicos corresponde a la fase A (por ejemplo, 166.1 % en Line_TIM208_212). La cargabilidad de la peor fase es la columna "Máx. cargabilidad", que es la que se usa en este informe.

---

## 7. Lo que no se pudo hacer

| Punto | Motivo |
|---|---|
| Crear la copia "TIM208_BESS_v1" en PowerFactory y crear los escenarios como variaciones o casos de estudio | La licencia de PowerFactory instalada no incluye el módulo "Scripting y Automatización": no se puede controlar PowerFactory por scripts, ni desde fuera ni dentro de la aplicación. Los cálculos se hicieron fuera de PowerFactory con los datos del modelo exportados en DGS. El archivo `TIM208 an.pfd` y los proyectos de la base de datos no se modificaron. |
| Paso 2 (simulación cuasi-dinámica ComStatsim y curva horaria) | Todavía no hay curva horaria de demanda del TIM208. Queda pendiente para cuando se tenga el perfil (medición SCADA o perfil típico). No se generó `Curva_horaria_modelo_TIM208.csv`. |
| Cargabilidad real de TIM2-T01, posición del cambiador de tomas y tensión de 138 kV | El transformador no está en el modelo. Solo se informa el aporte del TIM208 y una sensibilidad con los datos de placa. |
| Resistencia de TIM2-T01 | La placa no da las pérdidas en el cobre, así que se despreció (Z ≈ jX). |
| Conductor neutro explícito | La exportación no incluye los parámetros del neutro. Se supuso retorno por neutro sólidamente puesto a tierra. |
| Zona aguas abajo de `Line_TIM208_444` | Desenergizada por el interruptor abierto del modelo (270 barras, 6.28 MW). No se estudió. |
