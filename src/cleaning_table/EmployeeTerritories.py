import pandas as pd
from typing import Dict

# ==========================================================
# IMPORTS DE FUNCIONES REUTILIZABLES
# ==========================================================
from src.funciones import (
    table_extract,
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
_nombre_tabla = "EmployeeTerritories"


def cleaning_employee_territories(
    dataframe: Dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla EmployeeTerritories.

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
    - Se eliminan filas con nulos porque la tabla representa
      relaciones entre entidades y no tiene sentido semántico
      rellenar IDs faltantes.
    """

    logger.info(
        f"Limpieza de tabla {_nombre_tabla} iniciada"
    )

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
            f"Validacion de columnas obligatorias para "
            f"{_nombre_tabla}..."
        )

        # Columnas mínimas necesarias para mantener
        # integridad relacional
        required_cols = {
            "EmployeeID",
            "TerritoryID",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) MANEJO DE NULOS
        # ==========================================================
        # Esta tabla representa una relación:
        #
        # EmployeeID <-> TerritoryID
        #
        # Si alguno falta:
        # - la relación pierde sentido
        # - no es correcto usar "Unknown"
        #
        # Por ello:
        # se eliminan filas incompletas.
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            # Registrar nulos antes de eliminar filas
            log_nulls(
                df,
                "antes de la eliminacion de filas con nulos"
            )

            logger.info(
                "Eliminando filas con valores nulos..."
            )

            # Adecuación:
            # dropna() elimina relaciones inválidas
            df = df.dropna()

        else:
            logger.info(
                "No se encontraron valores faltantes."
            )

        # ==========================================================
        # 4) DEFINICIÓN DE TIPOS ESPERADOS
        # ==========================================================
        desired_types = {
            "EmployeeID": "int64",
            "TerritoryID": "string",
        }

        # ==========================================================
        # 5) FILTRAR SOLO COLUMNAS EXISTENTES
        # ==========================================================
        # Adecuación crítica:
        # Evita KeyError si una columna no existe
        filtered_types = {
            column: dtype
            for column, dtype in desired_types.items()
            if column in df.columns
        }

        # ==========================================================
        # 6) CONVERSIÓN DE TIPOS
        # ==========================================================
        if filtered_types:

            logger.info(
                "Aplicando conversion de tipos..."
            )

            df = df.astype(filtered_types)

        else:
            logger.warning(
                "No hay columnas válidas para "
                "aplicar astype()."
            )

        # ==========================================================
        # 7) ELIMINAR DUPLICADOS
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
        # 8) VALIDACIÓN FINAL DE NULOS
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 9) RESETEAR ÍNDICE
        # ==========================================================
        # Evita índices inconsistentes tras eliminar filas
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        # logger.exception preserva traceback completo
        logger.exception(
            f"Error durante la limpieza de tabla "
            f"{_nombre_tabla}: {e}"
        )

        raise