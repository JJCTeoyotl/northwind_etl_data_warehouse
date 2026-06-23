from common.logger import get_logger
import pandas as pd

logger = get_logger(__file__)


def log_nulls(df: pd.DataFrame, etapa: str) -> None:
    nulls_serial = df.isnull().sum()
    columns_with_nulls = nulls_serial[nulls_serial > 0] # se filtran solo las columnas que tienen nulos, quedando una serie con el nombre de la columna y la cantidad de nulos
    columns_with_nulls = columns_with_nulls.reset_index() # se resetea el índice para convertirlo en DataFrame y quitar el "dtype: int64" que aparece al imprimir la serie original
    columns_with_nulls.columns = ["Columna", "Nulos"]


    logger.info(f"Nulos detectados {etapa} por columna:\n{columns_with_nulls}")