import pandas as pd
from common.logger import get_logger


logger = get_logger(__file__)


def table_extract(table: dict[str, pd.DataFrame], nombre_tabla: str) -> dict[str, pd.DataFrame]:
    """Función para extraer una tabla específica del diccionario de DataFrames."""

    logger.info(f"Procesamiento de tabla {nombre_tabla} iniciada")

    return table[nombre_tabla]


