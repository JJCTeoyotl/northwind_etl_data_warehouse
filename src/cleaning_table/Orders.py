import pandas as pd
from typing import Dict

from src.funciones import (
    table_extract,
    default_nulls,
    delete_duplicates_row,
    log_nulls,
    conversion_datetime,
    required_columns_function,
)

from common.logger import get_logger

logger = get_logger(__file__)

_nombre_tabla = "Orders"


def cleaning_orders(dataframe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Orders.
    """

    logger.info(f"Limpieza de tabla {_nombre_tabla} iniciada")

    try:
        # ==========================================================
        # 1) Extraer DataFrame
        # ==========================================================
        df = table_extract(dataframe, _nombre_tabla)

        # Adecuación:
        # copy() evita modificar accidentalmente
        # el DataFrame original fuera de esta función.
        df = df.copy()

        # ==========================================================
        # 2) Validación de columnas obligatorias
        # ==========================================================
        logger.info(f"Validacion de columnas obligatorias para {_nombre_tabla}...")

        required_cols = {
            "OrderID",
            "CustomerID",
            "EmployeeID",
            "OrderDate",
            "Freight",
            "ShipName",
            "ShipAddress",
            "ShipCity",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) Definir tipos esperados
        # ==========================================================
        desired_types = {
            "OrderID": "int64",
            "CustomerID": "string",
            "EmployeeID": "int64",
            # Datetime
            "OrderDate": "datetime64[ns]",
            "RequiredDate": "datetime64[ns]",
            "ShippedDate": "datetime64[ns]",
            "ShipVia": "int64",
            "Freight": "float64",
            # Strings
            "ShipName": "string",
            "ShipAddress": "string",
            "ShipCity": "string",
            "ShipPostalCode": "string",
            "ShipCountry": "string",
            # Categoría
            "ShipRegion": "category",
        }

        # ==========================================================
        # 4) Conversión datetime
        # ==========================================================
        df = conversion_datetime(df, desired_types)

        # ==========================================================
        # 5) Manejo de nulos
        # ==========================================================
        if df.isnull().sum().sum() > 0:
            log_nulls(df, "antes de la limpieza")

            logger.info("Rellenando valores faltantes con valores predeterminados...")

            desired_nulls = {
                # Strings
                "CustomerID": "Unknown",
                "ShipName": "Unknown",
                "ShipAddress": "Unknown",
                "ShipCity": "Unknown",
                "ShipPostalCode": "Unknown",
                # Numéricos
                "EmployeeID": 0,
                "Freight": 0.0,
            }

            df = default_nulls(df, desired_nulls)

        else:
            logger.info("No se encontraron valores faltantes.")

        # ==========================================================
        # 6) Excluir datetime del astype()
        # ==========================================================
        # Las fechas ya fueron procesadas en paso 4.
        # ==========================================================
        # Adecuación CRUCIAL:
        # Evita reconvertir fechas ya procesadas.
        # ==========================================================
        non_datetime_types = {
            column: dtype
            for column, dtype in desired_types.items()
            if (column in df.columns and "datetime" not in str(dtype))
        }

        # ==========================================================
        # 7) Conversión de tipos restantes
        # ==========================================================
        if non_datetime_types:
            logger.info("Aplicando conversion de tipos a columnas no datetime...")

            df = df.astype(non_datetime_types)

        else:
            logger.warning("No hay columnas válidas para astype().")

        # ==========================================================
        # 8) Eliminar duplicados
        # ==========================================================
        if df.duplicated().sum() > 0:
            df = delete_duplicates_row(df)

        else:
            logger.info("No se encontraron filas duplicadas.")

        # ==========================================================
        # 9) Validación final
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 10) Resetear índice
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(f"Limpieza de tabla {_nombre_tabla} finalizada")

        return df

    except Exception as e:
        logger.exception(f"Error durante la limpieza de la tabla {_nombre_tabla}: {e}")

        raise
