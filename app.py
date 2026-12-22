"""
Delfos · Análisis técnico y prueba de portafolios
Ejecutar: streamlit run app.py
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from src import viz
from src.datos import INTERVALOS, download_ticker, preparar, required_min_rows, safe_download_prices
from src.indicadores import calcular_indicadores, leer_senal
from src.portafolio import (TRADING_DAYS, Prueba, compute_metrics, montecarlo_frontier, probar_estrategias,
                            rendimiento_indice)
from ui import diseno as ui
from ui import portada

st.set_page_config(page_title="Delfos | Análisis y portafolios", page_icon="assets/iconos/velas.svg", layout="wide")

HOY = date.today()
ACCIONES = ["NVDA", "AAPL", "AMZN", "DIS", "KO", "WMT"]
SUGERIDAS = ACCIONES + ["NVDA.MX", "META.MX", "GM.MX"]
PERIODICIDAD = {"Daily": "Diaria", "Weekly": "Semanal", "Monthly": "Mensual"}
UNIDADES = {"Daily": "días", "Weekly": "semanas", "Monthly": "meses"}
VISTAS = {"3 meses": 3, "6 meses": 6, "Todo": None}
PLAZOS = {"3 meses": 90, "6 meses": 180, "Mis fechas": None}
INDICES = {"^GSPC": "S&P 500", "^MXX": "IPC (México)"}
EJEMPLO = Path(__file__).parent / "data" / "ejemplo_portada.csv"

INICIAL = {
    "acciones": ACCIONES,
    # Análisis técnico
    "t_accion": ACCIONES[0], "t_vista": "6 meses", "t_desde": HOY - pd.DateOffset(years=1), "t_hasta": HOY,
    "t_periodicidad": "Daily", "t_lineas": ["s21", "s55", "nube"], "t_paneles": ["macd", "rsi"],
    # Portafolio
    "p_plazo": "3 meses", "p_inicio": HOY - timedelta(days=365 * 2), "p_corte": HOY - timedelta(days=90),
    "p_fin": HOY, "p_tasa": 9.0, "p_indice": "^GSPC", "p_estrategia": None,
}


def iniciar_estado() -> None:
    """Valores iniciales. Reasignarlos evita que Streamlit los borre al cambiar de página."""
    for clave, valor in INICIAL.items():
        if isinstance(valor, pd.Timestamp):
            valor = valor.date()
        st.session_state[clave] = st.session_state.get(clave, valor)


def grafica(g) -> None:
    st.altair_chart(g, width="stretch")


# ── Acciones: la misma lista en toda la app ──────────────────────────────────
def _limpiar_acciones() -> None:
    partes = [p.strip().upper() for a in st.session_state.acciones for p in a.split(",")]
    st.session_state.acciones = list(dict.fromkeys(p for p in partes if p))


def elegir_acciones() -> None:
    st.multiselect(
        "Acciones", options=list(dict.fromkeys(SUGERIDAS + st.session_state.acciones)), key="acciones",
        accept_new_options=True, on_change=_limpiar_acciones, placeholder="Escribe un símbolo y presiona Enter",
        help="Usa los símbolos de Yahoo Finance. Las de la bolsa mexicana terminan en .MX, por ejemplo WALMEX.MX.")


# ── Datos listos para mostrar ────────────────────────────────────────────────
def analizar(ticker: str, desde: date, hasta: date, periodicidad: str) -> tuple[pd.DataFrame, pd.Series] | str:
    """Indicadores y cierres de una acción, o el motivo por el que no se pudo."""
    df = download_ticker(ticker, start=f"{desde:%Y-%m-%d}", end=f"{hasta:%Y-%m-%d}", interval=INTERVALOS[periodicidad])
    if df.empty or "Close" not in df.columns:
        return (f"Yahoo Finance no devolvió precios de {ticker}. Revisa que el símbolo exista "
                "o vuelve a intentar en unos minutos.")
    df = df.sort_index()
    cierre = df["Close"].squeeze(axis=1) if isinstance(df["Close"], pd.DataFrame) else df["Close"]
    df, cierre = df[cierre.notna()], cierre.dropna()
    # El mínimo se ajusta al periodo pedido: un rango corto no exige un año completo.
    minimo = required_min_rows(min(1.0, (hasta - desde).days / 365), periodicidad)
    if len(df) < minimo:
        return (f"Hay {len(df)} {UNIDADES[periodicidad]} con precio de {ticker} y se necesitan al menos {minimo}. "
                "Amplía las fechas en Parámetros avanzados.")
    dft = preparar(df)
    if len(dft) < 3:
        return f"Los precios de {ticker} vienen incompletos en este periodo."
    return calcular_indicadores(dft), cierre


def ultimos_meses(datos, meses: int | None):
    """Recorta solo lo que se ve; los indicadores ya se calcularon con todo el periodo."""
    return datos if meses is None else datos.loc[datos.index >= datos.index[-1] - pd.DateOffset(months=meses)]


@st.cache_data(show_spinner=False)
def _frontera(estimacion: pd.DataFrame) -> pd.DataFrame:
    return montecarlo_frontier(estimacion, n_sim=1500)[["ret", "vol"]]


# ════════════════════════════════════════════════════════════════════════════
#  INICIO
# ════════════════════════════════════════════════════════════════════════════
@st.cache_data(ttl=60 * 60, show_spinner=False)
def _datos_portada(cierres: pd.DataFrame, corte: date, fin: date, tasa: float) -> dict:
    return portada.armar(cierres, probar_estrategias(cierres, corte, fin, tasa))


def inicio() -> None:
    st.html('<h1 class="d-lema"><span>Mira lo que hizo el mercado.</span> <span>Prueba lo que harías tú.</span></h1>')
    dias, tasa = PLAZOS["3 meses"], INICIAL["p_tasa"] / 100
    with st.spinner("Consultando precios…"):
        cierres = safe_download_prices(ACCIONES, f"{INICIAL['p_inicio']:%Y-%m-%d}", f"{HOY:%Y-%m-%d}")
    aviso = ""
    try:
        if len(cierres.columns) < len(ACCIONES):
            raise ValueError("faltan acciones")
        datos = _datos_portada(cierres[ACCIONES], HOY - timedelta(days=dias), HOY, tasa)
    except ValueError:
        # Sin Yahoo la portada sigue viva, con precios reales guardados y su fecha a la vista.
        ejemplo = pd.read_csv(EJEMPLO, index_col="date", parse_dates=True)
        fin = ejemplo.index[-1].date()
        datos = _datos_portada(ejemplo, fin - timedelta(days=dias), fin, tasa)
        aviso = ("Yahoo Finance no respondió: la animación usa precios reales guardados, de febrero de 2016 "
                 "a febrero de 2018 (conjunto S&P 500 de plotly/datasets).")
    portada.mostrar(datos, dias)
    if aviso:
        ui.nota(aviso)

    texto, botones = st.columns([1.5, 1], gap="large", vertical_alignment="center")
    with texto:
        ui.nota("Delfos no adivina: elige tu portafolio con el pasado y lo pone a prueba con fechas que no vio. "
                "Así sabes si la estrategia aguanta antes de meter dinero.")
    with botones, st.container(horizontal=True):
        if st.button("Probar un portafolio", type="primary"):
            st.switch_page(PAGINAS["portafolio"])
        if st.button("Leer una acción"):
            st.switch_page(PAGINAS["tecnico"])

    with st.container(key="tarjeta_acciones"):
        ui.titulo("velas", "Tus acciones, últimos seis meses")
        filas, faltan = [], []
        with st.spinner("Calculando señales…"):
            for t in st.session_state.acciones:
                r = analizar(t, INICIAL["t_desde"].date(), HOY, "Daily")
                if isinstance(r, str):
                    faltan.append(t)
                    continue
                cierre = ultimos_meses(r[1], 6)
                filas.append({"ticker": t, "senal": leer_senal(r[0]).etiqueta, "ultimo": float(cierre.iloc[-1]),
                              "cambio": float(cierre.iloc[-1] / cierre.iloc[0] - 1), "cierres": cierre.tolist()})
        if filas:
            ui.tabla_acciones(filas)
        if faltan:
            ui.nota("Sin datos suficientes por ahora: " + ", ".join(faltan) + ".")
        if not st.session_state.acciones:
            ui.nota("Agrega acciones en los Parámetros avanzados de Análisis técnico o Portafolio.")


# ════════════════════════════════════════════════════════════════════════════
#  ANÁLISIS TÉCNICO
# ════════════════════════════════════════════════════════════════════════════
def _ver_todo() -> None:
    st.session_state.t_vista = "Todo"


def tecnico() -> None:
    estado = st.session_state
    opciones = estado.acciones
    if opciones and estado.t_accion not in opciones:
        estado.t_accion = opciones[0]
    st.title(f"¿Qué dice {ui.nombre(estado.t_accion)}?" if opciones else "Elige una acción")
    if opciones:
        st.pills("Acción", opciones, key="t_accion", required=True, format_func=ui.nombre, label_visibility="collapsed")

    with st.expander("Parámetros avanzados", icon=":material/tune:"):
        elegir_acciones()
        a, b, c = st.columns(3)
        a.date_input("Desde", key="t_desde", max_value=HOY, format="DD/MM/YYYY", on_change=_ver_todo)
        b.date_input("Hasta", key="t_hasta", max_value=HOY, format="DD/MM/YYYY", on_change=_ver_todo)
        c.selectbox("Periodicidad", list(PERIODICIDAD), key="t_periodicidad", format_func=PERIODICIDAD.get,
                    on_change=_ver_todo)
        ui.nota("Los indicadores se calculan con todo el periodo que pongas aquí. "
                "Los botones de 3 y 6 meses solo acercan la gráfica.")

    if not opciones:
        st.info("Agrega al menos una acción en Parámetros avanzados.")
        return
    if estado.t_desde >= estado.t_hasta:
        st.error("La fecha «Desde» debe ser anterior a «Hasta».")
        return
    with st.spinner("Consultando precios…"):
        resultado = analizar(estado.t_accion, estado.t_desde, estado.t_hasta, estado.t_periodicidad)
    if isinstance(resultado, str):
        st.warning(resultado)
        return
    ind, cierre = resultado

    izq, der = st.columns([1, 2.35], gap="medium")
    with izq, st.container(key="tarjeta_senal"):
        s = leer_senal(ind, UNIDADES[estado.t_periodicidad])
        ui.senal(f"Señal al {viz.fecha(ind.index[-1])}", s.etiqueta, s.confianza, s.adx, s.razones)
    with der, st.container(key="tarjeta_precio"):
        _grafica_precio(estado.t_accion, ind, cierre)


@st.fragment
def _grafica_precio(ticker: str, ind: pd.DataFrame, cierre: pd.Series) -> None:
    estado = st.session_state
    arriba = st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center")
    cabeza = arriba.container(width="content")
    arriba.pills("Periodo", list(VISTAS), key="t_vista", required=True, label_visibility="collapsed", width="content")
    ver = ultimos_meses(ind, VISTAS[estado.t_vista])

    ui.colorear_pastillas("serie_lineas", [c for _, c, _ in viz.LINEAS.values()])
    with st.container(key="serie_lineas"):
        st.pills("Líneas sobre el precio", list(viz.LINEAS), key="t_lineas", selection_mode="multi",
                 format_func=lambda k: viz.LINEAS[k][0], label_visibility="collapsed")
    lienzo = st.container()

    dias = list(range(len(ver)))
    dia = st.select_slider(
        "Mueve el día", dias, value=dias[-1], format_func=lambda i: viz.fecha(ver.index[i]),
        key=f"dia_{ticker}_{ver.index[0]:%Y%m%d}_{ver.index[-1]:%Y%m%d}_{len(ver)}") if len(dias) > 1 else 0
    fila = ver.iloc[dia]
    with cabeza:
        ui.cifra(f"Cierre del {viz.fecha(ver.index[dia])}", ui.precio(float(cierre.loc[ver.index[dia]]), ticker))
    with lienzo:
        ui.nota(f"Abrió en {fila['Open']:,.2f}, máximo {fila['High']:,.2f}, mínimo {fila['Low']:,.2f}.")
        grafica(viz.precio(ver, estado.t_lineas, dia))
        for clave in (k for k in viz.PANELES if k in estado.t_paneles):
            series, formato = viz.PANELES[clave][2], viz.PANELES[clave][4]
            if not all(c in ver.columns and ver[c].notna().any() for c in series):
                ui.nota(f"{viz.PANELES[clave][0]}: no hay datos suficientes en este periodo.")
                continue
            ui.leyenda([(n, "–" if pd.isna(fila[c]) else _compacto(fila[c], formato), tono) for c, (n, tono) in series.items()])
            grafica(viz.panel(ver, clave, dia))

    ui.colorear_pastillas("serie_paneles", [p[1] for p in viz.PANELES.values()])
    with st.container(key="serie_paneles"):
        st.pills("Indicadores debajo del precio", list(viz.PANELES), key="t_paneles", selection_mode="multi",
                 format_func=lambda k: viz.PANELES[k][0])
    with st.expander("Ver los datos"):
        ui.datos([(ui.precio(float(cierre.iloc[-1]), ticker), "Último cierre"),
                  (ui.precio(float(cierre.mean()), ticker), "Media del periodo"),
                  (f"{float(cierre.std()):,.2f}", "Desviación estándar")])
        st.dataframe(ind.sort_index(ascending=False), height=320)


def _compacto(v: float, formato: str) -> str:
    """Millones y miles legibles para volumen y OBV; lo demás con sus decimales."""
    if not formato.endswith("s"):
        return format(v, formato)
    for corte, sufijo in ((1e9, " mil M"), (1e6, " M"), (1e3, " mil")):
        if abs(v) >= corte:
            return f"{v / corte:,.1f}{sufijo}"
    return f"{v:,.0f}"


# ════════════════════════════════════════════════════════════════════════════
#  PORTAFOLIO
# ════════════════════════════════════════════════════════════════════════════
def _aplicar_plazo() -> None:
    dias = PLAZOS[st.session_state.p_plazo]
    if dias:
        st.session_state.update(p_inicio=INICIAL["p_inicio"], p_corte=HOY - timedelta(days=dias), p_fin=HOY)


def _mis_fechas() -> None:
    st.session_state.p_plazo = "Mis fechas"


def portafolio() -> None:
    estado = st.session_state
    st.title("Elige una estrategia y ponla a prueba")
    st.pills("¿Cuánto dura la prueba?", list(PLAZOS), key="p_plazo", required=True, on_change=_aplicar_plazo)
    with st.expander("Parámetros avanzados", icon=":material/tune:", expanded=estado.p_plazo == "Mis fechas"):
        elegir_acciones()
        a, b, c = st.columns(3)
        a.date_input("Aprender desde", key="p_inicio", max_value=HOY, format="DD/MM/YYYY", on_change=_mis_fechas)
        b.date_input("Aprender hasta", key="p_corte", max_value=HOY, format="DD/MM/YYYY", on_change=_mis_fechas,
                     help="Los pesos se eligen con el último año antes de esta fecha. La prueba empieza al día siguiente.")
        c.date_input("Probar hasta", key="p_fin", max_value=HOY, format="DD/MM/YYYY", on_change=_mis_fechas)
        a.number_input("Tasa libre de riesgo anual (%)", key="p_tasa", min_value=0.0, max_value=100.0, step=0.1)
        b.text_input("Índice para comparar", key="p_indice", help="Por ejemplo ^GSPC (S&P 500) o ^MXX (IPC).")

    if not estado.acciones:
        st.info("Agrega al menos una acción en Parámetros avanzados.")
        return
    if not estado.p_inicio < estado.p_corte < estado.p_fin:
        st.error("Las fechas deben ir en orden: aprender desde, aprender hasta y probar hasta.")
        return
    if (estado.p_fin - estado.p_corte).days < 20:
        st.warning("La prueba dura menos de 20 días: es muy poco para sacar conclusiones.")

    tasa = estado.p_tasa / 100
    with st.spinner("Consultando precios y optimizando…"):
        cierres = safe_download_prices(estado.acciones, f"{estado.p_inicio:%Y-%m-%d}", f"{estado.p_fin:%Y-%m-%d}")
        if cierres.empty:
            st.error("Yahoo Finance no devolvió precios. Revisa los símbolos o vuelve a intentar en unos minutos.")
            return
        cierres = cierres[[t for t in estado.acciones if t in cierres.columns]]
        try:
            prueba = _probar(cierres, estado.p_corte, estado.p_fin, tasa)
        except ValueError as e:
            st.error(str(e))
            return
    faltan = [t for t in estado.acciones if t not in prueba.prueba.columns]
    if faltan:
        st.warning("Quedaron fuera por falta de precios: " + ", ".join(faltan))

    indice = estado.p_indice.strip().upper()
    ref = rendimiento_indice(safe_download_prices(
        [indice], f"{prueba.prueba.index[0]:%Y-%m-%d}", f"{prueba.prueba.index[-1] + pd.Timedelta(days=1):%Y-%m-%d}"),
        prueba.prueba.index) if indice else None
    if indice and ref is None:
        st.warning(f"No se pudieron descargar los precios del índice {indice}.")
    _resultados(prueba, ref, INDICES.get(indice, indice), tasa)


@st.cache_data(ttl=60 * 60, show_spinner=False)
def _probar(cierres: pd.DataFrame, corte: date, fin: date, tasa: float) -> Prueba:
    return probar_estrategias(cierres, corte, fin, tasa)


def _resultados(prueba: Prueba, ref: np.ndarray | None, nombre_indice: str, tasa: float) -> None:
    metricas = prueba.metricas(tasa)
    if ref is not None:
        metricas.loc["Benchmark"] = compute_metrics(ref, rf_annual=tasa)
    total = metricas["total_return"]
    ganadora = total.loc[list(ui.ESTRATEGIAS)].idxmax()
    elegida = st.session_state.p_estrategia or ganadora

    ui.colorear_pastillas("serie_estrategia", [c for _, c, _ in ui.ESTRATEGIAS.values()])
    with st.container(key="serie_estrategia"):
        nueva = st.pills("Estrategia", list(ui.ESTRATEGIAS), default=elegida, required=True, label_visibility="collapsed",
                         format_func=lambda k: f"{ui.ESTRATEGIAS[k][0]} **{ui.pct(total[k])}**")
    if nueva != elegida:
        st.session_state.p_estrategia = nueva
        st.rerun()

    nombre, tono, explica = ui.ESTRATEGIAS[elegida]
    m, pesos = metricas.loc[elegida], prueba.pesos[elegida]
    dias = (prueba.prueba.index[-1] - pd.Timestamp(st.session_state.p_corte)).days
    with st.container(key="tarjeta_prueba"):
        izq, der = st.columns([1, 2.5], gap="large")
        with izq:
            ui.cifra(f"{nombre}, en {dias} días de prueba", ui.pct(m["total_return"]), tono, explica)
            ui.datos([(ui.pct(-m["max_drawdown"]), "Peor caída"), (ui.pct(m["ann_vol"], False), "Volatilidad anual")])
            ui.pesos(pesos)
        with der:
            curvas = pd.DataFrame({k: np.cumprod(1 + r) - 1 for k, r in prueba.rendimientos.items()}, index=prueba.prueba.index)
            if ref is not None:
                curvas["Benchmark"] = np.cumprod(1 + ref) - 1
            grafica(viz.estrategias(curvas, ganadora, elegida, nombre_indice if ref is not None else None))
            texto = [f"La de más neón, {ui.ESTRATEGIAS[ganadora][0]}, es la que mejor salió en la prueba. "
                     "La línea roja es 0%: arriba se gana, abajo se pierde."]
            if ref is not None:
                texto.append(f"La punteada blanca es {nombre_indice} ({ui.pct(total['Benchmark'])}).")
            iguales = [ui.ESTRATEGIAS[k][0] for k, w in prueba.pesos.items()
                       if k != "Equal" and np.allclose(w, prueba.pesos["Equal"], atol=5e-4)]
            if iguales and len(pesos) > 1:
                texto.append(f"{' y '.join(iguales)} llegó a la misma mezcla que Partes iguales, por eso sus líneas van juntas.")
            ui.nota(" ".join(texto))

    izq, der = st.columns(2, gap="medium")
    with izq, st.container(key="tarjeta_tabla"):
        ui.titulo("estrategias", "Las cinco, lado a lado")
        series = {k: v[:2] for k, v in ui.ESTRATEGIAS.items()} | {"Benchmark": (nombre_indice, ui.TEXTO)}
        ui.tabla_estrategias([
            (*series[k], [ui.pct(f["total_return"]), ui.pct(-f["max_drawdown"]), ui.pct(f["ann_vol"], False)], k == elegida)
            for k, f in metricas.reindex([k for k in series if k in metricas.index]).iterrows()])
    with der, st.container(key="tarjeta_riesgo"):
        ui.titulo("riesgo", "Riesgo contra rendimiento")
        ui.nota("Cada punto gris es una mezcla posible, medida en el año con el que se eligieron los pesos.")
        mu, cov = prueba.estimacion.mean().values, prueba.estimacion.cov().values
        puntos = pd.DataFrame({k: {"ret": np.dot(mu, w) * TRADING_DAYS, "vol": np.sqrt(w.values @ cov @ w.values * TRADING_DAYS)}
                               for k, w in prueba.pesos.items()}).T
        grafica(viz.frontera(_frontera(prueba.estimacion), puntos, ganadora))

    with st.expander("Ver todas las métricas y los pesos"):
        columnas = {"total_return": "Resultado", "ann_return": "Rendimiento anual (promedio)",
                    "ann_return_geom": "Rendimiento anual (compuesto)", "ann_vol": "Volatilidad anual",
                    "max_drawdown": "Peor caída", "sharpe": "Sharpe", "sortino": "Sortino"}
        nombres = {k: v[0] for k, v in series.items()}
        tabla = metricas[list(columnas)].astype(float).rename(index=nombres, columns=columnas)
        st.dataframe(tabla.style.format("{:.2%}").format("{:.3f}", subset=["Sharpe", "Sortino"]))
        ui.nota("Métricas de la prueba, con fechas que el optimizador no vio. Con pruebas cortas, los valores anuales exageran.")
        pesos_df = pd.DataFrame(prueba.pesos)
        st.dataframe(pesos_df.rename(columns=nombres).style.format("{:.2%}"))
        st.download_button("Descargar pesos (CSV)", pesos_df.reset_index(names="Ticker").to_csv(index=False),
                           file_name="optimized_weights_summary.csv", mime="text/csv", icon=":material/download:")


# ════════════════════════════════════════════════════════════════════════════
PAGINAS = {
    "inicio": st.Page(inicio, title="Inicio", icon=":material/home:", default=True),
    "tecnico": st.Page(tecnico, title="Análisis técnico", icon=":material/candlestick_chart:", url_path="analisis"),
    "portafolio": st.Page(portafolio, title="Portafolio", icon=":material/account_balance:", url_path="portafolio"),
}


def main() -> None:
    ui.cargar_estilo()
    iniciar_estado()
    pagina = st.navigation(list(PAGINAS.values()), position="top")
    with st.container(key="menu_movil", horizontal=True, gap="xxsmall"):
        for p in PAGINAS.values():
            st.page_link(p, icon=None, width="content")
    pagina.run()
    ui.pie()


if __name__ == "__main__":
    main()
