import pandas as pd

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from common.logger import get_logger

logger = get_logger(__file__)


# ==========================================================
# VALIDAR SI UNA TABLA EXISTE
# ==========================================================

def table_exists(
    engine: Engine,
    table_name: str
) -> bool:
    """
    Verifica si una tabla existe dentro
    de SQLite.
    """

    try:

        inspector = inspect(engine)

        exists = table_name in inspector.get_table_names()

        return exists

    except Exception as e:

        logger.exception(
            f"Error validando existencia "
            f"de tabla {table_name}: {e}"
        )

        raise


# ==========================================================
# VALIDAR DATAFRAME VACÍO
# ==========================================================

def validate_empty_dataframe(
    df: pd.DataFrame,
    table_name: str
) -> bool:
    """
    Valida si un DataFrame está vacío.
    """

    if df.empty:

        logger.warning(
            f"La tabla {table_name} está vacía."
        )

        return True

    return False


# ==========================================================
# VALIDAR COLUMNAS PK
# ==========================================================

def validate_primary_keys(
    df: pd.DataFrame,
    primary_keys: list[str],
    table_name: str
) -> None:
    """
    Verifica que las columnas PK existan.
    """

    missing = [
        column
        for column in primary_keys
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"La tabla {table_name} no contiene "
            f"las PK requeridas: {missing}"
        )