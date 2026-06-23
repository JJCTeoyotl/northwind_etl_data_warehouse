from pathlib import Path
import pandas as pd
import sqlite3
from sqlalchemy import create_engine, inspect, text
from common.logger import get_logger

logger = get_logger(__file__)


def extract_data(source: Path) -> dict:
    """
    Versión alternativa de extracción usando sqlite3 nativo + SQLAlchemy para inspección.

    Diferencias respecto a extract.py:
    - Usa sqlite3.connect() directamente para leer tablas (sin normalización de nombres).
    - Usa SQLAlchemy solo para inspeccionar la lista de tablas disponibles.
    - No normaliza nombres de tablas (ej. "Order Details" no se convierte a "Order_Details").
    - Útil como referencia para escenarios donde se necesita acceso directo a sqlite3.

    Parámetros
    ----------
    source : Path
        Ruta al archivo .db de SQLite.

    Retorna
    -------
    dict[str, pd.DataFrame]
        Diccionario con nombre de tabla como clave y DataFrame como valor.
    """
    logger.info(f"Extrayendo datos desde: {source}")

    if not source.exists():
        logger.error(f"El archivo de origen no existe: {source}")
        raise FileNotFoundError(f"El archivo de origen no existe: {source}")

    # Crear engine SQLAlchemy solo para inspeccionar tablas disponibles
    engine = create_engine(f"sqlite:///{source}")

    with engine.connect() as connection:
        logger.info("Conexion a la base de datos establecida.")
        logger.info(f"Dialect: {engine.dialect.name}")
        logger.info(f"Driver: {engine.dialect.driver}")

        # Inspeccionar tablas disponibles
        inspector = inspect(engine)
        tables = inspector.get_table_names()

    if not tables:
        logger.warning("No se encontraron tablas en la base de datos.")
        return {}

    # Extraer todas las tablas con pandas usando sqlite3 nativo
    dataframes = {}
    conn = sqlite3.connect(source)

    try:
        for table in tables:
            try:
                # Las comillas dobles evitan problemas con nombres que contienen
                # espacios u otros caracteres especiales (ej. "Order Details")
                query = f'SELECT * FROM "{table}"'
                df = pd.read_sql_query(query, conn)
                dataframes[table] = df
                logger.info(f"Tabla '{table}' extraída con éxito. Filas: {len(df)}")
            except Exception as e:
                logger.error(f"Error al extraer la tabla '{table}': {e}")
    finally:
        conn.close()

    return dataframes