"""Piezas visuales de Delfos. Solo presentación: aquí no se calcula nada.

Todo texto se escapa antes de entrar al HTML, para que un dato nunca se
interprete como código.
"""
from __future__ import annotations

import re
from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
ICONOS = RAIZ / "assets" / "iconos"

TEXTO, TEXTO_2, ALZA, BAJA = "#F6F3EC", "#B4BACB", "#B7F542", "#FF7A8F"

# Cada acción conserva su color en toda la app.
ACCIONES = {
    "NVDA": ("NVIDIA", "#9BF25C"), "AAPL": ("Apple", "#B48CFF"), "AMZN": ("Amazon", "#FFA53D"),
    "DIS": ("Disney", "#FF7AD9"), "KO": ("Coca-Cola", "#FF5C6E"), "WMT": ("Walmart", "#FFE04A"),
    "META": ("Meta", "#4DA8FF"), "GM": ("General Motors", "#2FD6C3"),
}
_OTROS = ["#4DA8FF", "#2FD6C3", "#FF9F8A", "#C6F542", "#E0A0FF", "#7FE8FF"]

ESTRATEGIAS = {
    "Equal": ("Partes iguales", "#2FD6C3", "El mismo peso para cada acción. Es la vara para medir a las demás."),
    "MinVar": ("Menor riesgo", "#FFE04A", "Busca la mezcla que menos se mueve."),
    "MaxSharpe": ("Mejor balance", "#B48CFF", "Busca el mayor rendimiento por cada punto de riesgo (Sharpe)."),
    "Sortino": ("Cuida las bajas", "#4DA8FF", "Solo castiga los días malos; los buenos no cuentan como riesgo (Sortino)."),
    "MaxReturn": ("Mayor rendimiento", "#FF7A5C", "Todo en la acción que más subió antes de la prueba."),
}
SENALES = {"buy": ("Compra", ALZA), "sell": ("Venta", BAJA), "neutral": ("Esperar", TEXTO)}


def nombre(ticker: str) -> str:
    """Nombre conocido de la empresa; si no está en la lista, su ticker."""
    base = ticker.removesuffix(".MX")
    if base not in ACCIONES:
        return ticker
    return ACCIONES[base][0] + (" (México)" if ticker != base else "")


def color(ticker: str) -> str:
    """Color fijo de la acción: el mismo sin importar qué otras se elijan."""
    base = ticker.removesuffix(".MX")
    return ACCIONES[base][1] if base in ACCIONES else _OTROS[sum(map(ord, base)) % len(_OTROS)]


def precio(valor: float, ticker: str) -> str:
    """Precio con su moneda cuando se sabe por el ticker (.MX = pesos)."""
    if ticker.endswith(".MX"):
        return f"${valor:,.2f} MXN"
    return f"{valor:,.2f}" if re.search(r"[.^=]", ticker) else f"${valor:,.2f}"


def pct(valor: float, signo: bool = True) -> str:
    """0.114 -> +11.4%, con signo menos tipográfico."""
    texto = f"{abs(valor) * 100:.1f}"
    if not signo:
        return texto + "%"
    return ("" if texto == "0.0" else "−" if valor < 0 else "+") + texto + "%"


def cargar_estilo() -> None:
    """Aplica assets/style.css y el logo. Llamar una vez, tras set_page_config."""
    st.html(RAIZ / "assets" / "style.css")
    st.logo(str(ICONOS / "logo_delfos.svg"), size="large")


def _imagen(svg: str) -> str:
    # st.html elimina los <svg> en línea; como imagen incrustada sí se conservan.
    return "data:image/svg+xml;base64," + b64encode(svg.encode()).decode("ascii")


def titulo(icono: str, texto: str) -> None:
    """Título de tarjeta con su pictograma neón (nombre del SVG sin extensión)."""
    datos = _imagen((ICONOS / f"{icono}.svg").read_text(encoding="utf-8"))
    st.html(f'<div class="d-titulo"><img src="{datos}" alt="">'
            f'<span role="heading" aria-level="2">{escape(texto)}</span></div>')


def cifra(etiqueta: str, valor: str, tono: str = "#9AD8FF", nota_: str = "") -> None:
    """La cifra principal de la página, con brillo de su color."""
    st.html(f'<div class="d-nota">{escape(etiqueta)}</div>'
            f'<div class="d-cifra" style="color: {tono}; text-shadow: 0 0 28px {tono}80">{escape(valor)}</div>'
            + (f'<div class="d-nota">{escape(nota_)}</div>' if nota_ else ""))


def datos(pares: list[tuple[str, str]]) -> None:
    """Cifras secundarias en fila: (valor, etiqueta)."""
    st.html('<div class="d-datos">' + "".join(
        f"<div><b>{escape(v)}</b><span>{escape(e)}</span></div>" for v, e in pares) + "</div>")


def nota(texto: str) -> None:
    st.html(f'<div class="d-nota">{escape(texto)}</div>')


def colorear_pastillas(clave: str, colores: list[str]) -> None:
    """Pone a cada pastilla de `clave` una raya con el color de su serie, en orden."""
    st.html("<style>" + "".join(
        f'.st-key-{clave} button[data-variant="pills"]:nth-of-type({i})::before {{ background: {c}; }}'
        for i, c in enumerate(colores, 1)) + "</style>")


def leyenda(series: list[tuple[str, str, str]]) -> None:
    """(nombre, valor, color) de cada línea; se acomodan solas en pantallas angostas."""
    st.html('<div class="d-leyenda">' + "".join(
        f'<span><i style="background: {c}"></i>{escape(n)}<b>{escape(v)}</b></span>' for n, v, c in series) + "</div>")


def senal(encabezado: str, etiqueta: str, confianza: str, adx: float | None, razones: list[tuple[int, str]]) -> None:
    """La señal, el marcador de votos a favor y en contra, y las razones."""
    texto, tono = SENALES[etiqueta]
    fuerza = "" if adx is None else " Tendencia fuerte." if adx >= 25 else " Tendencia débil."
    alza, baja = sum(d > 0 for d, _ in razones), sum(d < 0 for d, _ in razones)
    votos = "".join(f'<i class="v{d}"></i>' for d in sorted(d for d, _ in razones))
    lista = "".join(
        f'<li class="v{d}"><b aria-hidden="true">{ {1: "↑", 0: "–", -1: "↓"}[d] }</b>{escape(f)}</li>' for d, f in razones)
    st.html(
        f'<div class="d-nota">{escape(encabezado)}</div>'
        f'<div class="d-senal" style="color: {tono}">{texto}</div>'
        f'<div class="d-nota">Confianza {escape(confianza.lower())}.{fuerza}</div>'
        f'<div class="d-votos">{votos}</div>'
        f'<div class="d-conteo"><span class="baja">{baja} a la baja</span><span class="alza">{alza} al alza</span></div>'
        f'<ul class="d-razones">{lista}</ul>'
        '<div class="d-nota chica">Son reglas simples sobre precios pasados. Úsalas como punto de partida, '
        "no como asesoría financiera.</div>")


def pesos(serie) -> None:
    """Barra por acción con cuánto pesa en la mezcla."""
    st.html('<div class="d-pesos">' + "".join(
        f'<div><span>{escape(nombre(t))}</span><b>{pct(p, signo=False)}</b>'
        f'<p><i style="width: {p * 100:.1f}%; background: {color(t)}"></i></p></div>'
        for t, p in serie.items()) + "</div>")


def _chispa(valores: list[float], tono: str) -> str:
    lo, hi = min(valores), max(valores)
    rango = (hi - lo) or 1
    puntos = " ".join(f"{i / max(len(valores) - 1, 1) * 280 + 5:.1f},{35 - (v - lo) / rango * 30:.1f}"
                      for i, v in enumerate(valores))
    return _imagen('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 290 40" width="290" height="40" preserveAspectRatio="none" fill="none">'
                   f'<polyline points="{puntos}" stroke="{tono}" stroke-width="2.4" stroke-linejoin="round"/></svg>')


def tabla_acciones(filas: list[dict]) -> None:
    """Acción, señal, último precio, cambio y su trazo."""
    cuerpo = ""
    for f in filas:
        texto, tono = SENALES[f["senal"]]
        t = f["ticker"]
        cuerpo += (
            f'<tr><th scope="row"><i style="background: {color(t)}"></i>{escape(nombre(t))}'
            + (f" <span>{escape(t)}</span>" if nombre(t) != t else "")
            + f'</th><td style="color: {tono}; font-weight: 600">{texto}</td><td>{escape(precio(f["ultimo"], t))}</td>'
            f'<td>{pct(f["cambio"])}</td><td><img src="{_chispa(f["cierres"], color(t))}" alt=""></td></tr>')
    st.html('<div class="d-tabla"><table><thead><tr><th>Acción</th><th>Señal</th><th>Último</th><th>Cambio</th>'
            f"<th>Precio de cierre</th></tr></thead><tbody>{cuerpo}</tbody></table></div>")


def tabla_estrategias(filas: list[tuple[str, str, list[str], bool]]) -> None:
    """(nombre, color, valores, destacada) de cada estrategia y del índice."""
    cuerpo = "".join(
        f'<tr class="{"elegida" if d else ""}"><th scope="row"><i class="raya" style="background: {c}"></i>{escape(n)}</th>'
        + "".join(f"<td>{escape(v)}</td>" for v in vals) + "</tr>" for n, c, vals, d in filas)
    st.html('<div class="d-tabla corta"><table><thead><tr><th>Estrategia</th><th>Resultado</th><th>Peor caída</th>'
            f"<th>Volatilidad</th></tr></thead><tbody>{cuerpo}</tbody></table></div>")


def pie(fuente: str = "") -> None:
    """Fuente, crédito y aviso, al final de todas las páginas."""
    st.html(
        f'<div class="d-pie">{escape(fuente)} Precios de <a href="https://finance.yahoo.com" target="_blank" '
        'rel="noopener">Yahoo Finance</a>. No es asesoría financiera: el pasado no garantiza el futuro.<br>'
        'Elaborado por Diego Eduardo Enríquez Hernández · <a href="https://www.linkedin.com/in/diegoeduardoenriquezhernandez/" '
        'target="_blank" rel="noopener">LinkedIn</a> · Economics · ML/Data Science · Finance</div>')
