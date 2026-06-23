from common.logger import get_logger
import pandas as pd

logger = get_logger(__file__)


def default_nulls(df: pd.DataFrame, default_values: dict) -> None:
    for clave, valor in default_values.items():
                if clave in df.columns and df[clave].isnull().sum() > 0:
                    logger.warning(f"Rellenando columna '{clave}' con valor predeterminado: '{valor}'")
                    df[clave] = df[clave].fillna(valor)
    return df