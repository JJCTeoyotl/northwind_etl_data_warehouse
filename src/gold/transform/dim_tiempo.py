# ==========================================================
# ARCHIVO: src/gold/transform/dim_tiempo.py
#
# RESPONSABILIDAD:
#   Construir la dimensión 'tiempo' del modelo estrella.
#
# TRANSFORMACIÓN:
#   Orders.OrderDate (16,282 fechas)
#   └─ dropna()
#   └─ drop_duplicates()
#   └─ derivar: day, month, year, quarter
#   └─ 4,053 fechas únicas (rango 2012-07-10 → 2023-10-28)
#
# POR QUÉ ES UNA DIMENSIÓN:
#   En un modelo estrella, el tiempo es una dimensión
#   porque permite agrupar ventas por año, mes, trimestre,
#   etc. sin repetir los cálculos en cada fila de hechos.
#
# NOTA TÉCNICA:
#   La dimensión tiempo podría ser mucho más rica:
#   nombre del mes, semana del año, día de la semana,
#   flag de fin de semana, etc. Se deja simple para
#   este ejercicio, pero es fácil de extender.
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_dim_tiempo(
    orders: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la dimensión 'tiempo' del modelo estrella.

    Extrae fechas únicas de Orders y computa:
    - day, month, year, quarter.

    Las fechas nulas se eliminan y se garantiza
    que no haya duplicados.

    Parámetros
    ----------
    orders : pd.DataFrame — Tabla Orders (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        order_date, day, month, year, quarter
    """

    logger.info("Transformando dim_tiempo ...")

    # ── Extraer columna de fechas ──────────────────────
    # Solo nos interesa OrderDate. Las otras columnas
    # (RequiredDate, ShippedDate) no son relevantes para
    # la dimensión tiempo del análisis de ventas.
    df = orders[["OrderDate"]].dropna().copy()

    # ── Conversión a datetime ──────────────────────────
    # Los Parquets Silver ya tienen datetime64[ns], pero
    # por seguridad se convierte explícitamente.
    # errors="coerce" convierte valores inválidos a NaT
    # en lugar de lanzar excepción.
    df["OrderDate"] = pd.to_datetime(
        df["OrderDate"].astype(str).str.strip(),
        errors="coerce",
    )

    # ── Eliminar fechas inválidas ──────────────────────
    df = df.dropna(subset=["OrderDate"])

    # ── Fechas únicas ──────────────────────────────────
    # Una dimensión tiempo debe tener un registro por fecha,
    # sin importar cuántas órdenes existan en esa fecha.
    df = df.drop_duplicates(subset=["OrderDate"])

    # ── Derivar componentes de fecha ───────────────────
    # .dt accessor de pandas permite extraer día, mes,
    # año y trimestre directamente del datetime.
    df["order_date"] = df["OrderDate"].dt.date.astype(str)
    df["day"]        = df["OrderDate"].dt.day
    df["month"]      = df["OrderDate"].dt.month
    df["year"]       = df["OrderDate"].dt.year
    df["quarter"]    = df["OrderDate"].dt.quarter

    # ── Ordenar cronológicamente ───────────────────────
    # Para facilitar la lectura y consultas posteriores.
    df = df.sort_values("order_date").reset_index(drop=True)

    columnas = [
        "order_date", "day", "month", "year", "quarter",
    ]

    result = df[columnas].copy()

    logger.info(
        f"dim_tiempo lista | filas={len(result)} "
        f"| rango={result['order_date'].min()} → {result['order_date'].max()}"
    )

    return result
