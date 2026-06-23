# Guía Completa del Pipeline ETL + Data Warehouse

> Documento técnico que explica cada paso del pipeline Northwind:
> qué hace, por qué se hace así, por qué es la mejor práctica,
> y cómo se compara con enfoques menos profesionales.

---

## Índice

1. [Visión general: las 3 capas de datos](#1-visión-general-las-3-capas-de-datos)
2. [Capa Bronce: Extracción desde SQLite](#2-capa-bronce-extracción-desde-sqlite)
3. [Capa Silver: Limpieza y normalización](#3-capa-silver-limpieza-y-normalización)
4. [Capa Silver: Carga incremental (UPSERT)](#4-capa-silver-carga-incremental-upsert)
5. [Capa Gold: Data Warehouse en DuckDB](#5-capa-gold-data-warehouse-en-duckdb)
6. [Por qué DuckDB y no SQLite para el DW](#6-por-qué-duckdb-y-no-sqlite-para-el-dw)
7. [Estrategia full refresh en Gold](#7-estrategia-full-refresh-en-gold)
8. [Logging profesional](#8-logging-profesional)
9. [Configuración centralizada](#9-configuración-centralizada)
10. [Comparación con proyectos no profesionales](#10-comparación-con-proyectos-no-profesionales)
11. [Buenas prácticas aplicadas](#11-buenas-prácticas-aplicadas)

---

## 1. Visión general: las 3 capas de datos

```
Bronce  →  Silver  →  Gold
(Raw)     (Clean)    (Data Warehouse)
```

Cada capa tiene un propósito específico y una tecnología adecuada:

| Capa | Formato | Motor | Propósito |
|------|---------|-------|-----------|
| **Bronce** | SQLite | SQLAlchemy + pandas | Copia exacta de la fuente original. Sin transformaciones. |
| **Silver** | SQLite + Parquet | pandas + SQLite | Datos limpios, normalizados, listos para consumir. |
| **Gold** | DuckDB + Parquet | DuckDB | Modelo estrella optimizado para análisis de negocio. |

**¿Por qué 3 capas y no 1 sola?**

La separación en capas (conocida como **medallion architecture** en data engineering) permite:

- **Desacoplamiento**: cada capa puede evolucionar independientemente
- **Reprocesamiento selectivo**: si la limpieza cambia, solo reprocesas Silver; Gold se regenera desde Parquet
- **Auditoría**: puedes comparar cualquier capa con la anterior para verificar transformaciones
- **Rendimiento**: cada capa usa el formato óptimo para su propósito (OLTP → Columnar → OLAP)

---

## 2. Capa Bronce: Extracción desde SQLite

**Archivo:** `src/extract.py`

### ¿Qué hace?

Conecta a la base SQLite `northwind.db`, descubre todas las tablas (excluyendo las internas `sqlite_*`), lee cada una con `pd.read_sql_query()`, normaliza los nombres (por ejemplo, `Order Details` → `Order_Details`), y devuelve un diccionario `{nombre_tabla: DataFrame}`.

### ¿Por qué se hace así?

```python
# Enfoque profesional
inspector = inspect(engine)
tables = [t for t in inspector.get_table_names() if not t.startswith("sqlite_")]
```

vs el enfoque principiante:

```python
# Enfoque NO profesional
query = "SELECT name FROM sqlite_master WHERE type='table'"
```

| Aspecto | Profesional | Principiante |
|---------|-------------|--------------|
| **Descubrimiento** | SQLAlchemy Inspector (API estándar) | Consulta directa a `sqlite_master` |
| **Escapado** | Nombres entrecomillados: `"Order Details"` | SQL sin escapar (falla con espacios) |
| **Conexión** | `raw_connection()` + `finally` para cerrar | `sqlite3.connect()` sin cierre explícito |
| **Errores** | `try/except` por tabla (continúa con la siguiente) | Un error mata todo el proceso |

**Mejor práctica:** Usar SQLAlchemy en lugar de sqlite3 directo porque:
- Es independiente del motor de base de datos (el mismo código funciona con PostgreSQL, MySQL, etc.)
- `inspector.get_table_names()` funciona igual en todos los motores
- La conexión raw de SQLAlchemy es más segura que sqlite3.connect()

---

## 3. Capa Silver: Limpieza y normalización

**Archivos:** `src/orquesta_cleaning.py` + `src/cleaning_table/*.py` + `src/funciones/*.py`

### ¿Qué hace?

Para cada una de las 13 tablas, ejecuta una rutina de limpieza específica que:

1. **Valida columnas obligatorias** — verifica que las columnas esperadas existen
2. **Maneja valores nulos** — registra los nulos encontrados, luego los rellena con valores por defecto
3. **Convierte tipos de datos** — `object` → `datetime64[ns]`, `Int64`, `string`, etc.
4. **Elimina duplicados** — basados en la lógica de negocio de cada tabla

### ¿Por qué una función de limpieza por tabla?

```mermaid
graph LR
    subgraph MAL["❌ Enfoque no profesional"]
        A[Script único<br/>funcion_generica()] --> B["apply(limpiar, axis=1)<br/>lento y frágil"]
    end

    subgraph BIEN["✅ Enfoque profesional (este proyecto)"]
        C[categories.py<br/>clientes.py<br/>products.py<br/>...] --> D["Cada tabla tiene<br/>su propia lógica"]
    end
```

| Aspecto | Genérico | Específico por tabla |
|---------|----------|---------------------|
| **Nulos** | Mismo valor para todas las columnas | `Region` → `'NO REGION'`, `Fax` → `'NO FAX'`, `PostalCode` → `'Unknown'` |
| **Tipos** | infer_objects() | Conversión explícita: `Int64`, `datetime64`, `string` |
| **Duplicados** | drop_duplicates() genérico | Lógica de negocio: ¿Son duplicados reales o permitidos? |
| **Mantenibilidad** | Cambiar una tabla afecta todas | Cada tabla es independiente |

**Mejor práctica:** Una función de limpieza por tabla. Aunque parece más código, es más fácil de mantener, probar y debuggear. Si la lógica de `Orders` cambia, solo modificas `Orders.py`.

---

## 4. Capa Silver: Carga incremental (UPSERT)

**Archivo:** `src/load/sqlite_incremental.py`

### ¿Qué hace?

Para tablas con Primary Key definida en `configure.py`, ejecuta:

```sql
INSERT INTO table_name (col1, col2, ...)
VALUES (?, ?, ...)
ON CONFLICT (pk1, pk2) DO UPDATE SET
    col1 = excluded.col1,
    col2 = excluded.col2,
    ...
```

### ¿Por qué UPSERT y no DELETE + INSERT?

```mermaid
graph TD
    subgraph MAL["❌ Principiante"]
        M1[df.to_sql<br/>if_exists='replace'] --> M2[🔥 Borra TODO<br/>y reinserta]
        M2 --> M3[Pérdida de<br/>historial]
    end

    subgraph BIEN["✅ Profesional"]
        P1[UPSERT con<br/>ON CONFLICT] --> P2[Si existe → UPDATE<br/>Si no existe → INSERT]
        P2 --> P3[Historial<br/>preservado]
    end

    MAL -->|vs| BIEN
```

| Escenario | `replace` (principiante) | `UPSERT` (profesional) |
|-----------|------------------------|----------------------|
| Primera ejecución | 77 productos insertados | 77 productos insertados |
| Segunda ejecución (mismos datos) | Borra 77, reinserta 77 | 0 cambios (ON CONFLICT DO NOTHING) |
| Se agrega 1 producto nuevo | Borra 77, reinserta 78 | Inserta 1 nuevo, 77 intactos |
| Se corrige precio de 1 producto | Borra 78, reinserta 78 | UPDATE de 1 fila, 77 intactas |

**Mejor práctica:** UPSERT incremental porque:
- **No destruye datos**: las ejecuciones fallidas no borran el histórico
- **Es eficiente**: solo modifica lo que cambió
- **Es auditable**: metadata registra `rows_processed` reales

---

## 5. Capa Gold: Data Warehouse en DuckDB

**Archivos:** `src/gold/*`

### ¿Qué hace?

Lee los 8 Parquets Silver necesarios, los transforma a un modelo estrella (5 dimensiones + 1 tabla de hechos), y los carga en DuckDB + Parquet Gold.

### Flujo de transformación

```mermaid
graph TB
    subgraph SILVER_FILES["Archivos Silver (Parquet)"]
        P1[Products.parquet<br/>77 filas]
        P2[Categories.parquet<br/>8 filas]
        P3[Suppliers.parquet<br/>29 filas]
        P4[Customers.parquet<br/>93 filas]
        P5[Employees.parquet<br/>9 filas]
        P6[Shippers.parquet<br/>3 filas]
        P7[Orders.parquet<br/>16,282 filas]
        P8[Order_Details.parquet<br/>609,283 filas]
    end

    subgraph GOLD_TABLES["Tablas Gold (DuckDB)"]
        G1[dim_productos<br/>77 filas]
        G2[dim_clientes<br/>93 filas]
        G3[dim_empleados<br/>9 filas]
        G4[dim_envios<br/>3 filas]
        G5[dim_tiempo<br/>4,053 filas]
        G6[fact_ventas<br/>609,283 filas]
    end

    P1 -->|JOIN| G1
    P2 -->|JOIN| G1
    P3 -->|JOIN| G1
    P4 -->|RENAME| G2
    P5 -->|FULL_NAME| G3
    P6 -->|RENAME| G4
    P7 -->|UNIQUE DATES| G5
    P7 -->|JOIN| G6
    P8 -->|JOIN| G6
```

### ¿Por qué modelo estrella?

El modelo estrella es el estándar de la industria para Data Warehousing porque:

| Característica | Modelo Estrella | Modelo Desnormalizado (tabla única) |
|---------------|-----------------|-------------------------------------|
| **Redundancia** | Mínima (las dimensiones se comparten) | Alta (datos repetidos en cada fila) |
| **Consultas** | JOINs simples y predecibles | Tabla gigante, consultas lentas |
| **Mantenimiento** | Cambiar una dimensión no afecta hechos | Cambiar un nombre = actualizar millones de filas |
| **Espacio** | DuckDB: 7.3 MB para 613K filas | Fácilmente 2-3x más grande |

---

## 6. Por qué DuckDB y no SQLite para el DW

### Comparación de rendimiento

```python
# SQLite - Consulta analítica en fact_ventas (609,283 filas)
conn = sqlite3.connect("northwind_clean.db")
conn.execute("""
    SELECT CategoryID, SUM(UnitPrice * Quantity)
    FROM Order_Details
    GROUP BY CategoryID
""")  # Lento: SQLite es OLTP, no tiene optimizaciones columnares

# DuckDB - Misma consulta
conn = duckdb.connect("northwind_gold.db")
conn.execute("""
    SELECT category, SUM(unit_price * quantity)
    FROM fact_ventas f
    JOIN dim_productos p ON f.product_id = p.product_id
    GROUP BY category
""")  # Rápido: DuckDB es OLAP columnar
```

| Operación | SQLite | DuckDB | Diferencia |
|-----------|--------|--------|------------|
| Almacenamiento | Row-oriented | Columnar | DuckDB comprime mejor |
| SUM sobre 609K filas | Escanea todas las columnas | Escanea solo las necesarias | 10-50x más rápido |
| COUNT + GROUP BY | Table scan completo | Índices min-max por bloom filter | 10-100x más rápido |
| Exportar a Parquet | pandas.to_parquet() | COPY TO (nativo) | 5-10x más rápido |
| Tamaño en disco (Gold) | ~22 MB (SQLite Silver) | ~7.3 MB (DuckDB Gold) | 3x menos espacio |

### Ventajas clave de DuckDB

1. **Columnar nativo**: Guarda datos por columna, no por fila. Las agregaciones solo leen las columnas necesarias.
2. **Lectura directa de Parquet**: `SELECT * FROM 'data/parquet/*.parquet'` — sin necesidad de cargar primero.
3. **Ejecución paralela**: DuckDB usa múltiples hilos automáticamente.
4. **Compresión**: Los tipos `VARCHAR`, `DOUBLE`, `INTEGER` se comprimen en columnar.
5. **Misma filosofía que SQLite**: Embebido, sin servidor, un archivo.

---

## 7. Estrategia full refresh en Gold

### ¿Por qué Gold usa full refresh y no UPSERT como Silver?

```mermaid
graph LR
    subgraph RAZON["Motivo del full refresh en Gold"]
        A[Gold se construye<br/>desde datos Silver<br/>ya limpios] --> B[Silver ya garantiza<br/>consistencia]
        B --> C[Gold puede permitirse<br/>DELETE + INSERT<br/>sin riesgo]
    end
```

| Capa | Estrategia | Motivo |
|------|-----------|--------|
| **Silver** | UPSERT incremental | Los datos vienen de fuente externa (SQLite). Cada ejecución puede traer cambios. |
| **Gold** | Full refresh (DELETE + INSERT) | Los datos vienen de Silver (ya estables). Es más simple y más rápido reconstruir todo. |

**Regla de oro:** Si los datos fuente son estables (como Silver después de la limpieza), full refresh es más simple y seguro. Si los datos fuente cambian incrementalmente (como SQLite original), UPSERT es necesario.

### Orden de truncado

```python
# Orden inverso (hechos primero, dimensiones después)
for table in reversed(["dim_productos", "dim_clientes", ..., "fact_ventas"]):
    conn.execute(f"DELETE FROM {table}")
```

Esto garantiza que **nunca** violamos integridad referencial, incluso si la activamos en el futuro.

---

## 8. Logging profesional

**Archivo:** `common/logger.py`

### ¿Qué lo hace profesional?

| Característica | Implementación |
|---------------|----------------|
| **Dos destinos** | Consola (tiempo real) + Archivo (persistente) |
| **Rotación diaria** | `TimedRotatingFileHandler` — un archivo por día |
| **Retención** | 7 días de histórico (`backupCount=7`) |
| **Formato estructurado** | `2026-05-20 10:30:01 \| INFO \| módulo \| mensaje` |
| **Nombre por módulo** | `logger = get_logger(__file__)` — cada módulo se identifica |

### Comparación

```python
# Enfoque principiante
print(f"Procesando tabla {table}")  # ❌ Sin timestamp, sin nivel, sin módulo

# Enfoque profesional
logger.info(f"Procesando tabla {table}")
# ✅ 2026-05-20 10:30:01 | INFO | src.load.orquesta_load | Procesando tabla Categories
```

---

## 9. Configuración centralizada

**Archivo:** `config/configure.py`

### ¿Qué hace profesional?

Todas las rutas, claves primarias y el esquema del DW viven en **un solo archivo**.

```python
# Si necesitas cambiar la ruta de los Parquets Silver...
# Solo modificas configure.py, ningún otro archivo.
PARQUET_SILVER = PARQUET_DATA  # ← alias semántico
```

**Comparación:**

```python
# ❌ Principiante: rutas hardcoded en cada archivo
src/extract.py:      db = "data/raw/northwind.db"
src/load/load.py:    parquet = "data/parquet/"
src/gold/load.py:    gold = "data/gold/"
# Cambiar una ruta = buscar y reemplazar en N archivos

# ✅ Profesional: un archivo central
config/configure.py: SOURCE_DATA = Path("data/raw/northwind.db")
config/configure.py: PARQUET_DATA = Path("data/parquet/")
config/configure.py: GOLD_DATA = Path("data/gold/")
# Cambiar una ruta = modificar 1 línea en 1 archivo
```

---

## 10. Comparación con proyectos no profesionales

| Aspecto | Proyecto principiante | Este proyecto | Impacto |
|---------|----------------------|---------------|---------|
| **Estructura** | 1 archivo `etl.py` con 500 líneas | 20+ módulos en `src/` | Un cambio en limpieza no afecta extracción |
| **Logging** | `print()` en cada función | Logger con rotación, niveles, módulos | Sabes exactamente cuándo y dónde falló |
| **Errores** | `try/except: pass` | Por tabla + metadata FAILED | Si una tabla falla, las demás continúan |
| **Formato de salida** | Solo CSV | SQLite + Parquet + DuckDB | Parquet es 10x más rápido de leer |
| **Carga incremental** | No soportada | UPSERT con ON CONFLICT | Puedes re-ejecutar sin duplicar |
| **Data Warehouse** | No existe | Modelo estrella en DuckDB | Consultas analíticas en segundos |
| **Documentación** | Ninguna | README + diagramas + esta guía | Cualquier persona entiende el proyecto |
| **Configuración** | Rutas hardcoded | Centralizado en configure.py | Portable entre entornos |
| **Tipos de datos** | `dtype='object'` para todo | Int64, string, datetime64 | Sin pérdida de precisión |
| **Capa Gold** | Script separado (ejercicio_4) | Integrado: `python -m src.main` | Un comando para todo |

### Ejemplo concreto: el ejercicio_4 vs este proyecto

El `ejercicio_4` original tenía:

```python
# ❌ Todo en un script:
SOURCE_DB = "/opt/airflow/dags/northwind.db"  # Ruta absoluta hardcoded
conn = sqlite3.connect(SOURCE_DB)
# Sin logging, sin manejo de errores, sin validaciones
```

Este proyecto refactoriza eso en:

```python
# ✅ Módulos reutilizables:
config/configure.py  →  PARQUET_SILVER  (ruta configurable)
src/gold/extract_parquet.py  →  extract_parquet()  (lectura con logging)
src/gold/transform/*.py      →  transform_*()  (una función por dimensión)
src/gold/load_gold.py        →  run_gold_load()  (DuckDB + Parquet)
```

---

## 11. Buenas prácticas aplicadas

### 11.1 Principio de responsabilidad única

Cada archivo hace **una cosa** y la hace bien:
- `dim_productos.py` → solo transforma productos
- `parquet_export.py` → solo exporta a Parquet
- `logger.py` → solo configura logging

### 11.2 Manejo de conexiones con `finally`

```python
conn = None
try:
    conn = duckdb.connect(str(gold_db_path))
    # ... operaciones ...
finally:
    if conn is not None:
        conn.close()  # Siempre se cierra, incluso si hay error
```

### 11.3 Validación temprana (fail fast)

```python
if not silver_path.exists():
    raise FileNotFoundError(
        f"Ejecuta primero el pipeline Silver para "
        f"generar los Parquets en: {silver_path}"
    )
```

### 11.4 Separación de configuración y lógica

La configuración (`configure.py`) nunca importa lógica de negocio.
La lógica de negocio (`src/`) nunca contiene rutas hardcoded.

### 11.5 Documentación como parte del código

Cada módulo tiene un docstring que explica:
- **Responsabilidad**: qué hace este módulo
- **Transformación**: cómo transforma los datos
- **Decisiones de diseño**: por qué se eligió una estrategia sobre otra

### 11.6 Idempotencia

El pipeline se puede ejecutar N veces y siempre produce el mismo resultado:
- Silver: UPSERT → no duplica datos
- Gold: DELETE + INSERT → siempre reconstruye desde cero

### 11.7 Logging con contexto

Cada mensaje de log incluye:
- Timestamp preciso (`2026-05-20 10:30:01`)
- Nivel (`INFO`, `WARNING`, `ERROR`)
- Módulo (`src.gold.transform.dim_productos`)
- Mensaje descriptivo (`dim_productos lista | filas=77`)

Esto permite **rastrear** cualquier problema hasta la línea de código exacta.
