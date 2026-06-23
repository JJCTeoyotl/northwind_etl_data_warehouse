import pandas as pd
from typing import Dict

# ==========================================================
# Import explícito de funciones reutilizables
# ==========================================================
from src.funciones import (
    table_extract,
    log_nulls,
    required_columns_function,
)

from common.logger import get_logger

logger = get_logger(__file__)

# ==========================================================
# Nombre de la tabla objetivo
# ==========================================================
_nombre_tabla = "Regions"


def cleaning_regions(dataframe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Limpieza y validación de la tabla Regions.

    ==========================================================
    FLUJO GENERAL DEL PROCESO
    ==========================================================

    1) Extraer DataFrame
    2) Validar columnas obligatorias
    3) Detectar nulos
    4) Imputar RegionDescription usando RegionID
    5) Validar integridad del catálogo
    6) Convertir tipos de datos
    7) Validación final
    8) Resetear índice

    ==========================================================
    PARTICULARIDADES DE ESTA TABLA
    ==========================================================

    Esta tabla funciona como un catálogo maestro.

    Debido a eso:
    - NO se eliminan duplicados automáticamente.
    - NO se rellenan nulos genéricos tipo "Unknown".
    - La validación de negocio es estricta.
    - Se valida el conjunto exacto de regiones esperadas.

    ==========================================================
    DECISIONES IMPORTANTES DE DISEÑO
    ==========================================================

    - Se usa copy() para evitar modificar el DataFrame original.
    - logger.exception() preserva traceback completo.
    - Las validaciones críticas generan excepciones.
    - La imputación depende del mapeo RegionID -> RegionDescription.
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
        # Estas columnas son esenciales para mantener
        # integridad en el catálogo de regiones.
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias "
            f"para {_nombre_tabla}..."
        )

        required_cols = {
            "RegionID",
            "RegionDescription",
        }

        required_columns_function(df, required_cols)

        # ==========================================================
        # 3) Validación inicial de nulos
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            log_nulls(df, "antes de la limpieza")

            logger.warning(
                f"Se detectaron valores nulos en "
                f"la tabla {_nombre_tabla}."
            )

        else:
            logger.info("No se encontraron valores faltantes.")

        # ==========================================================
        # 4) Imputación dirigida de RegionDescription
        # ==========================================================
        # Para esta tabla NO se usan valores genéricos.
        #
        # Se utiliza el RegionID como referencia para
        # reconstruir descripciones faltantes.
        # ==========================================================
        dict_region_id = {
            1: "Eastern",
            2: "Western",
            3: "Northern",
            4: "Southern",
        }

        # Solo imputar si existen nulos
        if df["RegionDescription"].isnull().any():

            logger.warning(
                "Imputando RegionDescription "
                "a partir de RegionID..."
            )

            df["RegionDescription"] = (
                df["RegionDescription"]
                .fillna(
                    df["RegionID"].map(dict_region_id)
                )
            )

        # ==========================================================
        # 5) Validación crítica posterior a imputación
        # ==========================================================
        # Si aún existen nulos:
        # el catálogo queda inválido.
        # ==========================================================
        if (
            df["RegionDescription"].isnull().any()
            or
            df["RegionID"].isnull().any()
        ):

            logger.error(
                "Persisten nulos en campos críticos "
                "después de la imputación."
            )

            raise ValueError(
                "Nulos detectados en RegionID o "
                "RegionDescription."
            )

        # ==========================================================
        # 6) Validación de unicidad
        # ==========================================================
        # Un catálogo maestro NO debe contener:
        # - IDs repetidos
        # - descripciones repetidas
        # ==========================================================
        assert (
            df["RegionID"].is_unique
        ), "RegionID contiene duplicados"

        assert (
            df["RegionDescription"].is_unique
        ), "RegionDescription contiene duplicados"

        # ==========================================================
        # 7) Validación del catálogo esperado
        # ==========================================================
        # Se valida:
        # - cantidad exacta de regiones
        # - nombres esperados
        # ==========================================================
        expected_regions = {
            "Northern",
            "Southern",
            "Eastern",
            "Western",
        }

        if (
            set(df["RegionDescription"].tolist())
            != expected_regions
            or
            len(df) != 4
        ):

            logger.error(
                "El catálogo de regiones no coincide "
                "con los valores esperados."
            )

            raise ValueError(
                "Cantidad o nombres de regiones inválidos."
            )

        # ==========================================================
        # 8) Conversión de tipos
        # ==========================================================
        # Se ejecuta AL FINAL para asegurar que:
        # - las imputaciones ya ocurrieron
        # - las validaciones ya pasaron
        # ==========================================================
        logger.info(
            f"Convirtiendo tipos de datos "
            f"para {_nombre_tabla}..."
        )

        df = df.astype({
            "RegionID": "Int64",
            "RegionDescription": "string",
        })

        # ==========================================================
        # 9) Validación final de nulos
        # ==========================================================
        log_nulls(df, "despues de la limpieza")

        # ==========================================================
        # 10) Resetear índice
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(
            "Validación y limpieza de Regions "
            "completada correctamente."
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