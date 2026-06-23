import pandas as pd
from typing import Dict

# Import explícito de funciones reutilizables
from src.funciones import (
    table_extract,
    default_nulls,
    delete_duplicates_row,
    log_nulls,
    required_columns_function,
)

from common.logger import get_logger

logger = get_logger(__file__)

# ==========================================================
# Nombre de la tabla objetivo
# ==========================================================
_nombre_tabla = "Products"


def cleaning_products(dataframe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Products.

    ==========================================================
    FLUJO GENERAL DEL PROCESO
    ==========================================================

    1) Extraer DataFrame
    2) Validar columnas obligatorias
    3) Detectar y manejar valores nulos
    4) Convertir tipos de datos
    5) Eliminar duplicados
    6) Validación final
    7) Resetear índice

    ==========================================================
    DECISIONES IMPORTANTES DE DISEÑO
    ==========================================================

    - Se usa copy() para evitar modificar el DataFrame original.
    - Todas las funciones de transformación retornan DataFrame.
    - astype() solo se aplica a columnas existentes.
    - logger.exception() preserva el traceback completo.
    - Los nulos se rellenan con valores semánticamente válidos.
    """

    logger.info(f"Limpieza de tabla {_nombre_tabla} iniciada")

    try:

        # ==========================================================
        # 1) Extraer DataFrame
        # ==========================================================
        # Se obtiene la tabla desde el diccionario general
        # y se crea una copia segura.
        # ==========================================================
        df = table_extract(dataframe, _nombre_tabla)

        # Evita modificar accidentalmente el DataFrame original
        df = df.copy()

        # ==========================================================
        # 2) Validación de columnas obligatorias
        # ==========================================================
        # Estas columnas son mínimas para que la tabla
        # tenga sentido dentro del proceso ETL.
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias para {_nombre_tabla}..."
        )

        required_cols = {
            "ProductID",
            "ProductName",
            "CategoryID",
            "UnitPrice",
            "UnitsInStock",
            "UnitsOnOrder",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) Manejo de valores nulos
        # ==========================================================
        # Si existen nulos:
        # - Se registran en logs
        # - Se rellenan con valores predeterminados
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            log_nulls(df, "antes de la limpieza")

            logger.warning(
                "Se encontraron valores faltantes en la tabla Products."
            )

            # Valores predeterminados semánticos
            desired_nulls = {

                # Identificadores
                "ProductID": 0,
                "SupplierID": 0,
                "CategoryID": 0,

                # Texto
                "ProductName": "Unknown",
                "QuantityPerUnit": "Unknown",

                # Numéricos
                "UnitPrice": 0.0,
                "UnitsInStock": 0,
                "UnitsOnOrder": 0,
                "ReorderLevel": 0,
                "Discontinued": 0,
            }

            # Rellenar nulos
            df = default_nulls(df, desired_nulls)

        else:
            logger.info("No se encontraron valores faltantes.")

        # ==========================================================
        # 4) Definir tipos esperados
        # ==========================================================
        # Se definen tipos consistentes para análisis,
        # almacenamiento y BI.
        # ==========================================================
        desired_types = {

            # IDs
            "ProductID": "int64",
            "SupplierID": "Int64",
            "CategoryID": "Int64",

            # Texto
            "ProductName": "string",
            "QuantityPerUnit": "string",

            # Numéricos
            "UnitPrice": "float64",
            "UnitsInStock": "Int64",
            "UnitsOnOrder": "Int64",
            "ReorderLevel": "Int64",
            "Discontinued": "Int64",
        }

        # ==========================================================
        # 5) Filtrar columnas existentes
        # ==========================================================
        # Evita errores KeyError si alguna columna
        # no existe físicamente en el DataFrame.
        # ==========================================================
        filtered_types = {
            column: dtype
            for column, dtype in desired_types.items()
            if column in df.columns
        }

        # ==========================================================
        # 6) Aplicar conversiones de tipos
        # ==========================================================
        if filtered_types:

            logger.info(
                f"Convirtiendo tipos de datos para "
                f"las columnas presentes en {_nombre_tabla}..."
            )

            df = df.astype(filtered_types)

        else:
            logger.warning(
                "No hay columnas válidas para aplicar astype()."
            )

        # ==========================================================
        # 7) Eliminar filas duplicadas
        # ==========================================================
        if df.duplicated().sum() > 0:

            logger.info(
                f"Eliminando filas duplicadas en {_nombre_tabla}..."
            )

            df = delete_duplicates_row(df)

        else:
            logger.info("No se encontraron filas duplicadas.")

        # ==========================================================
        # 8) Validación final de nulos
        # ==========================================================
        # Solo registra información en logs.
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 9) Resetear índice
        # ==========================================================
        # Importante después de eliminar filas.
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(f"Limpieza de tabla {_nombre_tabla} finalizada")

        return df

    except Exception as e:

        # ==========================================================
        # Manejo centralizado de errores
        # ==========================================================
        logger.exception(
            f"Error durante la limpieza de tabla "
            f"{_nombre_tabla}: {e}"
        )

        raise