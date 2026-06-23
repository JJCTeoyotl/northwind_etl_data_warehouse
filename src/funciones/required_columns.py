import pandas as pd
# Import explícito de las funciones reutilizables del paquete
from common.logger import get_logger

logger = get_logger(__file__)


def required_columns_function(df: pd.DataFrame, required_cols: list) -> None:
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logger.error(f"Faltan columnas requeridas: {missing_cols}")
        raise ValueError(f"Faltan columnas requeridas: {missing_cols}")
    else:
        logger.info("Todas las columnas requeridas están presentes.")