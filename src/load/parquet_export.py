# ==========================================================
# ARCHIVO: src/load/parquet_export.py
#
# RESPONSABILIDAD:
#   Exportar un DataFrame a formato Parquet en disco.
#
# QUÉ ES PARQUET:
#   Formato de archivo columnar de código abierto creado
#   por Apache. Es el estándar de la industria en Data
#   Engineering porque:
#   - Almacena datos por columna (no por fila como CSV)
#   - Preserva los tipos de datos exactos del DataFrame
#   - Aplica compresión eficiente (snappy por defecto)
#   - Es compatible con Spark, DuckDB, Athena, BigQuery,
#     Power BI, Pandas y prácticamente todo el ecosistema
#     de datos moderno
#
# POR QUÉ SE EXPORTA INCLUSO PARA TABLAS VACÍAS:
#   Un archivo .parquet vacío contiene el esquema (nombres
#   y tipos de columnas) aunque no tenga filas. Esto
#   permite que herramientas downstream sepan qué estructura
#   esperar, y evita errores de "archivo no encontrado"
#   en pipelines que consumen estos archivos.
# ==========================================================

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from common.logger import get_logger

logger = get_logger(__file__)


def export_to_parquet(
    df: pd.DataFrame,
    table_name: str,
    parquet_path: Path,
) -> None:
    """
    Exporta un DataFrame a un archivo Parquet con compresión snappy.

    Maneja correctamente DataFrames vacíos: genera el archivo
    con el esquema correcto (columnas y tipos) aunque no haya filas.
    Esto es necesario para tablas como CustomerCustomerDemo y
    CustomerDemographics que en Northwind no tienen datos.

    Parámetros
    ----------
    df : pd.DataFrame
        DataFrame a exportar. Puede estar vacío.
    table_name : str
        Nombre de la tabla. Se usa para nombrar el archivo:
        {table_name}.parquet
    parquet_path : Path
        Directorio donde se guardará el archivo.
        Se crea automáticamente si no existe.

    Archivo generado
    ----------------
    data/parquet/{table_name}.parquet

    Compresión
    ----------
    snappy: algoritmo de compresión rápido desarrollado por
    Google. Prioriza velocidad sobre ratio de compresión.
    Es el estándar más usado en Data Engineering porque
    ofrece un buen balance entre tamaño y velocidad de
    lectura/escritura. Compatible con Spark, Athena,
    Databricks y la mayoría de herramientas cloud.
    """

    logger.info(f"Exportando '{table_name}' a Parquet | filas={len(df)}")

    try:

        # ======================================================
        # CREAR DIRECTORIO SI NO EXISTE
        # ======================================================
        parquet_path.mkdir(parents=True, exist_ok=True)

        output_file = parquet_path / f"{table_name}.parquet"

        # ======================================================
        # MANEJO DE DATAFRAMES VACÍOS
        #
        # pyarrow puede tener problemas al convertir tipos
        # pandas nullable (Int64, string) en DataFrames sin
        # filas porque no puede inferir el tipo Arrow correcto
        # desde un array vacío con esos tipos especiales.
        #
        # Solución: convertir el esquema pandas a Arrow
        # explícitamente usando pa.Schema.from_pandas(),
        # luego crear una tabla Arrow vacía con ese esquema
        # y escribirla directamente con pyarrow.parquet.
        #
        # Esto garantiza que el archivo .parquet tenga el
        # esquema correcto aunque no tenga filas.
        # ======================================================
        if df.empty:
            logger.info(
                f"DataFrame vacío para '{table_name}'. "
                f"Generando Parquet con esquema vacío."
            )

            # Convertir esquema pandas → Arrow
            # preserve_index=False evita agregar columna __index_level_0__
            arrow_schema = pa.Schema.from_pandas(df, preserve_index=False)

            # Crear tabla Arrow vacía con el esquema correcto
            empty_table = arrow_schema.empty_table()

            # Escribir con pyarrow directamente para control total
            pq.write_table(
                empty_table,
                output_file,
                compression="snappy",
            )

            logger.info(f"Parquet vacío generado: {output_file}")
            return

        # ======================================================
        # EXPORTAR DATAFRAME CON DATOS
        #
        # engine="pyarrow" → usa Apache Arrow como backend,
        #   que es el más robusto y compatible.
        # compression="snappy" → compresión rápida estándar.
        # index=False → no guarda el índice de pandas,
        #   que es un número de fila sin valor semántico.
        # ======================================================
        df.to_parquet(
            output_file,
            engine="pyarrow",
            compression="snappy",
            index=False,
        )

        logger.info(f"Parquet generado: {output_file}")

    except Exception as e:
        logger.exception(
            f"Error exportando Parquet de '{table_name}': {e}"
        )
        raise
