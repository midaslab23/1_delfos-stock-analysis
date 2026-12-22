"""Optimización de portafolios y prueba con fechas que el optimizador no vio."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

TRADING_DAYS = 252


def compute_metrics(returns_series, rf_annual=0.0):
    arr = np.asarray(returns_series)
    out = {'ann_return': np.nan, 'ann_vol': np.nan, 'sharpe': np.nan, 'sortino': np.nan, 'max_drawdown': np.nan,
           'total_return': np.nan, 'ann_return_geom': np.nan}
    if arr.size == 0:
        return out

    n = len(arr)
    # total acumulado sobre el periodo
    total = np.prod(1 + arr) - 1
    out['total_return'] = total

    # annualizado geométrico (si n>0)
    if n > 0:
        out['ann_return'] = np.mean(arr) * 252  # aproximación
        out['ann_return_geom'] = (1 + total)**(252.0 / n) - 1
    # volatilidad (ann)
    ann_vol = np.std(arr, ddof=0) * math.sqrt(252)
    out['ann_vol'] = ann_vol

    # Sharpe (usando ann_return geométrica o aritmética; usamos geométrica por robustez)
    rf_ann = rf_annual if rf_annual is not None else 0.0
    if ann_vol > 0:
        out['sharpe'] = (out['ann_return_geom'] - rf_ann) / ann_vol
    else:
        out['sharpe'] = np.nan

    # Sortino
    downside = arr[arr < 0]
    if len(downside) > 1:
        dd_std = np.std(downside, ddof=0) * math.sqrt(252)
        out['sortino'] = (out['ann_return_geom'] - rf_ann) / dd_std if dd_std > 0 else np.nan
    else:
        out['sortino'] = np.nan

    # Max drawdown (sobre wealth)
    wealth = np.cumprod(1 + arr) if n>0 else np.array([])
    if wealth.size>0:
        peak = np.maximum.accumulate(wealth)
        drawdowns = (peak - wealth) / peak
        out['max_drawdown'] = drawdowns.max()
    else:
        out['max_drawdown'] = np.nan

    return out


def normalize_weights(s):
    s = s.fillna(0.0).astype(float)
    total = s.sum()
    if total == 0 or np.isnan(total):
        return pd.Series(np.zeros(len(s)), index=s.index)
    return (s / total).fillna(0.0)


def optimize_min_variance(returns_df):
    cov = returns_df.cov().values
    n = cov.shape[0]
    # La varianza diaria (~0.0001) es menor que la tolerancia de SLSQP, que se detenía
    # en los pesos iniciales. Dividir entre la varianza media no cambia el mínimo.
    escala = np.trace(cov) / n
    if escala > 0:
        cov = cov / escala
    def fun(w): return w.dot(cov).dot(w)
    x0 = np.ones(n)/n
    bounds = [(0.0,1.0)] * n
    cons = ({'type':'eq', 'fun': lambda x: np.sum(x) - 1.0},)
    res = minimize(fun, x0, method='SLSQP', bounds=bounds, constraints=cons, options={'maxiter':10000})
    w = np.maximum(res.x, 0)
    if w.sum() > 0:
        w = w / w.sum()
    return pd.Series(w, index=returns_df.columns)


def optimize_max_sharpe(returns_df, rf_daily=0.0):
    n = returns_df.shape[1]
    mu = returns_df.mean().values
    cov = returns_df.cov().values
    def neg_sharpe(w):
        port_ret = np.dot(mu, w)
        port_vol = np.sqrt(w.dot(cov).dot(w))
        if port_vol==0: return 1e9
        # annualize inside outside handled in metrics; for optimization it's fine
        return - (port_ret - rf_daily) / port_vol
    x0 = np.ones(n)/n
    bounds = [(0.0,1.0)]*n
    cons = ({'type':'eq', 'fun': lambda x: np.sum(x)-1.0},)
    res = minimize(neg_sharpe, x0, method='SLSQP', bounds=bounds, constraints=cons, options={'maxiter':1000})
    w = np.maximum(res.x, 0)
    if w.sum()>0: w = w / w.sum()
    return pd.Series(w, index=returns_df.columns)


def optimize_max_return(returns_df):
    # asigna peso 1 al asset con mayor mean return in-sample
    mean_ret = (1 + returns_df).prod() - 1
    best = mean_ret.idxmax()
    s = pd.Series(0.0, index=returns_df.columns); s.loc[best] = 1.0
    return s


def sor_obj(w, data):
    pr = np.dot(data.values, w)
    mean = pr.mean()
    downside = pr[pr < 0]
    if len(downside) > 1:
        dd_std = np.std(downside, ddof=0)
        return - (mean / dd_std)
    else:
        return 1e6


def optimize_custom(objfn, data):
    n = data.shape[1]
    x0 = np.ones(n)/n
    bounds = [(0.0,1.0)]*n
    cons = ({'type':'eq','fun': lambda x: np.sum(x)-1.0},)
    res = minimize(lambda x: objfn(x, data), x0, method='SLSQP', bounds=bounds, constraints=cons, options={'maxiter':1000})
    w = np.maximum(res.x, 0)
    if w.sum()>0: w = w / w.sum()
    return pd.Series(w, index=data.columns)


def backtest_weights_on_returns(weights, returns_oos):
    w = weights.reindex(returns_oos.columns).fillna(0.0)
    if w.sum() <= 0: 
        return np.zeros(len(returns_oos))
    w = w / w.sum()
    port_ret = returns_oos.values.dot(w.values)
    return port_ret


def montecarlo_frontier(returns_df, n_sim=5000):
    mu = returns_df.mean().values
    cov = returns_df.cov().values
    n = len(mu)
    res = []
    for i in range(n_sim):
        w = np.random.random(n)
        w = w / w.sum()
        r = np.dot(mu, w) * 252
        vol = np.sqrt(w.dot(cov).dot(w)) * math.sqrt(252)
        res.append((r, vol, w))
    df = pd.DataFrame([{'ret':r,'vol':v,'w':w} for r,v,w in res])
    return df


@dataclass
class Prueba:
    """Resultado de estimar con el pasado y probar con lo que siguió."""
    estimacion: pd.DataFrame          # rendimientos con los que se eligieron los pesos
    prueba: pd.DataFrame              # rendimientos posteriores, no vistos
    pesos: dict[str, pd.Series]
    rendimientos: dict[str, np.ndarray]
    descartados: list[str]

    def metricas(self, rf_annual: float) -> pd.DataFrame:
        return pd.DataFrame({n: compute_metrics(r, rf_annual=rf_annual) for n, r in self.rendimientos.items()}).T


def probar_estrategias(prices: pd.DataFrame, opt_end, test_end, rf_annual: float) -> Prueba:
    """Elige pesos con el último año hasta `opt_end` y los prueba hasta `test_end`.

    Lanza ValueError con un mensaje legible si los datos no alcanzan.
    """
    returns = prices.pct_change().dropna(how="all")
    if returns.empty:
        raise ValueError("No se pudieron calcular rendimientos con los datos descargados.")
    opt_end = pd.to_datetime(opt_end)
    train = returns.loc[:opt_end]
    if train.empty:
        raise ValueError("No hay precios antes de la fecha en que termina la estimación.")
    oos = returns.loc[returns.index > opt_end].loc[: pd.to_datetime(test_end)]
    if oos.empty:
        raise ValueError("No hay precios después de la fecha en que termina la estimación.")

    train = train.iloc[-TRADING_DAYS:]
    min_obs = int(0.5 * len(train))
    validos = [c for c in train.columns if train[c].dropna().shape[0] >= min_obs]
    if not validos:
        raise ValueError("Ninguna acción tiene suficientes precios en el periodo de estimación.")
    descartados = [c for c in train.columns if c not in validos]
    train, oos = train[validos].copy(), oos[validos].copy()

    pesos = {
        "Equal": pd.Series(1.0 / len(validos), index=validos),
        "MinVar": optimize_min_variance(train),
        "MaxSharpe": optimize_max_sharpe(train, rf_daily=rf_annual / 252),
        "MaxReturn": optimize_max_return(train),
    }
    try:
        pesos["Sortino"] = optimize_custom(sor_obj, train)
    except Exception:
        pesos["Sortino"] = pesos["Equal"]
    pesos = {k: normalize_weights(w).reindex(validos).fillna(0.0) for k, w in pesos.items()}
    return Prueba(train, oos, pesos,
                  {k: backtest_weights_on_returns(w, oos) for k, w in pesos.items()}, descartados)


def rendimiento_indice(cierres: pd.DataFrame, fechas: pd.DatetimeIndex) -> np.ndarray | None:
    """Rendimientos diarios del índice alineados con la prueba; None si no hay precios."""
    if cierres.empty:
        return None
    precios = cierres.iloc[:, 0].reindex(fechas).ffill().bfill()
    if precios.isna().all():
        return None
    return precios.pct_change().fillna(0.0).to_numpy()
