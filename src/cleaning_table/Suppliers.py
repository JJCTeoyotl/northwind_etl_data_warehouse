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
_nombre_tabla = "Suppliers"


def cleaning_suppliers(
    dataframe: Dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Suppliers.

    Flujo aplicado:
    1. Extraer DataFrame
    2. Validar columnas obligatorias
    3. Manejo de nulos
    4. Conversión de tipos
    5. Eliminación de duplicados
    6. Validación final
    7. Resetear índice

    Decisiones aplicadas:
    - SupplierID se conserva como entero.
    - CompanyName es obligatorio.
    - Region tiene pocos nulos → valor semántico.
    - Fax y HomePage tienen muchos nulos → placeholders controlados.
    - City, Region y Country se convierten a category.
    - HomePage permanece string porque contiene URLs/texto libre.
    """

    logger.info(f"Limpieza de tabla {_nombre_tabla} iniciada")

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
            f"Validacion de columnas obligatorias para {_nombre_tabla}..."
        )

        required_cols = {
            "SupplierID",
            "CompanyName",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) VALIDAR SI LA TABLA ESTÁ VACÍA
        # ==========================================================
        if df.empty:

            logger.warning(
                f"La tabla {_nombre_tabla} está vacía."
            )

            return df.reset_index(drop=True)

        # ==========================================================
        # 4) DEFINICIÓN DE VALORES DEFAULT PARA NULOS
        # ==========================================================
        default_values = {
            "SupplierID": 0,
            "CompanyName": "UNKNOWN",
            "ContactName": "UNKNOWN",
            "ContactTitle": "UNKNOWN",
            "Address": "UNKNOWN",
            "City": "UNKNOWN",
            "Region": "NO REGION",
            "PostalCode": "00000",
            "Country": "UNKNOWN",
            "Phone": "NO PHONE",
            "Fax": "NO FAX",
            "HomePage": "NO WEB PAGE",
        }

        # ==========================================================
        # 5) MANEJO DE NULOS
        # ==========================================================
        total_nulls = df.isnull().sum().sum()

        if total_nulls > 0:

            log_nulls(df, "antes de la limpieza")

            logger.info(
                f"Se encontraron {total_nulls} valores nulos."
            )

            logger.info(
                "Rellenando valores faltantes con valores predeterminados..."
            )

            df = default_nulls(df, default_values)

        else:

            logger.info(
                "No se encontraron valores faltantes."
            )

        # ==========================================================
        # 6) DEFINICIÓN DE TIPOS ESPERADOS
        # ==========================================================
        desired_types = {
            "SupplierID": "int64",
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
            "HomePage": "string",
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
                "Aplicando conversion de tipos a columnas presentes..."
            )

            df = df.astype(filtered_types)

        else:

            logger.warning(
                "No hay columnas válidas para aplicar astype()."
            )

        # ==========================================================
        # 9) LIMPIEZA DE ESPACIOS EN BLANCO
        # ==========================================================
        string_columns = [
            "CompanyName",
            "ContactName",
            "ContactTitle",
            "Address",
            "PostalCode",
            "Phone",
            "Fax",
            "HomePage",
        ]

        existing_string_columns = [
            col for col in string_columns
            if col in df.columns
        ]

        if existing_string_columns:

            logger.info(
                "Eliminando espacios innecesarios en columnas string..."
            )

            for col in existing_string_columns:

                df[col] = df[col].str.strip()

        # ==========================================================
        # 10) ELIMINAR DUPLICADOS
        # ==========================================================
        duplicated_rows = df.duplicated().sum()

        if duplicated_rows > 0:

            logger.info(
                f"Se encontraron {duplicated_rows} filas duplicadas."
            )

            df = delete_duplicates_row(df)

        else:

            logger.info(
                "No se encontraron filas duplicadas."
            )

        # ==========================================================
        # 11) VALIDACIÓN FINAL DE NULOS
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 12) RESETEAR ÍNDICE
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        logger.exception(
            f"Error durante la limpieza de tabla {_nombre_tabla}: {e}"
        )

        raise