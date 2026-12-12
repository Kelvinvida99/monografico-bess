# monografico-bess

**Evaluación técnico-económica del almacenamiento de energía con baterías para reducir la potencia de punta y la energía no servida por déficit de generación en el SENI: caso de estudio del circuito de distribución TIM208**

Trabajo final del curso equivalente a tesis de grado *Optimización de redes de distribución mediante sistemas de almacenamiento de energía en baterías BESS*, Escuela de Ingeniería Electromecánica, Facultad de Ingeniería y Arquitectura, Universidad Autónoma de Santo Domingo (UASD), 2026.

- **Sustentantes:** Ana Elisa Silverio Villa, Willy Angel Infante Mena y Kelvin Joel Vidal Encarnación.
- **Asesor:** Dr. Máximo Alberto Domínguez Garabitos.

## Resumen

El estudio dimensiona y evalúa un sistema de almacenamiento con baterías (BESS) conectado al circuito TIM208 de la subestación Timbeque II (Edeeste, 12.47 kV). Combina el registro de interrupciones y la medición horaria de la cabecera del circuito (octubre de 2025 a octubre de 2026), el costo marginal horario del Organismo Coordinador del SENI, el flujo de potencia trifásico desbalanceado del alimentador y un modelo de mínimo costo total anualizado.

Resultados principales:

- Los seis eventos de déficit de generación se concentran en la ventana de punta (prueba exacta de Fisher, p = 2.4 × 10⁻⁵).
- El escenario elegido (6 MW, 30 MWh e inversor de 8.3 MVA) reduce la demanda del circuito en la hora de punta. Con la demanda medida antes de los cortes, sostiene el circuito completo solo en dos de los seis eventos, por lo que se propone una isla parcial.
- Al costo de referencia de 2024, su costo total anualizado supera en 26.44 millones de RD$ por año al de la alternativa sin BESS (VPN de −201.09 millones de RD$). El umbral de equilibrio es de unos 253 USD/kWh para un sistema equivalente de 4 horas.

## Contenido

| Carpeta | Qué contiene |
|---|---|
| `Documentos/` | Monográfico final (`Monografico_BESS_TIM208.docx`), anteproyecto, libro de cálculos de respaldo (`Calculos_respaldo_Monografico.xlsx`, con la hoja «Verificación» de las cifras del documento), presentación al asesor y matriz bibliográfica. |
| `Datos_OC/` | Costo marginal horario y ponderado, central marginal y tasa de cambio publicados por el Organismo Coordinador y el Banco Central, con los scripts de descarga y de valoración de los eventos de déficit. |
| `Optimizacion_GAMSPy/` | Modelo lineal y entero mixto de mínimo costo total anualizado con despacho horario (`optimizar_bess_tim208.py`), sus datos de entrada y los resultados de la corrida con HiGHS. |
| `Optimizacion_GAMS/` | Primera versión del modelo en GAMS (VPN por etapas) y sus resultados. |
| `Circuitos/Timbeque/` | Flujo de potencia del alimentador (`Calculo_flujo_TIM208`), verificación en pandapower, isla parcial, resultados del estudio de flujo, sitio de implantación y el script de ajuste a la hora oficial de la medición. |

## Cómo reproducir

- **Optimización:** Python 3.11 con `gamspy`, `pandas` y `openpyxl`. Requiere una licencia de GAMSPy; se ejecuta con `Optimizacion_GAMSPy/ejecutar.bat`. Detalles en `Optimizacion_GAMSPy/LEEME.txt`.
- **Flujo de potencia y verificación:** Python con `pandas`, `numpy` y `pandapower`. Varios scripts usan rutas locales de Windows que hay que ajustar al equipo donde se ejecuten.
- **Datos del OC:** los scripts de `Datos_OC/` descargan la información pública del Organismo Coordinador. Los que usan el servicio extendido piden el usuario y la clave al ejecutarse y no los guardan.

## Datos no incluidos

No se publican los archivos originales entregados por Edeeste (modelo de red del circuito, registro de interrupciones y archivos del medidor) ni los conjuntos de datos no publicados del Ministerio de Energía y Minas. El libro de cálculos y los datos del modelo de optimización solo contienen las series procesadas necesarias para reproducir los resultados. Tampoco se incluyen los artículos y libros consultados, que tienen derechos de autor; están citados en la bibliografía del monográfico.

© 2026 Ana Elisa Silverio Villa, Willy Angel Infante Mena y Kelvin Joel Vidal Encarnación.
