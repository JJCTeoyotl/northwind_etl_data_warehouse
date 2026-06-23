# ==========================================================
# ARCHIVO: src/gold/load_gold.py
#
# RESPONSABILIDAD:
#   Orquestar la carga de la capa Gold (Data Warehouse)
#   usando DuckDB como motor de base de datos OLAP.
#
# POR QUÉ DuckDB Y NO SQLite:
#   SQLite  → OLTP (transaccional, fila por fila)
#   DuckDB  → OLAP (analítico, columnar)
#
#   DuckDB es el estándar moderno para Data Warehousing
#   embebido porque:
#   - Almacenamiento columnar (consultas agregadas 10-100x
#     más rápidas que SQLite)
#   - Lectura directa de Parquet sin carga previa
#   - SQL analítico completo (window functions, pivot,
#     UNNEST, regexp, etc.)
#   - Exportación nativa a Parquet con COPY
#     (más rápida que pandas.to_parquet)
#   - Misma filosofía que SQLite: sin servidor, un archivo
#
# ESTRATEGIA DE CARGA:
#   Full refresh: DELETE + INSERT en cada ejecución.
#   La capa Silver ya maneja incremental (UPSERT);
#   Gold siempre reconstruye desde Silver.
# ==========================================================

import duckdb
from pathlib import Path

import pandas as pd

from common.logger import get_logger

from config.configure import GOLD_SCHEMA

logger = get_logger(__file__)


# ── Orden en que deben cargarse las tablas ────────────────
# Las dimensiones van PRIMERO porque la tabla de hechos
# (fact_ventas) referencia sus IDs.
# Si DuckDB tuviera FK enforcement, este orden evitaría
# violaciones de integridad referencial.
ORDEN_CARGA = [
    "dim_productos",
    "dim_clientes",
    "dim_empleados",
    "dim_envios",
    "dim_tiempo",
    "fact_ventas",
]


# ==========================================================
# MAPA DE TIPOS DuckDB
# ==========================================================
# DuckDB usa un sistema de tipos más rico que SQLite.
# Mapeamos los tipos del esquema genérico (definido en
# configure.py) a tipos nativos DuckDB para aprovechar
# su motor columnar.
#
# SQLite usa:
#   INTEGER, TEXT, REAL
#
# DuckDB optimiza con:
#   INTEGER → INTEGER (32 bits, suficiente para Northwind)
#   TEXT    → VARCHAR (estándar SQL para texto variable)
#   REAL    → DOUBLE  (precisión doble, mejor para cálculos
#              agregados como SUM(unit_price * quantity))
# ==========================================================
TYPE_MAP = {
    "INTEGER": "INTEGER",
    "TEXT":    "VARCHAR",
    "REAL":    "DOUBLE",
}


def _map_type(sqlite_type: str) -> str:
    """
    Convierte un tipo SQLite a su equivalente DuckDB.

    Ej:
        INTEGER → INTEGER
        TEXT    → VARCHAR
        REAL    → DOUBLE
    """
    base = sqlite_type.replace("PRIMARY KEY", "").strip()
    mapped = TYPE_MAP.get(base, base)
    if "PRIMARY KEY" in sqlite_type:
        mapped += " PRIMARY KEY"
    return mapped


# ==========================================================
# CREACIÓN DE ESQUEMA
# ==========================================================

def create_gold_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """
    Crea las tablas del modelo estrella si no existen.

    Usa CREATE TABLE IF NOT EXISTS para ser idempotente:
    si la tabla ya existe (por una ejecución anterior),
    no la recrea ni lanza error.

    La definición del esquema vive en config/configure.py
    como GOLD_SCHEMA, lo que permite ver toda la estructura
    del DW en un solo lugar.
    """

    for table_name, definition in GOLD_SCHEMA.items():

        column_defs = ", ".join(
            f"{col} {_map_type(dtype)}"
            for col, dtype in definition["columns"]
        )

        sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({column_defs})"

        conn.execute(sql)

        logger.info(f"Tabla asegurada: {table_name}")


# ==========================================================
# LIMPIEZA DE DATOS PREVIOS (FULL REFRESH)
# ==========================================================

def truncate_gold_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """
    Elimina todos los registros de las tablas Gold.

    El orden inverso (hechos → dimensiones) respeta la
    integridad referencial: primero se vacía la tabla que
    tiene claves foráneas (fact_ventas), luego las tablas
    referenciadas (dim_*).
    """

    for table_name in reversed(ORDEN_CARGA):
        conn.execute(f"DELETE FROM {table_name}")
        logger.info(f"Registros eliminados de: {table_name}")


# ==========================================================
# INSERCIÓN DE DATOS
# ==========================================================

def load_gold_tables(
    conn: duckdb.DuckDBPyConnection,
    gold_data: dict[str, pd.DataFrame],
) -> None:
    """
    Inserta los DataFrames transformados en las tablas Gold.

    DuckDB permite pasar DataFrames de pandas directamente
    en una consulta SQL usando el nombre del DataFrame como
    si fuera una tabla temporal.

    Esto es más eficiente que to_sql() de pandas porque
    DuckDB trabaja en memoria columnar y no hace row-by-row
    inserts.
    """

    for table_name in ORDEN_CARGA:

        df = gold_data.get(table_name)

        if df is None:
            logger.warning(
                f"DataFrame no encontrado para {table_name}, "
                f"se omite"
            )
            continue

        # ── DuckDB puede consumir DataFrames de pandas ────
        # La sintaxis INSERT INTO ... SELECT * FROM df
        # funciona porque DuckDB reconoce automáticamente
        # los objetos DataFrame como tablas.
        conn.execute(
            f"INSERT INTO {table_name} SELECT * FROM df"
        )

        logger.info(
            f"{table_name:20s} → {len(df):>6d} filas insertadas"
        )


# ==========================================================
# EXPORTACIÓN A PARQUET
# ==========================================================

def export_gold_to_parquet(
    conn: duckdb.DuckDBPyConnection,
    parquet_path: Path,
) -> None:
    """
    Exporta cada tabla Gold a formato Parquet usando COPY.

    COPY es la instrucción SQL nativa de DuckDB para
    exportación masiva. Es significativamente más rápida
    que pandas.to_parquet() porque:
    - Escribe en columnar directamente desde el almacenamiento
      columnar de DuckDB (sin conversión a row-oriented)
    - Usa múltiples hilos por defecto
    - No necesita pasar por la memoria de Python

    Formato: Parquet con compresión Snappy (estándar de la
    industria: rápido y compatible con Spark, Athena, etc.)
    """

    parquet_path.mkdir(parents=True, exist_ok=True)

    for table_name in ORDEN_CARGA:

        output_file = parquet_path / f"{table_name}.parquet"

        conn.execute(
            f"COPY {table_name} TO '{output_file}' "
            f"(FORMAT PARQUET, CODEC SNAPPY)"
        )

        # ── Verificar filas exportadas ────────────────────
        result = conn.execute(
            f"SELECT COUNT(*) FROM {table_name}"
        ).fetchone()

        row_count = result[0] if result else 0

        logger.info(
            f"Parquet gold exportado: {output_file.name} "
            f"| filas={row_count}"
        )


# ==========================================================
# ORQUESTADOR PRINCIPAL
# ==========================================================

def run_gold_load(
    gold_data: dict[str, pd.DataFrame],
    gold_db_path: Path,
    parquet_gold_path: Path,
) -> None:
    """
    Orquesta la carga completa de la capa Gold.

    Flujo:
    1. Crear directorios si no existen
    2. Conectar a DuckDB (crea el archivo .db si no existe)
    3. Crear/asegurar tablas del modelo estrella
    4. Eliminar datos previos (full refresh)
    5. Insertar datos transformados
    6. Exportar cada tabla a Parquet con COPY
    7. Cerrar conexión

    Parámetros
    ----------
    gold_data : dict[str, pd.DataFrame]
        Diccionario con los DataFrames transformados:
        dim_productos, dim_clientes, dim_empleados,
        dim_envios, dim_tiempo, fact_ventas.
    gold_db_path : Path
        Ruta donde se creará/actualizará el archivo
        northwind_gold.db (formato DuckDB).
    parquet_gold_path : Path
        Directorio donde se exportarán los Parquet Gold.
    """

    logger.info("==========================================")
    logger.info("INICIANDO CARGA GOLD (DATA WAREHOUSE)")
    logger.info("==========================================")

    # ── Asegurar que los directorios existan ─────────────
    gold_db_path.parent.mkdir(parents=True, exist_ok=True)
    parquet_gold_path.mkdir(parents=True, exist_ok=True)

    # ── Conectar a DuckDB ────────────────────────────────
    # DuckDB usa el mismo modelo que SQLite: un archivo .db
    # embebido, sin servidor. Si el archivo no existe,
    # DuckDB lo crea automáticamente.
    conn: duckdb.DuckDBPyConnection | None = None

    try:

        conn = duckdb.connect(str(gold_db_path))

        logger.info(f"Conexión DuckDB → {gold_db_path}")

        create_gold_tables(conn)
        truncate_gold_tables(conn)
        load_gold_tables(conn, gold_data)

        # ── Exportar a Parquet ───────────────────────────
        # Se pasa la conexión (no el dict) para que COPY
        # lea directamente del motor DuckDB.
        export_gold_to_parquet(conn, parquet_gold_path)

        logger.info("==========================================")
        logger.info("CARGA GOLD FINALIZADA")
        logger.info("==========================================")

    except Exception as e:
        logger.exception(f"Error crítico en carga Gold: {e}")
        raise

    finally:
        if conn is not None:
            conn.close()
            logger.info("Conexión DuckDB cerrada correctamente.")
