import sqlite3
from datetime import datetime

from common.logger import get_logger

logger = get_logger(__file__)


def register_metadata(
    conn: sqlite3.Connection,
    table_name: str,
    rows_processed: int,
    status: str,
    execution_time: float,
) -> None:
    """
    Registra un registro de auditoría del proceso ETL en la tabla
    'etl_metadata' de la base de datos de metadata.

    Usa SQL nativo (INSERT) en lugar de pandas.to_sql() porque:
    - pandas.to_sql() con conexiones sqlite3 nativas está deprecado
      en pandas >= 2.0 y puede lanzar ValueError.
    - El INSERT directo es más simple, más rápido y sin dependencias
      externas para una operación tan simple como insertar una fila.
    - La tabla se crea automáticamente si no existe (CREATE TABLE
      IF NOT EXISTS), lo que hace la función idempotente.

    Parámetros
    ----------
    conn : sqlite3.Connection
        Conexión activa a la base de datos de metadata.
    table_name : str
        Nombre de la tabla que se procesó.
    rows_processed : int
        Número de filas procesadas. 0 si falló o estaba vacía.
    status : str
        "SUCCESS" o "FAILED".
    execution_time : float
        Tiempo de ejecución en segundos, redondeado a 4 decimales.
    """

    try:

        cursor = conn.cursor()

        # ======================================================
        # CREAR TABLA DE METADATA SI NO EXISTE
        #
        # Se ejecuta en cada llamada pero es idempotente:
        # IF NOT EXISTS garantiza que no falla si ya existe.
        # Esto evita tener que verificar la existencia antes
        # de cada INSERT.
        # ======================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS etl_metadata (
                table_name              TEXT,
                rows_processed          INTEGER,
                status                  TEXT,
                execution_time_seconds  REAL,
                load_timestamp          TEXT
            )
        """)

        # ======================================================
        # INSERTAR REGISTRO DE AUDITORÍA
        #
        # load_timestamp se almacena como TEXT en formato ISO 8601
        # porque SQLite no tiene tipo DATETIME nativo.
        # El formato isoformat() produce: "2024-01-15T10:30:45.123456"
        # que SQLite puede ordenar y comparar correctamente.
        # ======================================================
        cursor.execute(
            """
            INSERT INTO etl_metadata
                (table_name, rows_processed, status,
                 execution_time_seconds, load_timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                table_name,
                rows_processed,
                status,
                execution_time,
                datetime.now().isoformat(),
            ),
        )

        conn.commit()

        logger.info(
            f"Metadata registrada | tabla={table_name} | "
            f"rows={rows_processed} | status={status} | "
            f"time={execution_time}s"
        )

    except Exception as e:
        logger.exception(f"Error registrando metadata para '{table_name}': {e}")
        raise