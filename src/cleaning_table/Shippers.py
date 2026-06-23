import pandas as pd
from typing import Dict

# ==========================================================
# Import explícito de funciones reutilizables
# ==========================================================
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
_nombre_tabla = "Shippers"


def cleaning_shippers(dataframe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Shippers.

    ==========================================================
    FLUJO GENERAL DEL PROCESO
    ==========================================================

    1) Extraer DataFrame
    2) Validar columnas obligatorias
    3) Detectar y manejar valores nulos
    4) Convertir tipos de datos
    5) Eliminar duplicados
    6) Validaciones finales
    7) Resetear índice

    ==========================================================
    OBJETIVO DE LA TABLA
    ==========================================================

    Esta tabla representa las compañías transportistas
    encargadas de realizar envíos de pedidos.

    Debido a eso:
    - ShipperID debe ser único.
    - CompanyName no debe faltar.
    - Phone puede imputarse semánticamente.

    ==========================================================
    DECISIONES IMPORTANTES DE DISEÑO
    ==========================================================

    - Se usa copy() para evitar modificar el DataFrame original.
    - Todas las funciones de transformación retornan DataFrame.
    - astype() solo se aplica a columnas existentes.
    - logger.exception() preserva traceback completo.
    - Los nulos se rellenan con valores semánticamente válidos.
    """

    logger.info(f"Limpieza de tabla {_nombre_tabla} iniciada")

    try:

        # ==========================================================
        # 1) Extraer DataFrame
        # ==========================================================
        # Se obtiene la tabla desde el diccionario principal
        # y se crea una copia segura.
        # ==========================================================
        df = table_extract(dataframe, _nombre_tabla)

        # Evita modificar accidentalmente el DataFrame original
        df = df.copy()

        # ==========================================================
        # 2) Validación de columnas obligatorias
        # ==========================================================
        # Estas columnas son mínimas para mantener
        # integridad en la tabla de transportistas.
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias "
            f"para {_nombre_tabla}..."
        )

        required_cols = {
            "ShipperID",
            "CompanyName",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) Manejo de valores nulos
        # ==========================================================
        # Si existen nulos:
        # - Se registran en logs
        # - Se rellenan con valores predeterminados
        # ==========================================================
        nulos_totales = df.isnull().sum().sum()

        if nulos_totales > 0:

            log_nulls(df, "antes de la limpieza")

            logger.warning(
                f"Se encontraron {nulos_totales} "
                f"valores nulos en {_nombre_tabla}."
            )

            # Valores semánticos por defecto
            default_values = {

                # Identificadores
                # NOTA:
                # Para IDs es preferible usar 0
                # y no strings como "Unknown".
                "ShipperID": 0,

                # Texto
                "CompanyName": "Unknown",
                "Phone": "NO PHONE",
            }

            # Rellenar valores faltantes
            df = default_nulls(df, default_values)

        else:
            logger.info("No se encontraron valores faltantes.")

        # ==========================================================
        # 4) Definir tipos esperados
        # ==========================================================
        desired_types = {

            # IDs
            "ShipperID": "int64",

            # Texto
            "CompanyName": "string",
            "Phone": "string",
        }

        # ==========================================================
        # 5) Filtrar columnas existentes
        # ==========================================================
        # Evita KeyError si alguna columna
        # no existe en el DataFrame.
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
                "Aplicando conversion de tipos "
                "a las columnas..."
            )

            df = df.astype(filtered_types)

        else:
            logger.warning(
                "No hay columnas válidas para aplicar astype()."
            )

        # ==========================================================
        # 7) Eliminar duplicados
        # ==========================================================
        if df.duplicated().sum() > 0:

            logger.info(
                f"Eliminando filas duplicadas "
                f"en {_nombre_tabla}..."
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
        # 9) Validación de unicidad
        # ==========================================================
        # ShipperID debe ser único porque representa
        # la clave primaria de la tabla.
        # ==========================================================
        if df["ShipperID"].is_unique:

            logger.info(
                "La columna ShipperID es única."
            )

        else:

            logger.warning(
                "La columna ShipperID no es única. "
                "Se recomienda revisar los datos."
            )

        # ==========================================================
        # 10) Resetear índice
        # ==========================================================
        # Importante después de eliminar filas.
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        # ==========================================================
        # Manejo centralizado de errores
        # ==========================================================
        logger.exception(
            f"Error durante la limpieza de "
            f"{_nombre_tabla}: {e}"
        )

        raise