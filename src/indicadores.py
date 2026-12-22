"""Indicadores técnicos y señal por reglas simples."""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import MACD, ADXIndicator, CCIIndicator, SMAIndicator
from ta.volume import OnBalanceVolumeIndicator

SMA_CORTA, SMA_MEDIA, SMA_LARGA = 21, 55, 200


def calcular_indicadores(dft: pd.DataFrame) -> pd.DataFrame:
    """Agrega los indicadores a una tabla OHLCV ya preparada (ver datos.preparar)."""
    close_series = dft["Close"]

    # Calcular indicadores usando close_series
    df_ind = dft.copy()
    df_ind[f"SMA_{SMA_CORTA}"] = SMAIndicator(close_series, window=SMA_CORTA).sma_indicator()
    df_ind[f"SMA_{SMA_MEDIA}"]   = SMAIndicator(close_series, window=SMA_MEDIA).sma_indicator()
    df_ind[f"SMA_{SMA_LARGA}"]  = SMAIndicator(close_series, window=SMA_LARGA).sma_indicator()

    macd = MACD(close_series, window_slow=26, window_fast=12, window_sign=9)
    df_ind["MACD"] = macd.macd()
    df_ind["MACD_signal"] = macd.macd_signal()
    df_ind["MACD_diff"] = macd.macd_diff()

    df_ind["RSI"] = RSIIndicator(close_series, window=14).rsi()

    # ------------------ Añadir Ichimoku, ADX y Stochastic ------------------
    # Asegurarnos de series necesarias
    high = dft['High']
    low = dft['Low']
    vol = dft['Volume'] if 'Volume' in dft.columns else None

    # Parámetros Ichimoku / otros
    tenkan_window, kijun_window, senkou_b_window, senkou_shift = 9, 26, 52, 26
    stoch_window, stoch_smooth = 14, 3
    cci_window = 20
    adx_window = 14

    # Calcular Ichimoku
    tenkan = (high.rolling(window=tenkan_window).max() + low.rolling(window=tenkan_window).min()) / 2
    kijun  = (high.rolling(window=kijun_window).max() + low.rolling(window=kijun_window).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(senkou_shift)
    senkou_b = ((high.rolling(window=senkou_b_window).max() + low.rolling(window=senkou_b_window).min()) / 2).shift(senkou_shift)
    chikou = close_series.shift(-(senkou_shift))

    df_ind["ICH_Tenkan"] = tenkan
    df_ind["ICH_Kijun"]  = kijun
    df_ind["ICH_Senkou_A"] = senkou_a
    df_ind["ICH_Senkou_B"] = senkou_b
    df_ind["ICH_Chikou"] = chikou

    # Stochastic
    stoch = StochasticOscillator(high=high, low=low, close=close_series,
                                window=stoch_window, smooth_window=stoch_smooth)
    df_ind["STOCH_k"] = stoch.stoch()
    df_ind["STOCH_d"] = stoch.stoch_signal()

    # CCI, ADX, OBV
    df_ind["CCI"] = CCIIndicator(high=high, low=low, close=close_series, window=cci_window).cci()
    df_ind["ADX"] = ADXIndicator(high=high, low=low, close=close_series, window=adx_window).adx()
    if vol is not None:
        df_ind["OBV"] = OnBalanceVolumeIndicator(close=close_series, volume=vol).on_balance_volume()
    return df_ind


def generate_simple_signals(df_ind, close_series, sma_short, sma_med, sma_long):
    """
    Devuelve (signal_label, confidence_text, bullets_list)
    signal_label: 'buy'|'sell'|'neutral'
    confidence_text: 'Alta / Media / Baja' (heurística)
    bullets_list: lista de strings con explicaciones cortas
    """
    bulls = 0
    bears = 0
    notes = []

    # último precio
    try:
        price = float(close_series.iloc[-1])
    except Exception:
        return "neutral", "Sin datos", ["No hay precio válido para generar señales."]

    # SMA checks
    for name, window in [(f"SMA_{sma_short}", sma_short), (f"SMA_{sma_med}", sma_med), (f"SMA_{sma_long}", sma_long)]:
        series = df_ind.get(name)
        if series is not None and len(series.dropna()) > 0:
            val = float(series.dropna().iloc[-1])
            if price > val:
                bulls += 1
                notes.append(f"Precio por encima de {name} ({window}) — sesgo alcista.")
            else:
                bears += 1
                notes.append(f"Precio por debajo de {name} ({window}) — sesgo bajista.")

    # Ichimoku (Tenkan/Kijun/Senkou)
    ten = df_ind.get("ICH_Tenkan")
    kij = df_ind.get("ICH_Kijun")
    sa  = df_ind.get("ICH_Senkou_A")
    sb  = df_ind.get("ICH_Senkou_B")
    if ten is not None and kij is not None:
        tval = float(ten.dropna().iloc[-1]) if len(ten.dropna())>0 else None
        kval = float(kij.dropna().iloc[-1]) if len(kij.dropna())>0 else None
        if tval and kval:
            if price > max(tval, kval):
                bulls += 1
                notes.append("Precio por encima de Tenkan/Kijun — momentum alcista.")
            elif price < min(tval, kval):
                bears += 1
                notes.append("Precio por debajo de Tenkan/Kijun — momentum bajista.")
            else:
                notes.append("Precio entre Tenkan y Kijun — posible consolidación.")

    # Kumo (Senkou A/B): nube alcista si A > B
    if sa is not None and sb is not None and len(sa.dropna())>0 and len(sb.dropna())>0:
        a = float(sa.dropna().iloc[-1])
        b = float(sb.dropna().iloc[-1])
        if a > b and price > a:
            bulls += 1
            notes.append("En / sobre nube (SenkouA > SenkouB) — tendencia alcista respaldada por Kumo.")
        elif a < b and price < b:
            bears += 1
            notes.append("Por debajo de la nube (SenkouA < SenkouB) — tendencia bajista.")
        else:
            notes.append("Nube neutra o precio dentro de la nube — señal débil.")

    # MACD (momentum)
    macd = df_ind.get("MACD")
    macd_sig = df_ind.get("MACD_signal")
    if macd is not None and macd_sig is not None and len(macd.dropna())>1 and len(macd_sig.dropna())>1:
        m = float(macd.dropna().iloc[-1])
        s = float(macd_sig.dropna().iloc[-1])
        if m > s:
            bulls += 1
            notes.append("MACD > señal — momentum alcista.")
        else:
            bears += 1
            notes.append("MACD < señal — momentum bajista.")

    # RSI (sobrecompra/sobreventa)
    rsi = df_ind.get("RSI")
    if rsi is not None and len(rsi.dropna())>0:
        r = float(rsi.dropna().iloc[-1])
        if r < 30:
            bulls += 1
            notes.append(f"RSI {r:.0f} — condición de sobreventa (posible rebote).")
        elif r > 70:
            bears += 1
            notes.append(f"RSI {r:.0f} — condición de sobrecompra (posible corrección).")
        else:
            notes.append(f"RSI {r:.0f} — neutro.")

    # ADX (fuerza de la tendencia)
    adx = df_ind.get("ADX")
    adx_strength = None
    if adx is not None and len(adx.dropna())>0:
        a = float(adx.dropna().iloc[-1])
        adx_strength = a
        if a >= 25:
            notes.append(f"ADX {a:.0f} — tendencia fuerte.")
        else:
            notes.append(f"ADX {a:.0f} — tendencia débil / rango.")

    # Score
    score = bulls - bears
    if score >= 2:
        label = "buy"
        conf = "Alta" if adx_strength and adx_strength >= 25 else "Media"
    elif score <= -2:
        label = "sell"
        conf = "Alta" if adx_strength and adx_strength >= 25 else "Media"
    else:
        label = "neutral"
        conf = "Baja"

    # Resumen breve (3 bullets máximo)
    summary = []
    # Priorizar items sintéticos primero
    if label == "buy":
        summary.append("Sesgo técnico: ALCISTA")
    elif label == "sell":
        summary.append("Sesgo técnico: BAJISTA")
    else:
        summary.append("Sesgo técnico: NEUTRO / Esperar confirmación")

    # añadir 2 líneas explicativas más
    for n in notes[:7]:
        summary.append(n)

    return label, conf, summary


# ── De las notas técnicas a frases cortas ────────────────────────────────────
@dataclass
class Senal:
    """La señal lista para mostrarse. `razones`: (dirección, frase), con 1, 0 o -1."""
    etiqueta: str            # 'buy' | 'sell' | 'neutral'
    confianza: str
    adx: float | None
    razones: list[tuple[int, str]]


def _frase(nota: str, unidad: str) -> str | None:
    sma = re.match(r"Precio por (encima|debajo) de SMA_(\d+)", nota)
    if sma:
        return f"{'Arriba' if sma[1] == 'encima' else 'Abajo'} de su promedio de {sma[2]} {unidad}"
    rsi = re.match(r"RSI (-?\d+) — (condición de )?(\w+)", nota)
    if rsi:
        return f"RSI en {rsi[1]}, " + {"neutro": "zona neutra"}.get(rsi[3], rsi[3])
    for inicio, frase in (
        ("Precio por encima de Tenkan", "Arriba de Tenkan y Kijun"),
        ("Precio por debajo de Tenkan", "Abajo de Tenkan y Kijun"),
        ("Precio entre Tenkan", "Entre Tenkan y Kijun"),
        ("En / sobre nube", "Sobre la nube de Ichimoku"),
        ("Por debajo de la nube", "Bajo la nube de Ichimoku"),
        ("Nube neutra", "Nube de Ichimoku sin señal clara"),
        ("MACD >", "MACD arriba de su señal"),
        ("MACD <", "MACD abajo de su señal"),
    ):
        if nota.startswith(inicio):
            return frase
    return None


def _direccion(nota: str) -> int:
    if "alcista" in nota or "sobreventa" in nota:
        return 1
    return -1 if "bajista" in nota or "sobrecompra" in nota else 0


def leer_senal(df_ind: pd.DataFrame, unidad: str = "días") -> Senal:
    """Aplica las reglas y traduce sus notas; no cambia ninguna regla."""
    etiqueta, confianza, notas = generate_simple_signals(
        df_ind, df_ind["Close"], SMA_CORTA, SMA_MEDIA, SMA_LARGA)
    adx = df_ind["ADX"].dropna()
    razones = [(_direccion(n), _frase(n, unidad)) for n in notas]
    return Senal(etiqueta, confianza, float(adx.iloc[-1]) if len(adx) else None,
                 [(d, f) for d, f in razones if f])
