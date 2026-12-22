"""Portada animada: seis acciones entran al templo y sale la mezcla.

Aquí solo se arma el dibujo; los rendimientos y los pesos llegan calculados.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.portafolio import Prueba
from ui.diseno import ESTRATEGIAS, color, nombre

_ASSETS = Path(__file__).resolve().parents[1] / "assets"
ESTRATEGIA = "Sortino"


def _trazo(puntos) -> str:
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in puntos)


def armar(cierres: pd.DataFrame, prueba: Prueba) -> dict:
    """Trazos en un lienzo de 1000 x 1000: el pasado a la izquierda, la prueba a la derecha."""
    ini = max(cierres.index.get_loc(prueba.estimacion.index[0]) - 1, 0)
    pasado = cierres.iloc[ini: cierres.index.get_loc(prueba.estimacion.index[-1]) + 1]
    pasado = pasado[[c for c in cierres.columns if c in prueba.pesos[ESTRATEGIA].index]].bfill()
    cambio = pasado / pasado.iloc[0] - 1
    fino = pd.concat([cambio.iloc[:-1:4], cambio.iloc[[-1]]])
    lo, hi = float(fino.min().min()), float(fino.max().max())
    y = lambda v: 900 - (v - lo) / ((hi - lo) or 1) * 800
    pesos = prueba.pesos[ESTRATEGIA]
    acciones = []
    for t in pasado.columns:
        puntos = [(i / (len(fino) - 1) * 400, y(v)) for i, v in enumerate(fino[t])]
        x1, y1 = puntos[-1]
        acciones.append({
            "nombre": nombre(t), "color": color(t), "cambio": float(cambio[t].iloc[-1]), "peso": float(pesos[t]),
            "lleno": float(pesos[t] / pesos.max()), "trazo": _trazo(puntos) + f" C{x1 + 45:.0f} {y1:.1f} 440 600 500 600",
        })
    curva = [0.0, *((1 + pd.Series(prueba.rendimientos[ESTRATEGIA])).cumprod() - 1)]
    escala = min(430 / max(max(curva), 1e-6), 300 / max(-min(curva), 1e-6))
    mezcla = "M500 600 L" + _trazo((600 + i / (len(curva) - 1) * 400, 600 - v * escala)
                                   for i, v in enumerate(curva))[1:]
    return {"acciones": acciones, "mezcla": mezcla, "total": curva[-1], "cero": y(0.0),
            "estrategia": ESTRATEGIAS[ESTRATEGIA][0]}


def mostrar(datos: dict, dias: int) -> None:
    """Monta la animación. Se puede pausar y respeta «reducir movimiento»."""
    componente = st.components.v2.component(
        "delfos_portada", html='<div class="portada"></div>',
        css=(_ASSETS / "portada.css").read_text(encoding="utf-8"),
        js=(_ASSETS / "portada.js").read_text(encoding="utf-8"))
    componente(data={**datos, "dias": dias}, key="portada")
