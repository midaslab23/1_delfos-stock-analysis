"""
Gráficas de Delfos en Altair (ya viene con Streamlit).

Cada función recibe datos ya calculados y regresa una gráfica. Cada indicador
y cada estrategia conserva siempre su color; lo que hay que mirar primero
lleva brillo.
"""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from ui.diseno import ESTRATEGIAS, TEXTO, TEXTO_2

LINEA, GRIS, CERO = "#30374B", "#5E6886", "#FF5C6E"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

# clave: (nombre, color de la pastilla, columnas con su color)
LINEAS = {
    "s21": ("Promedio 21", "#FFE04A", {"SMA_21": "#FFE04A"}),
    "s55": ("Promedio 55", "#B48CFF", {"SMA_55": "#B48CFF"}),
    "s200": ("Promedio 200", "#2FD6C3", {"SMA_200": "#2FD6C3"}),
    "nube": ("Nube Ichimoku", "linear-gradient(90deg, #5BE38A 50%, #FF5C6E 50%)",
             {"ICH_Senkou_A": "#5BE38A", "ICH_Senkou_B": "#FF5C6E"}),
    "tenkan": ("Tenkan", "#C6F542", {"ICH_Tenkan": "#C6F542"}),
    "kijun": ("Kijun", "#FF9F8A", {"ICH_Kijun": "#FF9F8A"}),
}
# clave: (nombre, color, {columna: (rótulo, color)}, líneas de referencia, formato)
PANELES = {
    "macd": ("MACD", "#5CB8FF", {"MACD": ("MACD", "#5CB8FF"), "MACD_signal": ("Señal", "#FFE04A")}, [0], ".2f"),
    "rsi": ("RSI", "#FFE04A", {"RSI": ("RSI", "#FFE04A")}, [30, 70], ".0f"),
    "adx": ("ADX", "#5BE38A", {"ADX": ("ADX", "#5BE38A")}, [25], ".0f"),
    "estocastico": ("Estocástico", "#FF6AD5",
                    {"STOCH_k": ("%K", "#5BE38A"), "STOCH_d": ("%D", "#FF6AD5")}, [20, 80], ".0f"),
    "cci": ("CCI", "#B48CFF", {"CCI": ("CCI", "#B48CFF")}, [-100, 100], ".0f"),
    "volumen": ("Volumen", "#7FA8D9", {"Volume": ("Volumen", "#7FA8D9")}, [], ".3s"),
    "obv": ("OBV", "#D9DEEA", {"OBV": ("OBV", "#D9DEEA")}, [], ".3s"),
}


def fecha(f, anio: bool = True) -> str:
    """7 feb 2026, sin depender del idioma del servidor."""
    return f"{f.day} {MESES[f.month - 1]}" + (f" {f.year}" if anio else "")


# ── Piezas comunes ───────────────────────────────────────────────────────────
def _terminar(g: alt.TopLevelMixin):
    return (
        g.configure(background="transparent", padding={"left": 0, "right": 4, "top": 6, "bottom": 4})
        .configure_view(stroke=None)
        .configure_axis(gridColor=LINEA, gridOpacity=0.7, domain=False, ticks=False, labelColor=TEXTO_2,
                        titleColor=TEXTO_2, labelFontSize=13, titleFontSize=13, titleFontWeight=400, labelPadding=8)
        # Mismo ancho de etiquetas en todos los paneles, para que los días queden alineados.
        .configure_axisY(orient="right", minExtent=52, maxExtent=52, labelLimit=0)
        .configure_axisX(grid=False)
    )


def _neon(base: alt.Chart, tono: str, ancho: float = 3.5) -> list[alt.Chart]:
    """Línea con halo: tres trazos anchos y tenues debajo del principal."""
    return [base.mark_line(color=tono, strokeWidth=w, opacity=o, strokeJoin="round", tooltip=None)
            for w, o in ((18, 0.07), (11, 0.13), (6, 0.25))] + [
        base.mark_line(color=tono, strokeWidth=ancho, strokeJoin="round")]


def _eje_dias(fechas: pd.DatetimeIndex, etiquetas: bool = True) -> alt.X:
    """Eje por posición: no deja huecos en fines de semana ni días festivos."""
    n = len(fechas)
    marcas = sorted({round(i * (n - 1) / 4) for i in range(5)})
    largo = (fechas[-1] - fechas[0]).days > 400
    textos = {i: f"{MESES[fechas[i].month - 1]} {fechas[i].year}" if largo else fecha(fechas[i], False) for i in marcas}
    expr = " : ".join(f"datum.value == {i} ? '{t}'" for i, t in textos.items()) + " : ''"
    return alt.X("i:Q", title=None, scale=alt.Scale(domain=[-0.8, n - 0.2], nice=False),
                 axis=alt.Axis(values=marcas, labelExpr=expr, labelFlush=16, labels=etiquetas))


def _regla(i: int) -> alt.Chart:
    return alt.Chart(pd.DataFrame({"i": [i]})).mark_rule(color=TEXTO, opacity=0.7, strokeWidth=1).encode(x="i:Q")


def _filas(tabla: pd.DataFrame) -> pd.DataFrame:
    df = tabla.reset_index(names="fecha_")
    return df.assign(i=np.arange(len(df)), Fecha=[fecha(f) for f in df["fecha_"]]).drop(columns="fecha_")


# ── 1. Precio e indicadores ──────────────────────────────────────────────────
def precio(ind: pd.DataFrame, lineas: list[str], dia: int):
    """Velas con las líneas encendidas y la nube de Ichimoku."""
    df = _filas(ind)
    n = len(df)
    x = _eje_dias(ind.index)
    y = alt.Scale(zero=False, nice=True)
    base = alt.Chart(df).encode(x=x)
    capas = []
    if "nube" in lineas:
        a, b = df["ICH_Senkou_A"], df["ICH_Senkou_B"]
        nube = alt.Chart(df.assign(alto=np.maximum(a, b), bajo=np.minimum(a, b)).dropna(subset=["alto"])).encode(x=x)
        capas += [
            nube.mark_area(color="#5BE38A", opacity=0.17).encode(
                y=alt.Y("alto:Q", scale=y, title=None), y2="ICH_Senkou_B:Q"),
            nube.mark_area(color="#FF5C6E", opacity=0.19).encode(
                y=alt.Y("bajo:Q", scale=y, title=None), y2="ICH_Senkou_B:Q"),
        ]
    ancho = max(1.5, min(14, 640 / n * 0.62))
    velas = [alt.Tooltip("Fecha:N"), *(alt.Tooltip(f"{c}:Q", title=t, format=",.2f") for c, t in (
        ("Open", "Abrió"), ("High", "Máximo"), ("Low", "Mínimo"), ("Close", "Cerró")))]
    capas += [
        base.mark_rule(color=TEXTO_2, strokeWidth=1).encode(y=alt.Y("Low:Q", scale=y, title=None), y2="High:Q"),
        base.mark_bar(size=ancho).encode(
            y=alt.Y("Open:Q", scale=y, title=None), y2="Close:Q",
            color=alt.condition("datum.Close >= datum.Open", alt.value(TEXTO), alt.value("#3FA0FF"))),
    ]
    for clave in lineas:
        for col, tono in LINEAS[clave][2].items():
            if df[col].notna().any():
                capas.append(base.mark_line(color=tono, strokeWidth=2, strokeJoin="round").encode(
                    y=alt.Y(f"{col}:Q", scale=y, title=None)))
    # Franja invisible: el detalle del día aparece sin tener que atinarle a la vela.
    capas += [_regla(dia), base.mark_rule(opacity=0, strokeWidth=max(6, 640 / n)).encode(tooltip=velas)]
    return _terminar(alt.layer(*capas).properties(height=340))


def panel(ind: pd.DataFrame, clave: str, dia: int):
    """Un indicador debajo del precio, con sus niveles de referencia."""
    _, _, series, niveles, formato = PANELES[clave]
    df = _filas(ind)
    x = _eje_dias(ind.index, etiquetas=False)
    dominio = [0, 100] if clave in ("rsi", "adx", "estocastico") else None
    y = alt.Scale(domain=dominio) if dominio else alt.Scale(zero=clave in ("macd", "volumen"), nice=True)
    base = alt.Chart(df).encode(x=x)
    eje = alt.Axis(tickCount=2, grid=False, format=".2~s" if clave in ("volumen", "obv") else ",.4~g",
                   **({"values": niveles} if dominio else {}))
    capas = [alt.Chart(pd.DataFrame({"v": [v]})).mark_rule(color=GRIS, strokeDash=[4, 5], strokeWidth=1).encode(
        y=alt.Y("v:Q", scale=y, axis=eje, title=None)) for v in niveles]
    ancho = max(1.2, min(12, 640 / len(df) * 0.6))
    if clave == "macd":
        capas.append(base.mark_bar(size=ancho, opacity=0.6).encode(
            y=alt.Y("MACD_diff:Q", scale=y, axis=eje, title=None),
            color=alt.condition("datum.MACD_diff >= 0", alt.value("#5BE38A"), alt.value("#FF5C6E"))))
    for col, (_, tono) in series.items():
        marca = base.mark_bar(size=ancho, color=tono, opacity=0.8) if clave == "volumen" else \
            base.mark_line(color=tono, strokeWidth=2, strokeJoin="round")
        capas.append(marca.encode(y=alt.Y(f"{col}:Q", scale=y, axis=eje, title=None)))
    detalle = [alt.Tooltip("Fecha:N"), *(alt.Tooltip(f"{c}:Q", title=t, format=formato) for c, (t, _) in series.items())]
    capas += [_regla(dia), base.mark_rule(opacity=0, strokeWidth=max(6, 640 / len(df))).encode(tooltip=detalle)]
    return _terminar(alt.layer(*capas).properties(height=96))


# ── 2. Estrategias en la prueba ──────────────────────────────────────────────
def estrategias(curvas: pd.DataFrame, ganadora: str, elegida: str, indice: str | None):
    """Rendimiento acumulado de cada estrategia; la ganadora brilla.

    La línea roja marca 0%: arriba se gana, abajo se pierde.
    """
    df = _filas(curvas)
    base = alt.Chart(df).encode(x=_eje_dias(curvas.index))
    eje = alt.Axis(tickCount=6, labelExpr="datum.value ? format(datum.value, '+.0%') : '0%'")
    y = lambda c: alt.Y(f"{c}:Q", title=None, axis=eje, scale=alt.Scale(nice=True))
    capas = [alt.Chart(pd.DataFrame({"v": [0]})).mark_rule(
        color=CERO, opacity=0.75, strokeWidth=1.2, strokeDash=[7, 5]).encode(y=alt.Y("v:Q", axis=eje, title=None))]
    if indice:
        capas.append(base.mark_line(color=TEXTO, strokeWidth=2, strokeDash=[7, 6]).encode(y=y("Benchmark")))
    # Dos estrategias pueden dar la misma mezcla: la de abajo va más gruesa para que ambas se vean.
    for c in ESTRATEGIAS:
        if c != ganadora:
            grueso = 4 if c == elegida else 4.5 if c == "Equal" else 2
            capas.append(base.mark_line(color=ESTRATEGIAS[c][1], strokeWidth=grueso, strokeJoin="round").encode(y=y(c)))
    capas += _neon(base.encode(y=y(ganadora)), ESTRATEGIAS[ganadora][1], 4.5)
    detalle = [alt.Tooltip("Fecha:N"), *(alt.Tooltip(f"{c}:Q", title=ESTRATEGIAS[c][0], format="+.1%") for c in ESTRATEGIAS)]
    if indice:
        detalle.append(alt.Tooltip("Benchmark:Q", title=indice, format="+.1%"))
    capas.append(base.mark_rule(opacity=0, strokeWidth=max(6, 640 / len(df))).encode(tooltip=detalle))
    return _terminar(alt.layer(*capas).properties(height=390))


def frontera(nube: pd.DataFrame, puntos: pd.DataFrame, ganadora: str):
    """Mezclas al azar (gris) y las cinco estrategias, por riesgo y rendimiento."""
    x = alt.X("vol:Q", title="Volatilidad anual", axis=alt.Axis(format=".0%", tickCount=5), scale=alt.Scale(zero=False, nice=True))
    y = alt.Y("ret:Q", title=None, axis=alt.Axis(format="+.0%", tickCount=5), scale=alt.Scale(zero=False, nice=True))
    fondo = alt.Chart(nube[["vol", "ret"]]).mark_circle(color=GRIS, size=16, opacity=0.6).encode(x=x, y=y)
    puntos = puntos.assign(nombre=[ESTRATEGIAS[c][0] for c in puntos.index], tono=[ESTRATEGIAS[c][1] for c in puntos.index],
                           tam=[420 if c == "Equal" else 190 for c in puntos.index])
    halo = alt.Chart(puntos.loc[[ganadora]]).mark_circle(size=1100, opacity=0.28, color=ESTRATEGIAS[ganadora][1]).encode(x=x, y=y)
    marcas = alt.Chart(puntos).mark_circle(opacity=1, stroke="#181C29", strokeWidth=2).encode(
        x=x, y=y, color=alt.Color("tono:N", scale=None), size=alt.Size("tam:Q", scale=None),
        order=alt.Order("tam:Q", sort="descending"),
        tooltip=[alt.Tooltip("nombre:N", title="Estrategia"), alt.Tooltip("ret:Q", title="Rendimiento anual", format="+.1%"),
                 alt.Tooltip("vol:Q", title="Volatilidad anual", format=".1%")])
    return _terminar(alt.layer(fondo, halo, marcas).properties(height=330))
