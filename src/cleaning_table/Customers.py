import pandas as pd
from typing import Dict

# ==========================================================
# IMPORTS DE FUNCIONES REUTILIZABLES
# ==========================================================
from src.funciones import (
    table_extract,
    default_nulls,
    delete_duplicates_row,
    log_nulls,
    required_columns_function,
)

from common.logger import get_logger

# ==========================================================
# LOGGER GLOBAL
# ==========================================================
logger = get_logger(__file__)

# ==========================================================
# NOMBRE DE LA TABLA
# ==========================================================
_nombre_tabla = "Customers"


def cleaning_customers(dataframe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Customers.

    Flujo aplicado:
    1. Extraer DataFrame
    2. Validar columnas obligatorias
    3. Manejo de nulos
    4. Conversión de tipos
    5. Eliminación de duplicados
    6. Validación final
    7. Resetear índice

    Adecuaciones importantes:
    - copy() evita modificar el DataFrame original.
    - astype() solo se aplica a columnas existentes.
    - logger.exception() preserva traceback completo.
    - Todas las funciones reutilizables retornan DataFrame.
    """

    logger.info(f"Limpieza de tabla {_nombre_tabla} iniciada")

    try:

        # ==========================================================
        # 1) EXTRAER DATAFRAME
        # ==========================================================
        # Obtiene la tabla desde el diccionario principal
        df = table_extract(dataframe, _nombre_tabla)

        # Adecuación importante:
        # Evita modificar accidentalmente el DataFrame original
        # fuera de esta función.
        df = df.copy()

        # ==========================================================
        # 2) VALIDACIÓN DE COLUMNAS OBLIGATORIAS
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias para {_nombre_tabla}..."
        )

        # Columnas mínimas necesarias para operar correctamente
        required_cols = {
            "CustomerID",
            "CompanyName",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) DEFINICIÓN DE VALORES DEFAULT PARA NULOS
        # ==========================================================
        # Valores semánticos seguros para reemplazar NULLs
        default_values = {
            "CustomerID": "Unknown",
            "CompanyName": "Unknown",
            "ContactName": "Unknown",
            "ContactTitle": "Unknown",
            "Address": "Unknown",
            "City": "Unknown",
            "Region": "Unknown",
            "PostalCode": "00000",
            "Country": "Unknown",
            "Phone": "NO PHONE",
            "Fax": "NO FAX",
        }

        # ==========================================================
        # 4) MANEJO DE NULOS
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            # Registrar nulos antes de limpiar
            log_nulls(df, "antes de la limpieza")

            logger.info(
                "Rellenando valores faltantes con valores predeterminados..."
            )

            # Adecuación:
            # default_nulls retorna DataFrame
            df = default_nulls(df, default_values)

        else:
            logger.info("No se encontraron valores faltantes.")

        # ==========================================================
        # 5) DEFINICIÓN DE TIPOS ESPERADOS
        # ==========================================================
        desired_types = {
            "CustomerID": "string",
            "CompanyName": "string",
            "ContactName": "string",
            "ContactTitle": "string",
            "Address": "string",
            "City": "category",
            "Region": "category",
            "PostalCode": "string",
            "Country": "category",
            "Phone": "string",
            "Fax": "string",
        }

        # ==========================================================
        # 6) FILTRAR SOLO COLUMNAS EXISTENTES
        # ==========================================================
        # Adecuación crítica:
        # Evita KeyError si alguna columna no existe
        filtered_types = {
            column: dtype
            for column, dtype in desired_types.items()
            if column in df.columns
        }

        # ==========================================================
        # 7) CONVERSIÓN DE TIPOS
        # ==========================================================
        if filtered_types:

            logger.info(
                "Aplicando conversion de tipos a columnas presentes..."
            )

            df = df.astype(filtered_types)

        else:
            logger.warning(
                "No hay columnas válidas para aplicar astype()."
            )

        # ==========================================================
        # 8) ELIMINAR DUPLICADOS
        # ==========================================================
        duplicated_rows = df.duplicated().sum()

        if duplicated_rows > 0:

            logger.info(
                f"Se encontraron {duplicated_rows} filas duplicadas."
            )

            df = delete_duplicates_row(df)

        else:
            logger.info("No se encontraron filas duplicadas.")

        # ==========================================================
        # 9) VALIDACIÓN FINAL DE NULOS
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 10) RESETEAR ÍNDICE
        # ==========================================================
        # Evita índices inconsistentes después de eliminar filas
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        # logger.exception preserva traceback completo
        logger.exception(
            f"Error durante la limpieza de tabla {_nombre_tabla}: {e}"
        )

        raise