# ==========================================================
# ARCHIVO: src/load/orquesta_load.py
#
# RESPONSABILIDAD:
#   Director del proceso de carga ETL. Coordina en orden:
#   1. Carga incremental en SQLite (UPSERT o append)
#   2. Exportación a Parquet
#   3. Registro de metadata de auditoría
#
# DISEÑO:
#   - Cada tabla se procesa de forma independiente.
#   - Un error en una tabla NO detiene el pipeline;
#     se registra como FAILED en metadata y se continúa.
#   - Las conexiones SQLite se cierran siempre en `finally`,
#     incluso si ocurre una excepción no capturada.
# ==========================================================

import time
import sqlite3
import pandas as pd

from typing import Dict

from common.logger import get_logger

from config.configure import (
    CLEAN_DATA,
    PARQUET_DATA,
    METADATA_LOAD,
    PRIMARY_KEYS,
)

from src.load.sqlite_incremental import incremental_load_sqlite
from src.load.parquet_export import export_to_parquet
from src.load.metadata import register_metadata

logger = get_logger(__file__)


def run_load_pipeline(
    tables: Dict[str, pd.DataFrame]
) -> None:
    """
    Orquesta el proceso completo de carga ETL para todas las tablas.

    Parámetros
    ----------
    tables : Dict[str, pd.DataFrame]
        Diccionario con nombre de tabla como clave y DataFrame
        limpio como valor. Puede incluir DataFrames vacíos
        (tablas sin datos en la fuente), que se procesan igual
        para garantizar que la estructura exista en destino.

    Flujo por tabla
    ---------------
    1. Buscar si la tabla tiene PRIMARY KEY definida en configure.py
    2a. Con PK  → carga incremental UPSERT (insert o update)
    2b. Sin PK  → append controlado (no destruye datos previos)
    3. Exportar a Parquet (incluso si está vacía)
    4. Registrar metadata con estado SUCCESS o FAILED
    """

    logger.info("==========================================")
    logger.info("INICIANDO LOAD PIPELINE")
    logger.info("==========================================")

    # ======================================================
    # CREAR DIRECTORIOS SI NO EXISTEN
    #
    # parents=True  → crea carpetas intermedias si faltan
    # exist_ok=True → no lanza error si ya existen
    # ======================================================
    CLEAN_DATA.mkdir(parents=True, exist_ok=True)
    PARQUET_DATA.mkdir(parents=True, exist_ok=True)
    METADATA_LOAD.mkdir(parents=True, exist_ok=True)

    # ======================================================
    # RUTAS DE LAS BASES DE DATOS SQLITE
    #
    # output_db   → almacena los datos limpios del ETL
    # metadata_db → almacena el historial de ejecuciones
    #               (auditoría: qué tabla, cuándo, cuántas
    #                filas, si fue exitoso o falló)
    # ======================================================
    output_db   = CLEAN_DATA   / "northwind_clean.db"
    metadata_db = METADATA_LOAD / "etl_metadata.db"

    # ======================================================
    # ABRIR CONEXIONES Y PROCESAR TABLAS
    #
    # Las conexiones se abren DENTRO del bloque try para
    # que el finally las cierre siempre, incluso si una
    # de las dos conexiones falla al abrirse.
    #
    # Si output_conn se abre bien pero metadata_conn falla,
    # el finally cierra output_conn correctamente.
    #
    # Se inicializan a None para que el finally pueda
    # verificar cuáles llegaron a abrirse antes de cerrar.
    # ======================================================
    output_conn   = None
    metadata_conn = None

    try:

        output_conn   = sqlite3.connect(output_db)
        metadata_conn = sqlite3.connect(metadata_db)

        logger.info(f"Conexión SQLite OUTPUT   → {output_db}")
        logger.info(f"Conexión SQLite METADATA → {metadata_db}")

        for table_name, df in tables.items():

            logger.info("--------------------------------------")
            logger.info(f"Procesando tabla: {table_name}")
            logger.info(f"Filas recibidas : {len(df)}")
            logger.info("--------------------------------------")

            start_time = time.time()

            try:

                # ==========================================
                # PASO 1 — BUSCAR PRIMARY KEYS
                #
                # PRIMARY_KEYS es un dict definido en
                # configure.py que mapea nombre de tabla
                # a lista de columnas que forman su PK.
                #
                # .get() retorna None si la tabla no está
                # en el dict (tablas sin PK conocida).
                # ==========================================
                primary_keys = PRIMARY_KEYS.get(table_name)

                # ==========================================
                # PASO 2 — DECIDIR ESTRATEGIA DE CARGA
                #
                # CON PRIMARY KEY → UPSERT incremental
                #   Permite re-ejecutar el ETL sin duplicar
                #   datos. Si el registro ya existe lo
                #   actualiza; si no existe lo inserta.
                #   Funciona también con DataFrames vacíos:
                #   crea la tabla en SQLite sin insertar filas.
                #
                # SIN PRIMARY KEY → append controlado
                #   Tablas como CustomerCustomerDemo y
                #   CustomerDemographics no tienen PK
                #   definida en configure.py.
                #   Se usa if_exists="append" para NO
                #   destruir datos previos en cada ejecución.
                #   Si la tabla está vacía, to_sql con
                #   if_exists="append" crea la estructura
                #   sin insertar filas.
                # ==========================================

                if primary_keys:

                    logger.info(
                        f"Estrategia: UPSERT incremental | "
                        f"PK: {primary_keys}"
                    )

                    # Delega toda la lógica de UPSERT a
                    # sqlite_incremental.py, que maneja:
                    # - creación de tabla con PK si no existe
                    # - conversión de datetime a TEXT
                    # - eliminación de columnas BLOB
                    # - construcción dinámica del SQL UPSERT
                    # - rollback automático si falla
                    incremental_load_sqlite(
                        conn=output_conn,
                        table_name=table_name,
                        df=df,
                        primary_keys=primary_keys,
                    )

                else:

                    # ======================================
                    # CARGA SIN PK — APPEND CONTROLADO
                    #
                    # if_exists="append" significa:
                    #   - Si la tabla NO existe → la crea
                    #   - Si la tabla SÍ existe → agrega filas
                    #
                    # NO usamos "replace" porque destruiría
                    # todos los datos previos en cada
                    # ejecución del ETL, perdiendo el
                    # historial acumulado.
                    #
                    # Para DataFrames vacíos, to_sql con
                    # append crea la tabla vacía si no
                    # existía, o no hace nada si ya existe.
                    # ======================================
                    logger.warning(
                        f"Estrategia: append (sin PK definida) | "
                        f"Tabla: {table_name}"
                    )

                    df.to_sql(
                        name=table_name,
                        con=output_conn,
                        if_exists="append",
                        index=False,
                    )

                    logger.info(
                        f"Tabla {table_name} cargada con append."
                    )

                # ==========================================
                # PASO 3 — EXPORTAR A PARQUET
                #
                # Se exporta SIEMPRE, incluso si el
                # DataFrame está vacío. Esto garantiza que
                # el archivo .parquet exista en disco con
                # el esquema correcto (columnas y tipos),
                # lo que permite que herramientas como
                # DuckDB, Spark o Power BI puedan leer
                # la estructura aunque no haya datos.
                # ==========================================
                export_to_parquet(
                    df=df,
                    table_name=table_name,
                    parquet_path=PARQUET_DATA,
                )

                # ==========================================
                # PASO 4 — REGISTRAR METADATA
                #
                # execution_time mide el tiempo total de
                # los pasos 2 y 3 para esta tabla.
                # rows_processed = 0 para tablas vacías,
                # lo que es correcto y auditable.
                # ==========================================
                execution_time = round(time.time() - start_time, 4)

                register_metadata(
                    conn=metadata_conn,
                    table_name=table_name,
                    rows_processed=len(df),
                    status="SUCCESS",
                    execution_time=execution_time,
                )

                logger.info(
                    f"✓ {table_name} procesada | "
                    f"filas={len(df)} | "
                    f"tiempo={execution_time}s"
                )

            except Exception as e:

                # ==========================================
                # MANEJO DE ERROR POR TABLA
                #
                # El error se registra en logs con traceback
                # completo (logger.exception) y en metadata
                # con status="FAILED".
                #
                # NO se relanza la excepción aquí para que
                # el pipeline continúe con la siguiente
                # tabla. El pipeline completo solo falla
                # si hay un error fuera del bucle (ej.
                # fallo al abrir la conexión SQLite).
                # ==========================================
                logger.exception(
                    f"✗ Error procesando tabla {table_name}: {e}"
                )

                execution_time = round(time.time() - start_time, 4)

                try:
                    register_metadata(
                        conn=metadata_conn,
                        table_name=table_name,
                        rows_processed=0,
                        status="FAILED",
                        execution_time=execution_time,
                    )
                except Exception as meta_err:
                    logger.exception(
                        f"Error registrando metadata de fallo "
                        f"para {table_name}: {meta_err}"
                    )

        logger.info("==========================================")
        logger.info("LOAD PIPELINE FINALIZADO")
        logger.info("==========================================")

    finally:

        # ======================================================
        # CERRAR CONEXIONES — BLOQUE FINALLY
        #
        # finally se ejecuta SIEMPRE: tanto si el bucle
        # terminó normalmente como si ocurrió una excepción
        # no capturada (ej. fallo al abrir metadata_conn).
        #
        # Se verifica que cada conexión no sea None antes de
        # cerrarla, porque si sqlite3.connect() falló la
        # variable quedó como None y llamar .close() sobre
        # None lanzaría AttributeError.
        #
        # Cerrar conexiones SQLite es crítico:
        # - Libera el lock sobre el archivo .db
        # - Garantiza que el último commit quedó en disco
        # - Evita corrupción del archivo si el proceso
        #   termina abruptamente
        # ======================================================
        if output_conn is not None:
            output_conn.close()
        if metadata_conn is not None:
            metadata_conn.close()
        logger.info("Conexiones SQLite cerradas correctamente.")
