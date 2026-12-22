# Delfos · Análisis técnico y prueba de portafolios

¿Una estrategia de inversión aguanta con fechas que no vio? Delfos elige los pesos de un portafolio con el pasado, los prueba con lo que pasó después y compara el resultado contra un índice.

**[Abrir la app](https://1delfos-stock-analysis-a5haofq5kqftnclvrsuqww.streamlit.app/)**

## Qué hace

- **Portafolio:** compara cinco estrategias: partes iguales, mínima varianza, Sharpe máximo, Sortino máximo y mayor rendimiento.
- **Análisis técnico:** medias móviles, Ichimoku, MACD, RSI, estocástico, CCI, ADX y OBV, con una lectura de compra, venta o neutral y sus razones.
- **Fechas propias:** cada quien elige acciones, periodo, periodicidad, tasa libre de riesgo e índice (S&P 500 o IPC).

## Cómo se prueba una estrategia

1. Los pesos se calculan con el último año de datos hasta una fecha de corte (hasta 252 días hábiles).
2. Se aplican sin cambios a los días posteriores al corte, que no se usaron para elegirlos.
3. Se comparan rendimiento, volatilidad y riesgo de las cinco estrategias.

## Fuentes

- Precios: [Yahoo Finance](https://finance.yahoo.com), consultados al abrir la app con `yfinance`.
- Si Yahoo no responde, la portada usa precios reales guardados, de febrero de 2016 a febrero de 2018, del conjunto S&P 500 de [plotly/datasets](https://github.com/plotly/datasets). La app avisa cuando ocurre.

## Limitaciones

- La prueba no descuenta comisiones, impuestos ni diferencia entre compra y venta.
- Supone que los pesos se mantienen fijos todos los días, lo que implica reajustar el portafolio a diario.
- Un solo periodo de prueba no demuestra que una estrategia vaya a repetirse.
- El análisis técnico usa precios sin ajustar por dividendos, así que el pago de un dividendo se ve como una caída. El portafolio sí usa cierres ajustados.
- Es un proyecto educativo; no es asesoría de inversión.

## Estructura

```
1_delfos-stock-analysis/
├── app.py            # páginas y navegación
├── src/              # datos, indicadores, portafolio y gráficas
├── ui/               # diseño y portada animada
├── assets/           # estilos e iconos
├── data/             # precios guardados para la portada
└── requirements.txt  # versiones fijas
```

## Instalación

```bash
git clone https://github.com/midaslab23/1_delfos-stock-analysis
cd 1_delfos-stock-analysis
python -m venv .venv
.venv\Scripts\activate        # Mac o Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Autor

**Diego Eduardo Enríquez Hernández** · [LinkedIn](https://www.linkedin.com/in/diegoeduardoenriquezhernandez/)
