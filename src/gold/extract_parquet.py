# ==========================================================
# ARCHIVO: src/gold/extract_parquet.py
#
# RESPONSABILIDAD:
#   Leer los archivos Parquet generados por la capa Silver
#   y devolverlos como un diccionario de DataFrames para
#   que las transformaciones Gold los consuman.
#
# POR QUÉ LEER DE PARQUET Y NO DE SQLite:
#   - Parquet es columnar → lectura más rápida de columnas
#     específicas (aunque aquí leamos todas)
#   - Es el formato estándar de intercambio entre capas
#     en data engineering moderno
#   - Desacopla las capas: Silver puede ser reemplazada
#     por cualquier tecnología que genere Parquet
#     (Spark, DBT, etc.) sin afectar Gold
#
# QUÉ TABLAS SE LEEN:
#   Solo las 8 necesarias para el modelo estrella.
#   Las otras 5 tablas Silver (Regions, Territories, etc.)
#   no se usan en el DW actual.
# ==========================================================

from pathlib import Path

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


# ── Tablas Silver que necesita el modelo estrella ───────
# Solo se leen las tablas fuente del DW.
# Categories y Suppliers se joinan con Products para
# crear dim_productos.
# Orders y Order_Details se joinan para fact_ventas.
SILVER_TABLES = [
    "Categories",
    "Customers",
    "Employees",
    "Order_Details",
    "Orders",
    "Products",
    "Shippers",
    "Suppliers",
]


def extract_parquet(silver_path: Path) -> dict[str, pd.DataFrame]:
    """
    Lee los archivos Parquet de la capa Silver.

    Valida que la ruta exista y que cada archivo esté
    presente. Si falta algún archivo crítico, lanza
    FileNotFoundError para evitar cargas incompletas
    en el DW.

    Parámetros
    ----------
    silver_path : Path
        Directorio donde están los archivos .parquet
        generados por la capa Silver (data/parquet/).

    Retorna
    -------
    dict[str, pd.DataFrame]
        Diccionario con nombre de tabla como clave y
        DataFrame como valor. Listo para transformar.
    """

    logger.info(f"Leyendo Parquets Silver desde: {silver_path}")

    # ── Validar que la ruta base existe ────────────────
    # Si no hay Parquets, no podemos construir el DW.
    # Mejor fallar temprano con un mensaje claro.
    if not silver_path.exists():
        logger.error(f"La ruta Silver no existe: {silver_path}")
        raise FileNotFoundError(
            f"Ejecuta primero el pipeline Silver para "
            f"generar los Parquets en: {silver_path}"
        )

    dataframes: dict[str, pd.DataFrame] = {}

    # ── Leer cada tabla ────────────────────────────────
    # pd.read_parquet() es más rápido que leer de SQLite
    # porque Parquet es columnar y pandas lo optimiza.
    for table_name in SILVER_TABLES:
        file_path = silver_path / f"{table_name}.parquet"

        try:
            # Validar que el archivo individual existe
            if not file_path.exists():
                logger.error(
                    f"Archivo Parquet no encontrado: {file_path}"
                )
                raise FileNotFoundError(
                    f"El archivo {table_name}.parquet no existe "
                    f"en {silver_path}. Re-genera la capa Silver."
                )

            # Leer el Parquet completo
            # Nota: Si el DataFrame es muy grande, podríamos
            # usar pd.read_parquet(..., columns=[...]) para
            # leer solo las columnas necesarias y ahorrar
            # memoria. Por ahora Northwind es pequeño (~50MB).
            df = pd.read_parquet(file_path)

            dataframes[table_name] = df

            logger.info(
                f"| {table_name:30s} | filas={len(df):>6d} | "
                f"columnas={list(df.columns)}"
            )

        except Exception as e:
            logger.exception(
                f"Error leyendo {table_name}: {e}"
            )
            raise

    logger.info(
        f"Extracción Silver completada: "
        f"{len(dataframes)}/{len(SILVER_TABLES)} tablas cargadas"
    )

    return dataframes
