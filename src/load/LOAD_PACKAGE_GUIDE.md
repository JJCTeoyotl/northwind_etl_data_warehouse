# 📦 Guía Completa del Paquete `src/load`

> **Propósito:** Este documento explica a detalle qué hace cada archivo, cada función y cada decisión de diseño dentro del paquete de carga del pipeline ETL de Northwind. Está pensado para que puedas entenderlo completamente y replicarlo en otros proyectos.

---

## 🗂️ Estructura del paquete

```
src/load/
│
├── __init__.py            ← Punto de entrada público del paquete
├── orquesta_load.py       ← Director del proceso: coordina todo
├── sqlite_incremental.py  ← Lógica de UPSERT en SQLite
├── create_table.py        ← Crea tablas SQLite con PRIMARY KEY
├── parquet_export.py      ← Exporta DataFrames a archivos .parquet
├── metadata.py            ← Registra auditoría del proceso ETL
├── engine.py              ← Crea engines SQLAlchemy (utilidad)
├── validation.py          ← Funciones de validación reutilizables
└── utils.py               ← Utilidades generales (timestamps, claves)
```

---

## 🧭 ¿Cómo se conecta todo?

```
main.py
  └── run_load_pipeline()              ← orquesta_load.py
        ├── incremental_load_sqlite()  ← sqlite_incremental.py  (tablas CON PK)
        │     └── create_table_sqlite()   ← create_table.py
        ├── df.to_sql(append)          ← pandas directo          (tablas SIN PK)
        ├── export_to_parquet()        ← parquet_export.py       (todas las tablas)
        └── register_metadata()        ← metadata.py             (todas las tablas)
```

`engine.py`, `validation.py` y `utils.py` son módulos de **soporte** disponibles para uso futuro o extensiones del pipeline.

---

## 🔑 Decisiones de diseño clave (resumen rápido)

| Decisión | Por qué |
|----------|---------|
| UPSERT para tablas con PK | Re-ejecutar el ETL no duplica datos |
| `append` para tablas sin PK | No destruye datos previos como haría `replace` |
| Parquet se exporta siempre, incluso vacío | Herramientas downstream necesitan el esquema |
| Tablas vacías se crean en SQLite | La estructura debe existir aunque no haya datos |
| `finally` cierra conexiones | Garantiza cierre aunque ocurra una excepción |
| Error por tabla no detiene el pipeline | Una tabla rota no bloquea las demás |
| BLOBs se eliminan antes de crear la tabla | La tabla SQLite no incluye columnas que nunca se llenarán |
| `NaT` se convierte a `None` | SQLite almacena NULL real, no la cadena "NaT" |

---

## 📄 Archivo por archivo

---

### 1. `__init__.py` — Punto de entrada público

```python
from src.load.orquesta_load import run_load_pipeline
```

Expone únicamente `run_load_pipeline` como la interfaz pública del paquete. El exterior no necesita saber que existen `sqlite_incremental`, `create_table`, etc.

---

### 2. `orquesta_load.py` — El director del proceso

**Función:** `run_load_pipeline(tables: Dict[str, pd.DataFrame]) -> None`

**¿Qué recibe?**
Un diccionario donde cada clave es el nombre de una tabla y el valor es su DataFrame ya limpio. Puede incluir DataFrames vacíos (tablas sin datos en la fuente).

```python
{
    "Categories":           df_categories,       # 8 filas
    "CustomerCustomerDemo": df_customer_demo,     # 0 filas (vacía en Northwind)
    "CustomerDemographics": df_demographics,      # 0 filas (vacía en Northwind)
    "Orders":               df_orders,            # 830 filas
    ...
}
```

**Flujo paso a paso:**

| Paso | Acción | Detalle |
|------|--------|---------|
| 1 | Crear directorios | `data/output/`, `data/parquet/`, `data/metadata/` |
| 2 | Abrir conexiones | Una para datos limpios, otra para auditoría |
| 3 | Iterar tablas | Recorre cada tabla del diccionario |
| 4 | Buscar PK | Consulta `PRIMARY_KEYS` en `configure.py` |
| 5a | Con PK → UPSERT | `incremental_load_sqlite()` — una sola llamada |
| 5b | Sin PK → append | `df.to_sql(if_exists="append")` — no destruye datos previos |
| 6 | Exportar Parquet | `export_to_parquet()` — siempre, incluso si está vacío |
| 7 | Registrar metadata | `register_metadata()` con estado SUCCESS |
| 8 | Error individual | Registra FAILED en metadata y **continúa con la siguiente tabla** |
| 9 | Cerrar conexiones | Bloque `finally` — se ejecuta siempre |

**Estrategia para tablas sin PK:**

`CustomerCustomerDemo` y `CustomerDemographics` no tienen PK definida en `configure.py`. Se usa `if_exists="append"` en lugar de `"replace"` porque:
- `"replace"` destruye y recrea la tabla en cada ejecución → pierde datos previos
- `"append"` agrega filas si hay datos, o crea la tabla vacía si no existe
- Para DataFrames vacíos, `to_sql` con `append` crea la estructura sin insertar filas

**Manejo de errores por tabla:**
El `try/except` interno captura errores por tabla individualmente. Si `Orders` falla, `Products` sigue procesándose. El pipeline completo solo falla si hay un error fuera del bucle (ej. fallo al abrir la conexión SQLite).

**Bloque `finally`:**
```python
finally:
    output_conn.close()
    metadata_conn.close()
```
Se ejecuta **siempre**, incluso si ocurre una excepción no capturada. Evita conexiones SQLite abiertas que pueden corromper la base de datos.

---

### 3. `sqlite_incremental.py` — El corazón del UPSERT

**Función:** `incremental_load_sqlite(conn, table_name, df, primary_keys) -> None`

Implementa carga incremental real: si un registro ya existe lo actualiza, si no existe lo inserta. Funciona correctamente con DataFrames vacíos.

**Flujo interno paso a paso:**

#### Paso 1 — Verificar si la tabla existe
```python
cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
    (table_name,),
)
```
Usa parámetro posicional `?` en lugar de f-string para prevenir inyección SQL. `sqlite_master` es el catálogo interno de SQLite.

#### Paso 2 — Crear tabla si no existe (con BLOBs ya eliminados)
```python
df_schema = df.copy()
blobs_in_schema = [c for c in ["Picture", "Photo"] if c in df_schema.columns]
if blobs_in_schema:
    df_schema = df_schema.drop(columns=blobs_in_schema)

create_table_sqlite(conn, table_name, df_schema, primary_keys)
```
**Corrección importante:** los BLOBs se eliminan del DataFrame de referencia **antes** de crear la tabla. Así la tabla SQLite no incluye columnas `Picture` o `Photo` que nunca se llenarían.

#### Paso 3 — Copia de trabajo
```python
df_work = df.copy()
```
Se trabaja sobre una copia para no modificar el DataFrame original, que se usará después para exportar a Parquet con sus tipos datetime reales.

#### Paso 4 — Eliminar columnas BLOB del df de trabajo
```python
existing_blobs = [c for c in ["Picture", "Photo"] if c in df_work.columns]
df_work = df_work.drop(columns=existing_blobs)
```
Columnas binarias (imágenes) se excluyen: no aportan valor analítico y pueden causar errores de serialización.

#### Paso 5 — Convertir datetime a TEXT
```python
datetime_cols = df_work.select_dtypes(
    include=["datetime64[ns]", "datetime64[ns, UTC]"]
).columns.tolist()

for col in datetime_cols:
    df_work[col] = df_work[col].astype(str).replace("NaT", None)
```
SQLite no tiene tipo DATETIME nativo. Las fechas se almacenan como texto ISO 8601: `"2024-01-15 10:30:00"`.

**Corrección importante:** `NaT` (Not a Time, el NULL de pandas para fechas) se convierte a `None` para que SQLite lo almacene como `NULL` real, no como la cadena `"NaT"`.

Esta conversión solo afecta a `df_work`. El `df` original conserva `datetime64` para que el Parquet exportado tenga tipos correctos.

#### Paso 6 — Salida anticipada si está vacío
```python
if df_work.empty:
    logger.info(f"DataFrame vacío para '{table_name}'. Tabla creada en SQLite sin filas.")
    return
```
La tabla ya fue creada en el paso 2. No hay nada que insertar. Se sale sin error.

#### Paso 7 — Construir SQL UPSERT dinámico

**Caso normal (tabla con columnas además de PKs):**
```sql
INSERT INTO "Orders" ("OrderID", "CustomerID", "Freight")
VALUES (?, ?, ?)
ON CONFLICT ("OrderID")
DO UPDATE SET
    "CustomerID" = excluded."CustomerID",
    "Freight"    = excluded."Freight"
```
`excluded` es una palabra reservada de SQLite que referencia los valores que se intentaron insertar y generaron conflicto — es decir, los valores nuevos.

**Caso especial (tabla que solo tiene PKs — EmployeeTerritories):**
```sql
INSERT INTO "EmployeeTerritories" ("EmployeeID", "TerritoryID")
VALUES (?, ?)
ON CONFLICT ("EmployeeID", "TerritoryID")
DO NOTHING
```
No hay columnas que actualizar. `DO NOTHING` ignora el conflicto.

#### Paso 8 — Ejecutar UPSERT
```python
data = df_work.values.tolist()
cursor.executemany(upsert_sql, data)
conn.commit()
```
`executemany` ejecuta el mismo SQL para cada fila de forma eficiente. `commit()` confirma todos los cambios.

#### Manejo de errores
```python
except Exception as e:
    conn.rollback()
    raise
```
`rollback()` deshace todos los cambios de esa tabla. Luego relanza el error para que `orquesta_load.py` lo capture y registre en metadata.

---

### 4. `create_table.py` — Constructor de tablas SQLite

**Funciones:**
- `pandas_to_sqlite_type(dtype) -> str`
- `create_table_sqlite(conn, table_name, df, primary_keys) -> None`

#### `pandas_to_sqlite_type`

| Tipo pandas | Tipo SQLite | Razón |
|-------------|-------------|-------|
| `int64`, `Int64` | `INTEGER` | Enteros de 1-8 bytes según valor |
| `float64` | `REAL` | Punto flotante IEEE 754 de 8 bytes |
| `datetime64[ns]` | `TEXT` | SQLite no tiene DATETIME nativo |
| `bool` | `INTEGER` | `0` = False, `1` = True |
| `string`, `object`, `category` | `TEXT` | Todo lo demás como texto |

#### `create_table_sqlite`

Genera y ejecuta `CREATE TABLE IF NOT EXISTS` con PRIMARY KEY real. Usa `IF NOT EXISTS` para ser idempotente: se puede llamar múltiples veces sin error.

**¿Por qué no usar `df.to_sql()` directamente?**
`df.to_sql()` crea tablas pero **no define PRIMARY KEYS**. Sin PRIMARY KEY, SQLite no puede ejecutar `ON CONFLICT (...)` en el UPSERT.

**Ejemplo del SQL generado para Orders:**
```sql
CREATE TABLE IF NOT EXISTS "Orders" (
    "OrderID"        INTEGER,
    "CustomerID"     TEXT,
    "EmployeeID"     INTEGER,
    "OrderDate"      TEXT,
    "RequiredDate"   TEXT,
    "ShippedDate"    TEXT,
    "ShipVia"        INTEGER,
    "Freight"        REAL,
    "ShipName"       TEXT,
    "ShipAddress"    TEXT,
    "ShipCity"       TEXT,
    "ShipRegion"     TEXT,
    "ShipPostalCode" TEXT,
    "ShipCountry"    TEXT,
    PRIMARY KEY ("OrderID")
)
```

**Ejemplo para EmployeeTerritories (PK compuesta):**
```sql
CREATE TABLE IF NOT EXISTS "EmployeeTerritories" (
    "EmployeeID"  INTEGER,
    "TerritoryID" TEXT,
    PRIMARY KEY ("EmployeeID", "TerritoryID")
)
```

---

### 5. `parquet_export.py` — Exportador a Parquet

**Función:** `export_to_parquet(df, table_name, parquet_path) -> None`

Exporta el DataFrame a `.parquet` con compresión snappy. Maneja correctamente DataFrames vacíos.

**¿Por qué exportar incluso tablas vacías?**
Un archivo `.parquet` vacío contiene el esquema (nombres y tipos de columnas) aunque no tenga filas. Esto permite que herramientas como DuckDB, Spark o Power BI sepan qué estructura esperar y no fallen con "archivo no encontrado".

**Manejo especial de DataFrames vacíos:**
```python
if df.empty:
    arrow_schema = pa.Schema.from_pandas(df, preserve_index=False)
    empty_table = arrow_schema.empty_table()
    pq.write_table(empty_table, output_file, compression="snappy")
```
pyarrow puede fallar al convertir tipos pandas nullable (`Int64`, `string`) en DataFrames sin filas. La solución es convertir el esquema pandas a Arrow explícitamente y crear una tabla Arrow vacía con ese esquema.

**Para DataFrames con datos:**
```python
df.to_parquet(output_file, engine="pyarrow", compression="snappy", index=False)
```

**Ventajas de Parquet sobre CSV o SQLite para análisis:**

| Característica | CSV | SQLite | Parquet |
|----------------|-----|--------|---------|
| Preserva tipos de datos | ❌ | Parcial | ✅ |
| Compresión | ❌ | Parcial | ✅ snappy |
| Velocidad de lectura analítica | Lenta | Media | Muy rápida |
| Compatible con Spark/DuckDB | ❌ | ❌ | ✅ |
| Tamaño en disco | Grande | Medio | Pequeño |

---

### 6. `metadata.py` — Registro de auditoría

**Función:** `register_metadata(conn, table_name, rows_processed, status, execution_time) -> None`

Guarda un registro de auditoría en `data/metadata/etl_metadata.db` cada vez que se procesa una tabla.

**¿Qué guarda?**

| Campo | Tipo | Ejemplo |
|-------|------|---------|
| `table_name` | string | `"Orders"` |
| `rows_processed` | int | `830` (0 si falló o está vacía) |
| `status` | string | `"SUCCESS"` o `"FAILED"` |
| `execution_time_seconds` | float | `0.0234` |
| `load_timestamp` | datetime | `2024-01-15 10:30:45` |

Usa `if_exists="append"` para que cada ejecución **agregue** registros nuevos sin borrar el historial anterior.

---

### 7. `engine.py` — Creador de engines SQLAlchemy

**Función:** `create_sqlite_engine(database_path: Path) -> Engine`

Crea un engine SQLAlchemy para SQLite. Disponible para escenarios donde se necesite SQLAlchemy en lugar de `sqlite3` nativo (por ejemplo, migración futura a PostgreSQL).

**Estado actual:** Disponible pero no usado activamente en el pipeline principal.

---

### 8. `validation.py` — Validaciones reutilizables

Tres funciones independientes disponibles para uso futuro:

- `table_exists(engine, table_name)` — verifica si una tabla existe
- `validate_empty_dataframe(df, table_name)` — verifica si un DataFrame está vacío
- `validate_primary_keys(df, primary_keys, table_name)` — verifica que las columnas PK existan en el DataFrame

**Estado actual:** Disponible pero no integrado en el pipeline principal.

---

### 9. `utils.py` — Utilidades generales

- `generate_timestamp()` — genera timestamp UTC como string
- `create_merge_key(df, primary_keys)` — genera clave compuesta concatenando valores de PKs (útil para comparar DataFrames)

**Estado actual:** Disponible para uso futuro en lógica de merge/diff avanzada.

---

## 🐛 Bugs corregidos

### Bug 1 — Doble UPSERT en `orquesta_load.py` (crítico)

**Problema original:**
```python
if primary_keys:
    incremental_load_sqlite(...)   # ← llamada 1

else:
    df.to_sql(if_exists="replace") # ← destruía datos previos

# Siempre se ejecutaba, incluso después del if:
incremental_load_sqlite(...)       # ← llamada 2 redundante
```

**Efecto:** Para las 11 tablas con PK, el UPSERT se ejecutaba dos veces: doble trabajo de `executemany`, doble `commit`, doble conversión de datetime. Con Northwind no se nota, pero con tablas grandes es un problema real de performance.

**Corrección:** Una sola llamada a `incremental_load_sqlite` dentro del `if`. El `export_to_parquet` y `register_metadata` quedan fuera del `if/else` y se ejecutan una sola vez.

---

### Bug 2 — `replace` destruía datos previos en tablas sin PK (crítico)

**Problema original:**
```python
else:
    df.to_sql(if_exists="replace", ...)  # ← borraba y recreaba la tabla
```

**Efecto:** En cada ejecución del ETL, `CustomerCustomerDemo` y `CustomerDemographics` se borraban y recreaban desde cero. Si en algún momento tuvieran datos, se perderían.

**Corrección:**
```python
else:
    df.to_sql(if_exists="append", ...)   # ← agrega sin destruir
```

---

### Bug 3 — Segunda llamada con `primary_keys=None` causaba `TypeError`

**Problema original:**
La segunda llamada redundante a `incremental_load_sqlite` pasaba `primary_keys=None` para tablas sin PK. Dentro de la función, `for pk in primary_keys` con `None` lanza `TypeError: 'NoneType' is not iterable`.

**Corrección:** Al eliminar la segunda llamada (Bug 1), este error desaparece.

---

### Bug 4 — Tabla vacía no se creaba en SQLite (importante)

**Problema original:**
```python
if df_to_insert.empty:
    return  # ← salía ANTES de crear la tabla
```
Si el DataFrame estaba vacío y la tabla no existía, la función salía sin crearla. La tabla quedaba ausente en SQLite.

**Corrección:** La creación de la tabla ocurre en el **paso 2**, antes de verificar si el DataFrame está vacío. El `return` anticipado del paso 6 solo omite el UPSERT, pero la tabla ya existe.

---

### Bug 5 — Tabla SQLite se creaba con columnas BLOB (importante)

**Problema original:**
`create_table_sqlite` recibía el DataFrame original (con columnas `Picture`, `Photo`), creando la tabla con esas columnas. Pero el DataFrame de inserción ya las había eliminado, dejando columnas vacías en SQLite.

**Corrección:**
```python
df_schema = df.copy()
blobs_in_schema = [c for c in ["Picture", "Photo"] if c in df_schema.columns]
if blobs_in_schema:
    df_schema = df_schema.drop(columns=blobs_in_schema)
create_table_sqlite(conn, table_name, df_schema, primary_keys)
```
Los BLOBs se eliminan del DataFrame de referencia antes de crear la tabla.

---

### Bug 6 — `NaT` se almacenaba como cadena en SQLite (menor)

**Problema original:**
```python
df_to_insert[col] = df_to_insert[col].astype(str)
# NaT → "NaT" (cadena de texto, no NULL)
```

**Efecto:** Fechas nulas quedaban como la cadena `"NaT"` en SQLite en lugar de `NULL`. Esto rompe consultas como `WHERE ShippedDate IS NULL`.

**Corrección:**
```python
df_work[col] = df_work[col].astype(str).replace("NaT", None)
# NaT → None → NULL en SQLite
```

---

### Bug 7 — `parquet_export` fallaba con DataFrames vacíos y tipos nullable (importante)

**Problema original:**
`df.to_parquet()` con pyarrow puede fallar cuando el DataFrame está vacío y tiene tipos pandas nullable (`Int64`, `string`) porque pyarrow no puede inferir el tipo Arrow desde un array vacío.

**Corrección:**
```python
if df.empty:
    arrow_schema = pa.Schema.from_pandas(df, preserve_index=False)
    empty_table = arrow_schema.empty_table()
    pq.write_table(empty_table, output_file, compression="snappy")
    return
```
Se convierte el esquema pandas a Arrow explícitamente y se crea una tabla Arrow vacía con ese esquema.

---

## 🔄 Flujo completo de una tabla (ejemplo: `Orders`)

```
1. orquesta_load recibe {"Orders": df_orders, ...}
2. Busca en PRIMARY_KEYS → ["OrderID"]
3. Llama a incremental_load_sqlite(conn, "Orders", df, ["OrderID"])
   │
   ├── 3a. Consulta sqlite_master → ¿existe tabla "Orders"?
   │       NO → elimina BLOBs del df_schema
   │           → llama a create_table_sqlite()
   │           → genera CREATE TABLE con PRIMARY KEY ("OrderID")
   │
   ├── 3b. df_work = df.copy()
   ├── 3c. Elimina BLOBs de df_work (no hay en Orders)
   ├── 3d. Convierte OrderDate, RequiredDate, ShippedDate → TEXT
   │         NaT → None (NULL en SQLite)
   ├── 3e. df_work no está vacío → continúa
   ├── 3f. Construye SQL UPSERT con ON CONFLICT ("OrderID") DO UPDATE SET ...
   ├── 3g. executemany() con todas las filas
   └── 3h. commit() → cambios confirmados en disco
4. export_to_parquet() → data/parquet/Orders.parquet
   (df original con datetime64 real, no strings)
5. execution_time = time.time() - start_time
6. register_metadata() → etl_metadata.db
   → table_name="Orders", rows=830, status="SUCCESS", time=0.045s
```

---

## 🔄 Flujo completo de tabla vacía (ejemplo: `CustomerDemographics`)

```
1. orquesta_load recibe {"CustomerDemographics": df_empty, ...}
   df_empty tiene 0 filas pero sí tiene columnas: CustomerTypeID, CustomerDesc
2. No tiene PK en configure.py → estrategia: append
3. df.to_sql(if_exists="append") → crea la tabla vacía en SQLite
4. export_to_parquet() con df vacío:
   → convierte esquema pandas a Arrow explícitamente
   → genera CustomerDemographics.parquet con 0 filas pero esquema correcto
5. register_metadata() → rows_processed=0, status="SUCCESS"
```

---

## 📁 Archivos generados por el pipeline

```
data/
├── output/
│   └── northwind_clean.db        ← SQLite con datos limpios
│       ├── Categories             (8 filas)
│       ├── CustomerCustomerDemo   (0 filas, tabla vacía)
│       ├── CustomerDemographics   (0 filas, tabla vacía)
│       ├── Customers              (91 filas)
│       ├── Employees              (9 filas)
│       ├── EmployeeTerritories    (49 filas)
│       ├── Order_Details          (2155 filas)
│       ├── Orders                 (830 filas)
│       ├── Products               (77 filas)
│       ├── Regions                (4 filas)
│       ├── Shippers               (3 filas)
│       ├── Suppliers              (29 filas)
│       └── Territories            (53 filas)
│
├── parquet/
│   ├── Categories.parquet
│   ├── CustomerCustomerDemo.parquet   ← vacío pero con esquema
│   ├── CustomerDemographics.parquet   ← vacío pero con esquema
│   ├── Customers.parquet
│   └── ... (una por tabla)
│
└── metadata/
    └── etl_metadata.db
        └── etl_metadata (historial acumulado de ejecuciones)
```

---

## 🔁 ¿Cómo replicar este patrón en otro proyecto?

### Lo que necesitas definir:

1. **`configure.py`** — rutas de salida y diccionario `PRIMARY_KEYS` de tus tablas
2. **`orquesta_load.py`** — sin cambios si usas la misma estructura de directorios

### Lo que puedes reutilizar sin cambios:
- `sqlite_incremental.py` — 100% genérico
- `create_table.py` — 100% genérico
- `parquet_export.py` — 100% genérico
- `metadata.py` — 100% genérico
- `engine.py`, `validation.py`, `utils.py` — 100% genéricos

### Pasos para adaptar:

```python
# 1. En configure.py define tus rutas y PKs
CLEAN_DATA    = Path("data/output/")
PARQUET_DATA  = Path("data/parquet/")
METADATA_LOAD = Path("data/metadata/")

PRIMARY_KEYS = {
    "usuarios":         ["user_id"],
    "pedidos":          ["pedido_id"],
    "detalle_pedidos":  ["pedido_id", "producto_id"],  # PK compuesta
    # tablas sin PK → simplemente no las incluyas aquí
}

# 2. Llama al pipeline con tu diccionario de DataFrames limpios
run_load_pipeline({
    "usuarios":        df_usuarios,
    "pedidos":         df_pedidos,
    "detalle_pedidos": df_detalle,
})
```

---

## 📚 Glosario de conceptos clave

| Concepto | Explicación |
|----------|-------------|
| **UPSERT** | "Update or Insert" — actualiza si existe, inserta si no |
| **ON CONFLICT** | Cláusula SQL que define qué hacer cuando hay conflicto de PK |
| **PRIMARY KEY** | Identificador único de cada fila. No puede repetirse ni ser NULL |
| **PK compuesta** | Unicidad definida por la combinación de dos o más columnas |
| **`excluded`** | Palabra reservada de SQLite: los valores del registro que causó el conflicto |
| **`executemany`** | Ejecuta el mismo SQL para múltiples filas de forma eficiente |
| **`rollback`** | Deshace todos los cambios de una transacción si algo falla |
| **`commit`** | Confirma y persiste todos los cambios de una transacción |
| **`sqlite_master`** | Catálogo interno de SQLite con todas las tablas, índices y vistas |
| **`NaT`** | "Not a Time" — el equivalente a NULL para fechas en pandas |
| **Parquet** | Formato de archivo columnar, estándar en Data Engineering |
| **snappy** | Algoritmo de compresión rápido, estándar en Parquet |
| **Type affinity** | Sistema de tipos flexible de SQLite (INTEGER, REAL, TEXT, BLOB, NULL) |
| **`if_exists="append"`** | pandas: agrega filas si la tabla existe, la crea si no existe |
| **`if_exists="replace"`** | pandas: destruye y recrea la tabla — NO usar en pipelines incrementales |
