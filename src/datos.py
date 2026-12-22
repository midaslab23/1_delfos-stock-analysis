"""Descarga y limpieza de precios (Yahoo Finance)."""
from __future__ import annotations

import pandas as pd
import streamlit as st
import yfinance as yf

MIN_ROWS_ABSOLUTE = 30  # mínimo absoluto de filas para ejecutar cálculos
PERIODS_PER_YEAR = {"Daily": 252, "Weekly": 52, "Monthly": 12}
INTERVALOS = {"Daily": "1d", "Weekly": "1wk", "Monthly": "1mo"}


class SinDatos(Exception):
    """Yahoo no devolvió precios. Se lanza para que un fallo no quede en caché."""


@st.cache_data(ttl=60 * 60, show_spinner=False)
def _ticker(ticker: str, start: str, end: str, interval: str) -> pd.DataFrame:
    df = yf.download(ticker, start=start, end=end, progress=False, interval=interval, auto_adjust=False)
    if df is None or df.empty:
        raise SinDatos(ticker)
    df.index = pd.to_datetime(df.index)
    return df


def download_ticker(ticker: str, start: str, end: str, interval: str = "1d") -> pd.DataFrame:
    """Precios OHLCV de un ticker; vacío si Yahoo no responde. `interval`: 1d, 1wk o 1mo."""
    try:
        return _ticker(ticker, start, end, interval)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=60 * 60, show_spinner=False)
def _cierres(tickers: tuple[str, ...], start: str, end: str) -> pd.DataFrame:
    df = yf.download(list(tickers), start=start, end=end, interval="1d", auto_adjust=True, progress=False)["Close"]
    if isinstance(df, pd.Series):
        df = df.to_frame()
    df = df.dropna(axis=1, how="all")
    if df.empty:
        raise SinDatos(", ".join(tickers))
    return df


def safe_download_prices(tickers, start: str, end: str) -> pd.DataFrame:
    """Cierres ajustados de varios tickers, una columna por ticker; vacío si Yahoo no responde."""
    try:
        return _cierres(tuple(tickers), start, end).ffill()
    except Exception:
        return pd.DataFrame()


def required_min_rows(years: float, periodicity: str) -> int:
    """Al menos 60% de los periodos esperados en esos años, y nunca menos del mínimo absoluto."""
    expected = int(years * PERIODS_PER_YEAR.get(periodicity, 252))
    return max(MIN_ROWS_ABSOLUTE, int(0.6 * expected))


def ensure_ohlcv_columns(df):
    df = df.copy()
    try:
        df.index = pd.to_datetime(df.index)
    except Exception:
        pass

    # Flatten MultiIndex si aplica
    if isinstance(df.columns, pd.MultiIndex):
        try:
            last = df.columns.get_level_values(-1)
            last_names = [str(x) for x in last]
            if any('close' in x.lower() or 'open' in x.lower() for x in last_names):
                df.columns = last_names
            else:
                df.columns = ['_'.join([str(c) for c in col if c is not None and str(c) != '']) for col in df.columns]
        except Exception:
            df.columns = ['_'.join([str(c) for c in col if c is not None and str(c) != '']) for col in df.columns]

    # Forzar strings
    df.columns = [str(c) for c in df.columns]

    # El cierre ajustado por dividendos no se mezcla con apertura, máximo y mínimo sin
    # ajustar: la vela quedaría deforme. Solo se usa si no viene el cierre normal.
    ajustados = [c for c in df.columns if 'adj' in c.lower()]
    if any('close' in c.lower() for c in df.columns if c not in ajustados):
        df = df.drop(columns=ajustados)

    # Mapear variantes a Title case
    mapping = {}
    used = set()
    for c in df.columns:
        low = c.lower()
        if 'open' in low and 'Open' not in used:
            mapping[c] = 'Open'; used.add('Open')
        elif 'high' in low and 'High' not in used:
            mapping[c] = 'High'; used.add('High')
        elif 'low' in low and 'Low' not in used:
            mapping[c] = 'Low'; used.add('Low')
        elif 'close' in low and 'Close' not in used:
            mapping[c] = 'Close'; used.add('Close')
        elif 'volume' in low and 'Volume' not in used:
            mapping[c] = 'Volume'; used.add('Volume')

    if mapping:
        df = df.rename(columns=mapping)

    # heurística final: si falta Close y hay una sola columna numérica -> usarla
    if 'Close' not in df.columns:
        numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if len(numeric_cols) == 1:
            df = df.rename(columns={numeric_cols[0]: 'Close'})
        else:
            candidates = [c for c in df.columns if ('price' in c.lower() or 'last' in c.lower())]
            if candidates:
                df = df.rename(columns={candidates[0]: 'Close'})

    return df


def preparar(df: pd.DataFrame) -> pd.DataFrame:
    """OHLCV numérico, ordenado y sin filas incompletas, listo para los indicadores."""
    dft = ensure_ohlcv_columns(df.sort_index())
    if "Close" not in dft.columns:
        return pd.DataFrame()
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col in dft.columns:
            dft[col] = pd.to_numeric(dft[col].astype(object), errors="coerce").astype(float)
    return dft.dropna(subset=[c for c in ["Open", "High", "Low", "Close"] if c in dft.columns])
