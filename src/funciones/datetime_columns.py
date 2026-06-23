import pandas as pd
from common.logger import get_logger

logger = get_logger(__file__)


def conversion_datetime(df: pd.DataFrame, columns_types: dict) -> pd.DataFrame:
    """
    Convierte columnas datetime de forma segura y robusta.
    """

    datetime_columns = [
        col
        for col, dtype in columns_types.items()
        if "datetime" in dtype and col in df.columns
    ]

    for col in datetime_columns:
        logger.info(f"Convirtiendo columna '{col}' a datetime...")

        original_null_mask = df[col].isna()

        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")

        new_invalids = (~original_null_mask & df[col].isna()).sum()

        if new_invalids > 0:
            logger.warning(
                f"En la columna '{col}' se encontraron "
                f"{new_invalids} valores inválidos convertidos a NaT."
            )

    return df
