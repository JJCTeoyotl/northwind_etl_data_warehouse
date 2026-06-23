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
_nombre_tabla = "Order_Details"


def cleaning_order_details(
    dataframe: Dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Order Details.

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
    - logger.exception() preserva traceback completo.
    - Se eliminan filas con nulos porque esta tabla
      representa relaciones transaccionales.
    - astype() se deja preparado para escalabilidad futura.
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
            f"Validacion de columnas obligatorias "
            f"para {_nombre_tabla}..."
        )

        # Columnas mínimas necesarias para preservar
        # integridad transaccional
        required_cols = {
            "OrderID",
            "ProductID",
            "UnitPrice",
            "Quantity",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) MANEJO DE NULOS
        # ==========================================================
        # Esta tabla representa el detalle de una venta:
        #
        # OrderID <-> ProductID
        #
        # Si faltan datos:
        # - la transacción queda incompleta
        # - no tiene sentido usar valores default
        #
        # Por ello:
        # se eliminan filas inválidas.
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
            # elimina transacciones incompletas
            df = df.dropna()

        else:
            logger.info(
                "No se encontraron valores faltantes."
            )

        # ==========================================================
        # 4) DEFINICIÓN DE TIPOS ESPERADOS
        # ==========================================================
        # Actualmente la extracción ya devuelve
        # tipos correctos.
        #
        # Sin embargo:
        # se mantiene esta estructura preparada
        # para futuras escalaciones del pipeline.
        desired_types = {
            "OrderID": "int64",
            "ProductID": "int64",
            "UnitPrice": "float64",
            "Quantity": "int64",
            "Discount": "float64",
        }

        # ==========================================================
        # 5) FILTRAR SOLO COLUMNAS EXISTENTES
        # ==========================================================
        # Adecuación crítica:
        # evita KeyError si alguna columna no existe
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