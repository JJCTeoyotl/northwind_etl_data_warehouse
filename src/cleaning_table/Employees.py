import pandas as pd
from typing import Dict

# ==========================================================
# FUNCIONES REUTILIZABLES DEL PROYECTO
# ==========================================================
from src.funciones import (
    table_extract,
    default_nulls,
    delete_duplicates_row,
    log_nulls,
    conversion_datetime,
    required_columns_function
)

from common.logger import get_logger

# ==========================================================
# LOGGER DEL MÓDULO
# ==========================================================
logger = get_logger(__file__)

# ==========================================================
# NOMBRE DE LA TABLA
# ==========================================================
# Se define como constante para reutilizarla
# fácilmente en logs y evitar hardcode.
# ==========================================================
_nombre_tabla = "Employees"


def cleaning_employees(
    dataframe: Dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Limpieza y normalización de la tabla Employees.
    """

    logger.info(
        f"Limpieza de tabla {_nombre_tabla} iniciada"
    )

    try:

        # ==========================================================
        # 1) EXTRAER DATAFRAME
        # ==========================================================
        # Obtiene únicamente la tabla Employees
        # desde el diccionario general de tablas.
        #
        # dataframe:
        # {
        #     "Customers": df,
        #     "Employees": df,
        #     ...
        # }
        # ==========================================================
        df = table_extract(
            dataframe,
            _nombre_tabla
        )

        # ==========================================================
        # 2) CREAR COPIA SEGURA
        # ==========================================================
        # Evita modificar accidentalmente
        # el DataFrame original fuera de esta función.
        #
        # Esto evita side effects.
        # ==========================================================
        df = df.copy()

        # ==========================================================
        # 3) VALIDAR COLUMNAS OBLIGATORIAS
        # ==========================================================
        # Define las columnas mínimas necesarias
        # para que la tabla tenga sentido.
        #
        # Si falta alguna:
        # -> se lanza excepción
        # -> se detiene el pipeline
        # ==========================================================
        logger.info(
            f"Validacion de columnas obligatorias "
            f"para {_nombre_tabla}..."
        )

        required_cols = {
            "EmployeeID",
            "LastName",
            "FirstName"
        }

        required_columns_function(
            df,
            required_cols
        )

        # ==========================================================
        # 4) DEFINIR TIPOS ESPERADOS
        # ==========================================================
        # Este diccionario representa
        # el contrato esperado de datos.
        #
        # Es MUY importante en ETL profesional.
        #
        # Permite:
        # - validación
        # - tipado consistente
        # - evitar errores silenciosos
        # ==========================================================
        desired_types = {

            # ======================================================
            # INTEGERS
            # ======================================================
            # Int64 de pandas permite valores nulos.
            # int64 normal NO permite NaN.
            # ======================================================
            "EmployeeID": "Int64",
            "ReportsTo": "Int64",

            # ======================================================
            # STRINGS
            # ======================================================
            "LastName": "string",
            "FirstName": "string",
            "Title": "string",
            "TitleOfCourtesy": "string",
            "Address": "string",
            "PostalCode": "string",
            "HomePhone": "string",
            "Extension": "string",
            "Notes": "string",

            # ======================================================
            # DATETIME
            # ======================================================
            "BirthDate": "datetime64[ns]",
            "HireDate": "datetime64[ns]",

            # ======================================================
            # CATEGORY
            # ======================================================
            # category reduce memoria
            # y mejora rendimiento.
            # ======================================================
            "City": "category",
            "Region": "category",
            "Country": "category"
        }

        # ==========================================================
        # 5) CONVERSIÓN DATETIME
        # ==========================================================
        # Convierte únicamente columnas datetime.
        #
        # IMPORTANTE:
        # Se hace separado del astype()
        # para evitar destruir timestamps.
        #
        # Usa:
        # errors='coerce'
        #
        # Lo que convierte fechas inválidas a NaT
        # sin romper el ETL.
        # ==========================================================
        df = conversion_datetime(
            df,
            desired_types
        )

        # ==========================================================
        # 6) MANEJO DE NULOS
        # ==========================================================
        # Primero se detectan nulos.
        #
        # Luego:
        # - se registran en logs
        # - se reemplazan por defaults
        # ==========================================================
        if df.isnull().sum().sum() > 0:

            # ======================================================
            # LOG DE NULOS ANTES DE LIMPIEZA
            # ======================================================
            log_nulls(
                df,
                "antes de la limpieza"
            )

            logger.info(
                "Rellenando valores faltantes "
                "con valores predeterminados..."
            )

            # ======================================================
            # VALORES DEFAULT
            # ======================================================
            # Solo columnas NO datetime.
            #
            # Las fechas deben quedarse como NaT
            # si no existen.
            # ======================================================
            default_values = {

                # STRINGS
                "LastName": "Unknown",
                "FirstName": "Unknown",
                "Title": "Unknown",
                "TitleOfCourtesy": "Unknown",
                "Address": "Unknown",
                "PostalCode": "00000",
                "HomePhone": "NO PHONE",
                "Extension": "NO EXT",
                "Notes": "",

                # CATEGORY
                "City": "Unknown",
                "Region": "Unknown",
                "Country": "Unknown",

                # INTEGER
                "ReportsTo": 0
            }

            # ======================================================
            # REEMPLAZAR NULOS
            # ======================================================
            df = default_nulls(
                df,
                default_values
            )

        else:

            logger.info(
                "No se encontraron valores faltantes."
            )

        # ==========================================================
        # 7) EXCLUIR DATETIME DE ASTYPE()
        # ==========================================================
        # CRÍTICO:
        #
        # NO debemos volver a convertir
        # columnas datetime.
        #
        # Porque:
        # - puede destruir fechas
        # - generar strings accidentales
        # - producir NaT masivos
        # ==========================================================
        non_datetime_types = {

            column: dtype

            for column, dtype
            in desired_types.items()

            if (
                column in df.columns
                and "datetime" not in str(dtype)
            )
        }

        # ==========================================================
        # 8) CONVERSIÓN DE TIPOS RESTANTES
        # ==========================================================
        # Ahora sí:
        # - strings
        # - integers
        # - category
        #
        # Pero NO datetime.
        # ==========================================================
        if non_datetime_types:

            logger.info(
                "Aplicando conversion de tipos "
                "a columnas no datetime..."
            )

            df = df.astype(
                non_datetime_types
            )

        else:

            logger.warning(
                "No hay columnas válidas "
                "para astype()."
            )

        # ==========================================================
        # 9) ELIMINAR DUPLICADOS
        # ==========================================================
        # Verifica si existen duplicados.
        #
        # Solo ejecuta limpieza
        # si realmente existen.
        # ==========================================================
        if df.duplicated().sum() > 0:

            df = delete_duplicates_row(df)

        else:

            logger.info(
                "No se encontraron filas duplicadas."
            )

        # ==========================================================
        # 10) VALIDACIÓN FINAL
        # ==========================================================
        # Permite auditar:
        # - qué quedó limpio
        # - qué nulos permanecen
        # ==========================================================
        log_nulls(
            df,
            "despues de la limpieza"
        )

        # ==========================================================
        # 11) RESETEAR ÍNDICE
        # ==========================================================
        # Muy importante después de:
        # - eliminar filas
        # - filtrar datos
        # - eliminar duplicados
        # ==========================================================
        df = df.reset_index(drop=True)

        logger.info(
            f"Limpieza de tabla {_nombre_tabla} finalizada"
        )

        return df

    except Exception as e:

        # ==========================================================
        # MANEJO DE ERRORES
        # ==========================================================
        # logger.exception():
        # - registra mensaje
        # - registra traceback completo
        # ==========================================================
        logger.exception(
            f"Error durante la limpieza "
            f"de la tabla {_nombre_tabla}: {e}"
        )

        raise