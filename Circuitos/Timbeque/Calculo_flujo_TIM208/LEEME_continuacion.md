# Estudio de flujo TIM208 + BESS: estado y cómo continuar

Última actualización: 09/11/2026

## 1. Estado

| Paso | Estado |
|---|---|
| 1. Inventario del modelo | Hecho (informe, sección 1; hoja "Inventario" del Excel) |
| 2. Curva horaria / cuasi-dinámica | **Pendiente:** todavía no hay curva horaria de demanda |
| 3. Escalado de demanda | Hecho. Factor 1.0222 para 7.449 MVA y 0.7481 para 5.418 MVA |
| 4. Modelo del BESS | Hecho. 6 MW / 6.6 MVA, FP = 1, en `Term_TIM208_295` |
| 5. Casos 0A, 0B, 1, 2, 3 y 4 (isla) | Hechos, más la sensibilidad con TIM2-T01 (que se mantiene, por decisión del autor) |
| 6. Verificación de límites | Hecha |
| 7. Entregables | Excel, informe y 2 PNG en `..\Resultados_PowerFactory\` |
| Validación contra PowerFactory | **Aprobada** (informe, sección 6): corrientes ±0.5 A y tensiones ±0.0006 p.u. en todos los elementos |

## 2. Por qué el cálculo se hizo fuera de PowerFactory

- La licencia de PowerFactory 2026 SP1 instalada **no incluye "Scripting y Automatización"**. No corren ni los scripts de Python internos (ComPython) ni el control externo por API, y por eso el servidor de automatización de PowerFactory tampoco puede conectarse. En el registro aparece "La función 'Escritos y Automatización' no está incluida en la licencia".
- Solución usada: se exportó el proyecto "TIM208 an" a DGS (`..\TIM208_an.dgs`) con la definición `DGS Export Definitions 7` (importada en la carpeta del usuario Curso) y se resolvió con un flujo trifásico desbalanceado por fase (`red.py`), con los mismos ajustes del caso de estudio:
  - método CA desbalanceado ABC;
  - cargas de potencia constante ("Considerar cargas dependientes de la tensión" desactivado);
  - sin escalamiento de alimentador.
- El caso base se validó contra la exportación de datos flexibles de PowerFactory (`..\Validacion_lineas_PF.xlsx` y `..\Validacion_barras_PF.xlsx`).
- No se creó la copia "TIM208_BESS_v1" en PowerFactory, también por la licencia. El .pfd y los proyectos de PowerFactory no se modificaron.

## 3. Hallazgos del modelo para tener en cuenta en el monográfico

1. **No tiene transformador.** La red externa (1.00 p.u.) está en la barra de 12.47 kV. Por eso el BESS no cambia tensiones ni corrientes del alimentador.
2. **Interruptor abierto en `Line_TIM208_444`.** Deja desenergizadas 270 barras y 6.28 MW de carga. La parte energizada, a escala 1, ya pide 7.28 MVA, cerca de los 7.449 MVA medidos.
3. **Circuito muy desbalanceado.** A demanda máxima la salida lleva A 376 A, B 227 A y C 432 A. La fase C concentra las barras bajo ANSI A y B.
4. **29 tramos sobre el 100 %.** Los cinco tramos de 4 AWG ×3+N del troncal (`Line_TIM208_198`, `199`, `206`, `212` y `213`) están al 318 %. Hay que revisar si es un error de tipo en el modelo.
5. **Columna "Cargabilidad" de PowerFactory.** En tramos trifásicos solo considera la fase A. Para la peor fase hay que usar "Máx. cargabilidad".
6. **Isla:** el límite es la potencia por fase (2.2 MVA en la fase C). El máximo sostenible es 5.29 MVA (factor 0.7311).

## 4. Archivos de esta carpeta

| Archivo | Función |
|---|---|
| `dgs.py` | Lee el archivo DGS (ASCII) de PowerFactory |
| `red.py` | Arma la red radial trifásica a partir del DGS y resuelve el flujo desbalanceado por fase |
| `estudio.py` | Escala la demanda y corre los casos 0A–4b y la sensibilidad con TIM2-T01. Escribe `resultados.json` |
| `entregables.py` | Genera el Excel y los PNG en `..\Resultados_PowerFactory\` a partir de `resultados.json` |
| `valida.py` | Compara el caso base contra los Excel de validación exportados de PowerFactory |
| `resultados.json` | Resultados completos de todos los casos |

### Cómo volver a correr

Con Anaconda (`C:\Users\Curso\anaconda3\python.exe`), desde esta carpeta:

```
python estudio.py
python entregables.py
python valida.py
```

- El informe `Informe_PowerFactory_TIM208_v1.md` **no** se regenera solo. Si cambian los resultados, hay que actualizar a mano sus tablas.
- Si se cambia el modelo en PowerFactory, hay que volver a exportar el DGS (Archivo → Exportar → Formato DGS; V7.00, archivo DGS, UTF-8; Grupos de variables = `DGS Export Definitions 7`; "Todos los elementos del proyecto activo") con el mismo nombre `TIM208_an.dgs`, y luego repetir la validación exportando los datos flexibles de líneas y terminales después de un flujo desbalanceado.

## 5. Pendientes y cómo continuar

1. **Curva horaria (Paso 2).** Cuando se tenga el perfil de demanda del TIM208, sea medición horaria del SCADA o de la facturación, o un perfil típico, hay dos caminos:
   - **Fuera de PowerFactory (recomendado con esta licencia):** preparar un CSV con columnas `hora, S_MVA` (o P y Q). Para cada hora se usa `find_scale(S)` de `estudio.py` y se corre `R.solve(factor)`, con el BESS según el despacho previsto (carga en horas de baja y descarga en punta). Así se obtiene, hora por hora, tensión mínima, corriente de salida y potencia de la red externa.
   - **Dentro de PowerFactory (interfaz gráfica):** crear una característica de tiempo (ChaTime o ChaVec) con el perfil, asignarla al factor de escala de las cargas o del alimentador, y correr la simulación cuasi-dinámica desde el menú de cálculo. Eso no requiere el módulo de scripting.
2. **Transformador TIM2-T01 en el modelo.** Si se quiere evaluar su carga real, hay que agregarlo en PowerFactory con los datos de placa (40/50 MVA, 138 ±13×1 % / 12.5 kV, YNyn0(d), Z = 11.38 % base 40 MVA, OLTC de 27 posiciones) junto con los demás circuitos de la subestación.
3. **Revisar los tramos de 4 AWG y 6 AWG del troncal** con Edeeste o en campo antes de concluir que hay sobrecarga real.
4. **Confirmar el interruptor abierto de `Line_TIM208_444`.** Hay que verificar si esa carga está transferida a otro circuito.
5. **Si el BESS operara a FP distinto de 1 (soporte de reactiva),** eso sí cambiaría las tensiones en la sensibilidad con TIM2-T01. Se puede probar cambiando `Sinj` en `estudio.py`.
