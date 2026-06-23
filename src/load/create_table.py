# ==========================================================
# ARCHIVO: src/load/create_table.py
#
# RESPONSABILIDAD:
#   Crear tablas SQLite dinámicamente con PRIMARY KEY real.
#
# POR QUÉ ES NECESARIO ESTE MÓDULO:
#   pandas df.to_sql() crea tablas pero NO define PRIMARY
#   KEY. Sin PRIMARY KEY, SQLite no puede ejecutar la
#   cláusula ON CONFLICT (...) que necesita el UPSERT.
#   Por eso se crea la tabla manualmente con la estructura
#   correcta antes de insertar cualquier dato.
# ==========================================================

import sqlite3
import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def pandas_to_sqlite_type(dtype) -> str:
    """
    Convierte un dtype de pandas al tipo de almacenamiento
    equivalente en SQLite.

    SQLite usa un sistema de tipos llamado "type affinity"
    con solo 5 tipos de almacenamiento:
        NULL, INTEGER, REAL, TEXT, BLOB

    Mapeo aplicado
    --------------
    int64 / Int64 / int32  → INTEGER
        Los enteros pandas (con o sin soporte de nulos)
        se mapean a INTEGER. SQLite almacena enteros de
        1 a 8 bytes según el valor.

    float64 / float32      → REAL
        Los decimales se almacenan como punto flotante
        de 8 bytes (IEEE 754).

    datetime64[ns]         → TEXT
        SQLite no tiene tipo DATETIME nativo. Las fechas
        se almacenan como texto ISO 8601:
        "2024-01-15 10:30:00". SQLite puede ordenar y
        comparar fechas en este formato correctamente.

    bool                   → INTEGER
        Los booleanos se almacenan como 0 (False) o 1 (True).
        SQLite no tiene tipo BOOLEAN nativo.

    string / object /
    category / otros       → TEXT
        Todo lo demás se almacena como texto.

    Parámetros
    ----------
    dtype : dtype de pandas
        El tipo de datos de una columna del DataFrame.

    Retorna
    -------
    str
        Tipo SQLite como string: "INTEGER", "REAL" o "TEXT".
    """
    dtype_str = str(dtype).lower()

    if "int" in dtype_str:
        return "INTEGER"
    elif "float" in dtype_str:
        return "REAL"
    elif "datetime" in dtype_str:
        return "TEXT"
    elif "bool" in dtype_str:
        return "INTEGER"
    else:
        return "TEXT"


def create_table_sqlite(
    conn: sqlite3.Connection,
    table_name: str,
    df: pd.DataFrame,
    primary_keys: list,
) -> None:
    """
    Crea una tabla en SQLite con PRIMARY KEY definida.

    La tabla se crea usando CREATE TABLE IF NOT EXISTS,
    lo que significa que si ya existe no hace nada y no
    lanza error. Esto hace la función idempotente: se
    puede llamar múltiples veces sin efectos secundarios.

    El esquema (columnas y tipos) se infiere dinámicamente
    del DataFrame recibido. Las columnas BLOB deben
    eliminarse del DataFrame ANTES de llamar a esta función
    (esto lo hace sqlite_incremental.py).

    Parámetros
    ----------
    conn : sqlite3.Connection
        Conexión activa a la base de datos SQLite.
    table_name : str
        Nombre de la tabla a crear.
    df : pd.DataFrame
        DataFrame cuyas columnas y tipos definen el esquema.
        No debe contener columnas BLOB.
    primary_keys : list
        Lista de columnas que forman la PRIMARY KEY.
        Pueden ser una o varias columnas (PK compuesta).

    Ejemplo de SQL generado para Orders
    ------------------------------------
    CREATE TABLE IF NOT EXISTS "Orders" (
        "OrderID"       INTEGER,
        "CustomerID"    TEXT,
        "EmployeeID"    INTEGER,
        "OrderDate"     TEXT,
        "RequiredDate"  TEXT,
        "ShippedDate"   TEXT,
        "ShipVia"       INTEGER,
        "Freight"       REAL,
        "ShipName"      TEXT,
        "ShipAddress"   TEXT,
        "ShipCity"      TEXT,
        "ShipRegion"    TEXT,
        "ShipPostalCode" TEXT,
        "ShipCountry"   TEXT,
        PRIMARY KEY ("OrderID")
    )

    Ejemplo de SQL generado para EmployeeTerritories (PK compuesta)
    ----------------------------------------------------------------
    CREATE TABLE IF NOT EXISTS "EmployeeTerritories" (
        "EmployeeID"  INTEGER,
        "TerritoryID" TEXT,
        PRIMARY KEY ("EmployeeID", "TerritoryID")
    )
    """

    logger.info(f"Creando estructura SQLite para '{table_name}'...")

    cursor = conn.cursor()

    # ======================================================
    # CONSTRUIR DEFINICIONES DE COLUMNAS
    #
    # Para cada columna del DataFrame se genera una línea:
    #   "NombreColumna" TIPO_SQLITE
    #
    # Las comillas dobles alrededor del nombre permiten
    # usar nombres con espacios o palabras reservadas de SQL
    # (aunque en este proyecto no hay, es buena práctica).
    # ======================================================
    column_definitions = []

    for column in df.columns:
        sqlite_type = pandas_to_sqlite_type(df[column].dtype)
        column_definitions.append(f'"{column}" {sqlite_type}')

    # ======================================================
    # CONSTRUIR CLÁUSULA PRIMARY KEY
    #
    # Para PK simple:    PRIMARY KEY ("OrderID")
    # Para PK compuesta: PRIMARY KEY ("EmployeeID", "TerritoryID")
    #
    # La PK compuesta garantiza que la combinación de
    # valores sea única, no cada columna por separado.
    # ======================================================
    pk_sql = ", ".join(f'"{pk}"' for pk in primary_keys)

    # ======================================================
    # CONSTRUIR Y EJECUTAR CREATE TABLE
    # ======================================================
    create_query = f"""
        CREATE TABLE IF NOT EXISTS "{table_name}" (
            {", ".join(column_definitions)},
            PRIMARY KEY ({pk_sql})
        )
    """

    cursor.execute(create_query)
    conn.commit()

    logger.info(
        f"Tabla '{table_name}' lista en SQLite | "
        f"columnas={len(df.columns)} | PK={primary_keys}"
    )
