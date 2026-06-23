from pathlib import Path

import pandas as pd

from sqlalchemy import create_engine
from sqlalchemy import inspect

from common.logger import get_logger

logger = get_logger(__file__)


# ==========================================================
# NORMALIZADOR DE NOMBRES
# ==========================================================

def normalize_table_name(table_name: str) -> str:

    """
    Normaliza nombres de tablas.

    Ejemplos:
    ---------------------------------
    Order Details
    -> Order_Details

    CustomerCustomerDemo
    -> CustomerCustomerDemo

    Employee Territories
    -> EmployeeTerritories
    """

    # Caso específico Northwind
    replacements = {

        "Order Details": "Order_Details",

        "CustomerCustomerDemo":
            "CustomerCustomerDemo",

        "CustomerDemographics":
            "CustomerDemographics",

        "EmployeeTerritories":
            "EmployeeTerritories",

    }

    if table_name in replacements:

        return replacements[table_name]

    # Reemplazo genérico
    return table_name.replace(" ", "_")


# ==========================================================
# EXTRACCIÓN
# ==========================================================

def extract_data(
    source: Path
) -> dict[str, pd.DataFrame]:

    """
    Extrae tablas desde SQLite.

    Flujo:
    ---------------------------------
    1. Validar existencia DB
    2. Obtener tablas SQLite
    3. Excluir tablas internas
    4. Leer cada tabla
    5. Normalizar nombre tabla
    6. Retornar diccionario
    """

    logger.info(
        f"Extrayendo datos desde: {source}"
    )

    # ======================================================
    # VALIDAR EXISTENCIA
    # ======================================================

    if not source.exists():

        logger.error(
            f"El archivo no existe: {source}"
        )

        raise FileNotFoundError(
            f"El archivo no existe: {source}"
        )

    # ======================================================
    # ENGINE SQLITE
    # ======================================================

    engine = create_engine(
        f"sqlite:///{source}"
    )

    inspector = inspect(engine)

    # ======================================================
    # OBTENER TABLAS
    # ======================================================

    tables = [

        table

        for table
        in inspector.get_table_names()

        if not table.startswith("sqlite_")

    ]

    if not tables:

        logger.warning(
            "No se encontraron tablas."
        )

        return {}

    # ======================================================
    # DICCIONARIO RESULTADO
    # ======================================================

    dataframes = {}

    # ======================================================
    # CONEXIÓN SQLITE NATIVA
    # ======================================================

    conn = engine.raw_connection()

    try:

        # ==================================================
        # RECORRER TABLAS
        # ==================================================

        for original_table_name in tables:

            try:

                logger.info(
                    f"Leyendo tabla original: "
                    f"{original_table_name}"
                )

                # ==========================================
                # QUERY ESCAPADA
                # ==========================================

                query = f'''

                    SELECT *
                    FROM "{original_table_name}"

                '''

                df = pd.read_sql_query(
                    query,
                    conn
                )

                # ==========================================
                # NORMALIZAR NOMBRE
                # ==========================================

                normalized_name = normalize_table_name(
                    original_table_name
                )

                # ==========================================
                # GUARDAR DF
                # ==========================================

                dataframes[normalized_name] = df

                logger.info(
                    f"Tabla '{original_table_name}' "
                    f"extraída correctamente "
                    f"como '{normalized_name}'. "
                    f"Rows: {len(df)}"
                )

            except Exception as e:

                logger.exception(
                    f"Error extrayendo "
                    f"{original_table_name}: {e}"
                )

    finally:

        conn.close()

    # ======================================================
    # RETORNO
    # ======================================================

    return dataframes