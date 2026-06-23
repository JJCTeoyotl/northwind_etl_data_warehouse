# ==========================================================
# ARCHIVO: src/load/sqlite_incremental.py
#
# RESPONSABILIDAD:
#   Ejecutar la carga incremental (UPSERT) de un DataFrame
#   en una tabla SQLite con PRIMARY KEY definida.
#
# QUÉ ES UN UPSERT:
#   "Update or Insert" — si el registro ya existe en la
#   tabla (misma PK) lo actualiza con los nuevos valores;
#   si no existe lo inserta como fila nueva.
#   Esto permite re-ejecutar el ETL sin duplicar datos.
#
# POR QUÉ SQLITE NECESITA PREPARACIÓN ESPECIAL:
#   SQLite no tiene tipo DATETIME nativo → fechas se
#   almacenan como TEXT en formato ISO 8601.
#   SQLite no puede hacer UPSERT sin PRIMARY KEY definida
#   en la tabla → se crea la tabla con PK antes del insert.
# ==========================================================

import sqlite3
import pandas as pd

from common.logger import get_logger
from src.load.create_table import create_table_sqlite

logger = get_logger(__file__)


def incremental_load_sqlite(
    conn: sqlite3.Connection,
    table_name: str,
    df: pd.DataFrame,
    primary_keys: list,
) -> None:
    """
    Carga incremental (UPSERT) de un DataFrame en SQLite.

    Parámetros
    ----------
    conn : sqlite3.Connection
        Conexión activa a la base de datos SQLite de destino.
    table_name : str
        Nombre exacto de la tabla en SQLite.
    df : pd.DataFrame
        DataFrame limpio a cargar. Puede estar vacío;
        en ese caso se garantiza que la tabla exista
        en SQLite con la estructura correcta.
    primary_keys : list
        Lista de columnas que forman la PRIMARY KEY.
        Ejemplo: ["OrderID"] o ["EmployeeID", "TerritoryID"]

    Flujo interno
    -------------
    1. Verificar si la tabla existe en SQLite
    2. Crear tabla con PK si no existe
    3. Copiar DataFrame para no modificar el original
    4. Eliminar columnas BLOB (Picture, Photo)
    5. Convertir columnas datetime a TEXT (limitación SQLite)
    6. Si el DataFrame está vacío → salir (tabla ya creada)
    7. Construir SQL UPSERT dinámico según las columnas
    8. Ejecutar UPSERT con executemany()
    9. commit() o rollback() según resultado
    """

    logger.info(f"Carga incremental iniciada para: {table_name}")

    try:

        cursor = conn.cursor()

        # ==================================================
        # PASO 1 — VERIFICAR EXISTENCIA DE LA TABLA
        #
        # sqlite_master es la tabla interna de SQLite que
        # actúa como catálogo: contiene el nombre y
        # definición de todas las tablas, índices y vistas.
        #
        # Se consulta con parámetro posicional (?) en lugar
        # de f-string para evitar inyección SQL, aunque
        # table_name viene de código interno controlado.
        # ==================================================
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table_name,),
        )
        table_exists = cursor.fetchone() is not None

        # ==================================================
        # PASO 2 — CREAR TABLA SI NO EXISTE
        #
        # Se crea ANTES de procesar el DataFrame para
        # garantizar que la estructura exista en SQLite
        # incluso si el DataFrame está vacío.
        #
        # IMPORTANTE: se pasa df (el original sin modificar)
        # para que create_table_sqlite vea todas las columnas
        # incluyendo BLOBs, y luego las excluimos del df_work.
        # La tabla se crea sin columnas BLOB porque
        # create_table_sqlite recibe df_work (ya sin BLOBs).
        # ==================================================
        if not table_exists:
            logger.info(f"Tabla '{table_name}' no existe → creando estructura.")

            # Preparar el df de referencia para la creación:
            # eliminar BLOBs primero para que la tabla SQLite
            # no incluya columnas que nunca se van a llenar.
            df_schema = df.copy()

            blob_columns = ["Picture", "Photo"]
            blobs_in_schema = [c for c in blob_columns if c in df_schema.columns]
            if blobs_in_schema:
                df_schema = df_schema.drop(columns=blobs_in_schema)

            create_table_sqlite(
                conn=conn,
                table_name=table_name,
                df=df_schema,
                primary_keys=primary_keys,
            )

        # ==================================================
        # PASO 3 — COPIA DE TRABAJO DEL DATAFRAME
        #
        # Se trabaja sobre una copia para no modificar el
        # DataFrame original que se usará después para
        # exportar a Parquet (con tipos datetime reales).
        # ==================================================
        df_work = df.copy()

        # ==================================================
        # PASO 4 — ELIMINAR COLUMNAS BLOB
        #
        # Las columnas binarias (imágenes) se excluyen porque:
        # - No aportan valor analítico
        # - Aumentan el tamaño de la base de datos
        # - Pueden causar errores en la serialización
        #
        # Northwind tiene: Categories.Picture, Employees.Photo
        # ==================================================
        blob_columns = ["Picture", "Photo"]
        existing_blobs = [c for c in blob_columns if c in df_work.columns]

        if existing_blobs:
            logger.warning(
                f"Eliminando columnas BLOB de '{table_name}': {existing_blobs}"
            )
            df_work = df_work.drop(columns=existing_blobs)

        # ==================================================
        # PASO 5 — CONVERTIR DATETIME A TEXT
        #
        # SQLite no tiene tipo DATETIME nativo. Internamente
        # almacena fechas como TEXT, INTEGER o REAL.
        # Convertimos a string ISO 8601 para que SQLite las
        # almacene como texto legible: "2024-01-15 10:30:00".
        #
        # Esta conversión SOLO afecta a df_work (la copia
        # para SQLite). El df original conserva datetime64
        # para que el Parquet exportado tenga tipos correctos.
        #
        # NaT (Not a Time, equivalente a NULL en fechas)
        # se convierte a la cadena "NaT". Se reemplaza por
        # None para que SQLite lo almacene como NULL real.
        # ==================================================
        datetime_cols = df_work.select_dtypes(
            include=["datetime64[ns]", "datetime64[ns, UTC]"]
        ).columns.tolist()

        for col in datetime_cols:
            logger.info(f"Convirtiendo datetime → TEXT: '{col}'")
            df_work[col] = (
                df_work[col]
                .astype(str)
                .replace("NaT", None)
            )

        # ==================================================
        # PASO 6 — SALIDA ANTICIPADA SI ESTÁ VACÍO
        #
        # Si el DataFrame no tiene filas (tabla vacía en
        # la fuente), no hay nada que insertar. La tabla
        # ya fue creada en el paso 2, así que la estructura
        # existe en SQLite. Se sale sin error.
        # ==================================================
        if df_work.empty:
            logger.info(
                f"DataFrame vacío para '{table_name}'. "
                f"Tabla creada en SQLite sin filas."
            )
            return

        # ==================================================
        # PASO 7 — CONSTRUIR SQL UPSERT DINÁMICO
        #
        # El SQL se construye en tiempo de ejecución porque
        # cada tabla tiene columnas diferentes.
        #
        # Componentes del SQL:
        #
        #   columns_sql  → lista de columnas entre comillas
        #                  '"OrderID", "CustomerID", ...'
        #
        #   placeholders → un '?' por columna
        #                  '?, ?, ?, ...'
        #                  Los '?' son marcadores seguros:
        #                  sqlite3 los reemplaza con los
        #                  valores reales al ejecutar,
        #                  previniendo inyección SQL.
        #
        #   pk_sql       → columnas PK entre comillas
        #                  '"OrderID"'
        #                  o '"EmployeeID", "TerritoryID"'
        #
        #   update_columns → columnas que NO son PK
        #                    Las PKs no se actualizan nunca
        #                    porque son el identificador único.
        # ==================================================
        columns      = df_work.columns.tolist()
        columns_sql  = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join("?" for _ in columns)
        pk_sql       = ", ".join(f'"{pk}"' for pk in primary_keys)

        update_columns = [c for c in columns if c not in primary_keys]

        if not update_columns:

            # ================================================
            # CASO ESPECIAL: TABLA SOLO-PK
            #
            # Ejemplo: EmployeeTerritories
            #   Columnas: EmployeeID, TerritoryID
            #   Ambas son PK → no hay nada que actualizar.
            #
            # DO NOTHING significa: si ya existe la
            # combinación (EmployeeID, TerritoryID), ignorar.
            # Si no existe, insertar.
            # ================================================
            logger.info(
                f"'{table_name}' solo tiene columnas PK → "
                f"usando DO NOTHING en conflicto."
            )

            upsert_sql = f"""
                INSERT INTO "{table_name}" ({columns_sql})
                VALUES ({placeholders})
                ON CONFLICT ({pk_sql})
                DO NOTHING
            """

        else:

            # ================================================
            # CASO NORMAL: UPSERT CON ACTUALIZACIÓN
            #
            # update_sql construye la parte SET del UPDATE:
            #   "CustomerID"=excluded."CustomerID",
            #   "Freight"=excluded."Freight", ...
            #
            # 'excluded' es una palabra reservada de SQLite
            # que referencia los valores del registro que
            # intentó insertarse y generó el conflicto.
            # Es decir: los valores nuevos que queremos usar
            # para actualizar el registro existente.
            # ================================================
            update_sql = ", ".join(
                f'"{c}"=excluded."{c}"' for c in update_columns
            )

            upsert_sql = f"""
                INSERT INTO "{table_name}" ({columns_sql})
                VALUES ({placeholders})
                ON CONFLICT ({pk_sql})
                DO UPDATE SET {update_sql}
            """

        # ==================================================
        # PASO 8 — EJECUTAR UPSERT
        #
        # values.tolist() convierte el DataFrame a una lista
        # de listas: [[val1, val2, ...], [val1, val2, ...]]
        # que es el formato que espera executemany().
        #
        # IMPORTANTE — conversión de pd.NA a None:
        # Los tipos pandas nullable (Int64, string) usan
        # pd.NA para representar valores nulos, no None.
        # sqlite3 no entiende pd.NA y lanza:
        #   InterfaceError: Error binding parameter X
        # Se convierte el DataFrame a object dtype primero
        # para que todos los nulos sean None (compatible
        # con sqlite3) antes de llamar a values.tolist().
        # ==================================================
        logger.info(f"Ejecutando UPSERT para '{table_name}' ({len(df_work)} filas)...")

        data = df_work.astype(object).where(df_work.notna(), other=None).values.tolist()
        cursor.executemany(upsert_sql, data)
        conn.commit()

        logger.info(f"UPSERT completado para '{table_name}'.")

    except Exception as e:

        # ======================================================
        # ROLLBACK EN CASO DE ERROR
        #
        # rollback() deshace TODOS los cambios de la
        # transacción actual para esta tabla.
        # La base de datos queda exactamente como estaba
        # antes de llamar a esta función.
        #
        # Luego se relanza la excepción para que
        # orquesta_load.py la capture, registre en metadata
        # como FAILED y continúe con la siguiente tabla.
        # ======================================================
        logger.exception(
            f"Error en carga incremental de '{table_name}': {e}"
        )
        conn.rollback()
        raise
