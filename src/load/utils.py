from datetime import datetime

import pandas as pd


# ==========================================================
# GENERAR TIMESTAMP UTC
# ==========================================================

def generate_timestamp() -> str:

    return datetime.utcnow().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


# ==========================================================
# GENERAR CLAVE COMPUESTA
# ==========================================================

def create_merge_key(
    df: pd.DataFrame,
    primary_keys: list[str]
) -> pd.Series:
    """
    Genera una clave compuesta a partir
    de las PKs.

    Esto permite comparar registros
    entre DataFrames.
    """

    return df[primary_keys].astype(str).agg(
        "_".join,
        axis=1
    )