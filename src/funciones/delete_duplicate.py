from common.logger import get_logger
import pandas as pd

logger = get_logger(__file__)



def delete_duplicates_row(df: pd.DataFrame) -> pd.DataFrame:
    logger.warning(f"Filas antes: {len(df)}; duplicadas: {df.duplicated().sum()}")
    filas_duplicadas = df[df.duplicated()]
    logger.debug(f"Ejemplo filas duplicadas:\n{filas_duplicadas.head()}")
    df = df.drop_duplicates().reset_index(drop=True)
    return df

                