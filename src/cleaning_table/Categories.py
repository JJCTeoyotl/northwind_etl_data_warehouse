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
_nombre_tabla = "Categories"


def cleaning_categories(
    dataframe: Dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Categories.

    Flujo aplicado:
    1. Extraer DataFrame
    2. Validar columnas obligatorias
    3. Manejo de nulos
    4. Conversión de tipos
    5. Eliminación de duplicados
    6. Validación final
    7. Resetear índice

    Consideraciones importantes:
    - Picture contiene datos binarios (BLOB)
    - copy() evita modificar el DataFrame original
    - astype() solo se aplica a columnas existentes
    - logger.exception() preserva traceback completo
    """

    logger.info(
        f"Limpieza de tabla {_nombre_tabla} iniciada"
    )

    try:

        # ==========================================================
        # 1) EXTRAER DATAFRAME
        # ==========================================================
        df = table_extract(dataframe, _nombre_tabla)

        # Evita modificar el DataFrame original
        df = df.copy()

        # ==========================================================
        # 2) VALIDACIÓN DE COLUMNAS OBLIGATORIAS
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias "
            f"para {_nombre_tabla}..."
        )

        required_cols = {
            "CategoryID",
            "CategoryName",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) DEFINICIÓN DE VALORES DEFAULT PARA NULOS
        # ==========================================================
        default_values = {
            "CategoryID": 0,
            "CategoryName": "Unknown",
            "Description": "No Description",
        }

        # ==========================================================
        # 4) MANEJO DE NULOS
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            log_nulls(df, "antes de la limpieza")

            logger.info(
                "Rellenando valores faltantes "
                "con valores predeterminados..."
            )

            df = default_nulls(df, default_values)

        else:
            logger.info(
                "No se encontraron valores faltantes."
            )

        # ==========================================================
        # 5) LIMPIEZA DE STRINGS
        # ==========================================================
        string_columns = [
            "CategoryName",
            "Description",
        ]

        for column in string_columns:

            if column in df.columns:

                df[column] = (
                    df[column]
                    .astype("string")
                    .str.strip()
                )

        # ==========================================================
        # 6) DEFINICIÓN DE TIPOS ESPERADOS
        # ==========================================================
        desired_types = {
            "CategoryID": "int64",
            "CategoryName": "string",
            "Description": "string",
        }

        # ==========================================================
        # 7) FILTRAR SOLO COLUMNAS EXISTENTES
        # ==========================================================
        filtered_types = {
            column: dtype
            for column, dtype in desired_types.items()
            if column in df.columns
        }

        # ==========================================================
        # 8) CONVERSIÓN DE TIPOS
        # ==========================================================
        if filtered_types:

            logger.info(
                "Aplicando conversion de tipos "
                "a columnas presentes..."
            )

            df = df.astype(filtered_types)

        else:

            logger.warning(
                "No hay columnas válidas "
                "para aplicar astype()."
            )

        # ==========================================================
        # 9) ELIMINAR DUPLICADOS
        # ==========================================================
        duplicated_rows = df.duplicated().sum()

        if duplicated_rows > 0:

            logger.info(
                f"Se encontraron "
                f"{duplicated_rows} filas duplicadas."
            )

            df = delete_duplicates_row(df)

        else:

            logger.info(
                "No se encontraron filas duplicadas."
            )

        # ==========================================================
        # 10) VALIDACIÓN FINAL DE NULOS
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 11) RESETEAR ÍNDICE
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        logger.exception(
            f"Error durante la limpieza "
            f"de tabla {_nombre_tabla}: {e}"
        )

        raise