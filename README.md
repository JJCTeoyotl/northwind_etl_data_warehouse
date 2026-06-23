# Northwind ETL Project

Pipeline ETL + Data Warehouse completo sobre la base de datos Northwind. Extrae datos desde SQLite, los limpia y normaliza (capas **Bronce → Silver**), y los transforma a un modelo estrella en **Gold** usando DuckDB como motor OLAP.

---

## Tabla de contenidos

- [Descripción general](#descripción-general)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Configuración](#configuración)
- [Ejecución](#ejecución)
- [Salidas generadas](#salidas-generadas)
- [Tablas procesadas](#tablas-procesadas)
- [Arquitectura del pipeline](#arquitectura-del-pipeline)
- [Logging](#logging)
- [Documentación adicional](#documentación-adicional)

---

## Descripción general

El pipeline tiene cuatro fases organizadas en tres capas de datos:

```
Bronce → Silver (SQLite + Parquet) → Gold (DuckDB + Parquet)
```

| Capa | Fase | Módulo | Descripción |
|------|------|--------|-------------|
| **Bronce** | Extract | `src/extract.py` | Lee todas las tablas de `northwind.db` (SQLite) y las normaliza en un diccionario de DataFrames |
| **Silver** | Transform | `src/cleaning_table/` | Limpia cada tabla: valida columnas, maneja nulos, convierte tipos, elimina duplicados |
| **Silver** | Load | `src/load/` | Carga incremental en SQLite (UPSERT), exporta a Parquet y registra metadata de auditoría |
| **Gold** | DW | `src/gold/` | Lee Parquets Silver, construye modelo estrella (5 dimensiones + 1 hecho) y carga en DuckDB + Parquet |

---

## Estructura del proyecto

```
northwind_ETL_proyect/
│
├── README.md                          ← Este archivo
├── requirements.txt                   ← Dependencias del proyecto
│
├── config/
│   └── configure.py                   ← Rutas, PRIMARY KEYS, y GOLD_SCHEMA
│
├── common/
│   └── logger.py                      ← Logger centralizado con rotación diaria
│
├── data/
│   ├── raw/
│   │   └── northwind.db               ← Base de datos fuente (SQLite)
│   ├── output/
│   │   └── northwind_clean.db         ← Silver: datos limpios (SQLite)
│   ├── parquet/
│   │   └── *.parquet                  ← Silver: archivos Parquet por tabla
│   ├── metadata/
│   │   └── etl_metadata.db            ← Historial de ejecuciones del ETL
│   ├── gold/
│   │   └── northwind_gold.db          ← Gold: Data Warehouse (DuckDB)
│   └── parquet_gold/
│       └── *.parquet                  ← Gold: modelo estrella en Parquet
│
├── logs/
│   └── app.log                        ← Logs del pipeline (rotación diaria)
│
├── notebooks/
│   ├── consutas_tablas.ipynb          ← Consultas de exploración
│   └── Extraccion_sqlite_mas_sqlalchemy_para_validacion.ipynb
│
├── src/
│   ├── main.py                        ← Punto de entrada del pipeline
│   ├── extract.py                     ← Extracción desde SQLite
│   ├── extract_opcional.py            ← Versión alternativa de extracción (referencia)
│   ├── orquesta_cleaning.py           ← Orquestador de limpieza
│   │
│   ├── funciones/                     ← Funciones reutilizables de transformación
│   │   ├── __init__.py
│   │   ├── extract_table.py           ← Extrae una tabla del diccionario
│   │   ├── charge_defaul_nulls.py     ← Rellena nulos con valores por defecto
│   │   ├── delete_duplicate.py        ← Elimina filas duplicadas
│   │   ├── datetime_columns.py        ← Convierte columnas a datetime
│   │   ├── logic_nulls.py             ← Registra nulos en logs
│   │   └── required_columns.py        ← Valida columnas obligatorias
│   │
│   ├── cleaning_table/                ← Limpieza específica por tabla
│   │   ├── __init__.py
│   │   ├── Categories.py
│   │   ├── CustomerCustomerDemo.py
│   │   ├── CustomerDemographics.py
│   │   ├── Customers.py
│   │   ├── Employees.py
│   │   ├── EmployeeTerritories.py
│   │   ├── Order_Details.py
│   │   ├── Orders.py
│   │   ├── Products.py
│   │   ├── Regions.py
│   │   ├── Shippers.py
│   │   ├── Suppliers.py
│   │   └── Territories.py
│   │
│   └── load/                          ← Paquete de carga
│       ├── __init__.py
│       ├── orquesta_load.py           ← Director del proceso de carga
│       ├── sqlite_incremental.py      ← UPSERT incremental en SQLite
│       ├── create_table.py            ← Creación dinámica de tablas con PK
│       ├── parquet_export.py          ← Exportación a Parquet
│       ├── metadata.py                ← Registro de auditoría ETL
│       ├── engine.py                  ← Engine SQLAlchemy (utilidad)
│       ├── validation.py              ← Funciones de validación (utilidad)
│       ├── utils.py                   ← Utilidades generales (utilidad)
│       ├── LOAD_PACKAGE_GUIDE.md      ← Manual detallado del paquete load
│       └── LOAD_DIAGRAMS.md           ← Diagramas de flujo del paquete load
│   │
│   └── gold/                          ← CAPA GOLD — Data Warehouse
│       ├── __init__.py
│       ├── extract_parquet.py         ← Lee Parquets de la capa Silver
│       ├── load_gold.py               ← Carga en DuckDB + exporta Parquet
│       └── transform/                 ← Transformaciones a modelo estrella
│           ├── __init__.py
│           ├── dim_productos.py       ← Products + Categories + Suppliers
│           ├── dim_clientes.py        ← Customers
│           ├── dim_empleados.py       ← Employees (full_name)
│           ├── dim_envios.py          ← Shippers
│           ├── dim_tiempo.py          ← Fechas únicas + day/month/year/quarter
│           └── fact_ventas.py         ← Order_Details + Orders
```

---

## Requisitos

- Python **3.10** o superior
- La base de datos fuente `northwind.db` debe estar en `data/raw/`

Ver [requirements.txt](requirements.txt) para las dependencias exactas.

---

## Instalación

### 1. Clonar o descargar el proyecto

```bash
git clone <url-del-repositorio>
cd northwind_ETL_proyect
```

### 2. Crear entorno virtual (recomendado)

```bash
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Verificar que la base de datos fuente existe

```
data/raw/northwind.db
```

Si no existe, descárgala desde cualquier repositorio público de Northwind para SQLite.

> **Nota:** La capa Gold requiere DuckDB, que se instala automáticamente con `pip install -r requirements.txt`. DuckDB es un motor OLAP embebido (sin servidor), como SQLite pero optimizado para análisis de datos.

---

## Configuración

Todas las rutas, claves primarias y el esquema del Data Warehouse se configuran en `config/configure.py`:

```python
# Rutas de datos
SOURCE_DATA    = data/raw/northwind.db        # Fuente original (SQLite)
CLEAN_DATA     = data/output/                 # Silver: SQLite limpio
PARQUET_DATA   = data/parquet/                # Silver: Parquet
METADATA_LOAD  = data/metadata/               # Auditoría
PARQUET_SILVER = data/parquet/                # Alias semántico: entrada de Gold
GOLD_DATA      = data/gold/                   # Gold: DuckDB (Data Warehouse)
PARQUET_GOLD   = data/parquet_gold/           # Gold: Parquet modelo estrella

# Primary Keys (para UPSERT incremental en Silver)
PRIMARY_KEYS = { ... }

# Esquema del modelo estrella (Gold / Data Warehouse)
GOLD_SCHEMA = {
    "dim_productos":  [...],   # 6 columnas: product_id, product_name, category, ...
    "dim_clientes":   [...],   # 6 columnas: customer_id, company_name, contact_name, ...
    "dim_empleados":  [...],   # 7 columnas: employee_id, full_name, title, ...
    "dim_envios":     [...],   # 3 columnas: shipper_id, company_name, phone
    "dim_tiempo":     [...],   # 5 columnas: order_date, day, month, year, quarter
    "fact_ventas":    [...],   # 9 columnas: order_id, product_id, customer_id, ...
}
```

Las tablas `CustomerCustomerDemo` y `CustomerDemographics` no tienen PK definida porque están vacías en Northwind. Se cargan con estrategia `append`.

---

## Ejecución

Desde la raíz del proyecto:

```bash
python -m src.main
```

El pipeline ejecuta las tres fases en secuencia y muestra el progreso en consola. Los logs completos se guardan en `logs/app.log`.

### Salida esperada en consola

```
2026-05-20 10:30:00 | INFO | ... | ========== INICIO EXTRACCION ==========
2026-05-20 10:30:00 | INFO | ... | Extrayendo datos desde: .../northwind.db
2026-05-20 10:30:01 | INFO | ... | Extraccion finalizada correctamente
2026-05-20 10:30:01 | INFO | ... | ========== INICIO LIMPIEZA ==========
...
2026-05-20 10:30:03 | INFO | ... | ========== INICIO LOAD ==========
2026-05-20 10:30:03 | INFO | ... | INICIANDO LOAD PIPELINE
2026-05-20 10:30:03 | INFO | ... | ✓ Categories procesada | filas=8 | tiempo=0.012s
2026-05-20 10:30:03 | INFO | ... | ✓ Customers procesada  | filas=91 | tiempo=0.018s
...
2026-05-20 10:30:05 | INFO | ... | LOAD PIPELINE FINALIZADO
2026-05-20 10:30:05 | INFO | ... | ========== ETL FINALIZADO ==========
```

---

## Salidas generadas

Después de ejecutar el pipeline se generan los siguientes archivos:

### `data/output/northwind_clean.db`
Base de datos SQLite con todas las tablas limpias y normalizadas. Soporta re-ejecución incremental: los registros existentes se actualizan, los nuevos se insertan.

### `data/parquet/*.parquet`
Un archivo Parquet por tabla, con compresión snappy. Preserva los tipos de datos exactos (incluyendo `datetime64`). Las tablas vacías generan un archivo con el esquema correcto pero sin filas.

```
data/parquet/
├── Categories.parquet
├── CustomerCustomerDemo.parquet    ← vacío, con esquema
├── CustomerDemographics.parquet    ← vacío, con esquema
├── Customers.parquet
├── Employees.parquet
├── EmployeeTerritories.parquet
├── Order_Details.parquet
├── Orders.parquet
├── Products.parquet
├── Regions.parquet
├── Shippers.parquet
├── Suppliers.parquet
└── Territories.parquet
```

### `data/metadata/etl_metadata.db`
Base de datos SQLite con el historial de todas las ejecuciones del ETL. Tabla `etl_metadata`:

| Campo | Descripción |
|-------|-------------|
| `table_name` | Nombre de la tabla procesada |
| `rows_processed` | Filas procesadas (0 si falló o estaba vacía) |
| `status` | `SUCCESS` o `FAILED` |
| `execution_time_seconds` | Tiempo de procesamiento en segundos |
| `load_timestamp` | Fecha y hora de la ejecución (ISO 8601) |

---

### `data/gold/northwind_gold.db`
Base de datos **DuckDB** con el modelo estrella (Data Warehouse). Contiene 6 tablas:

| Tabla | Tipo | Filas | Columnas |
|-------|------|-------|----------|
| `dim_productos` | Dimensión | 77 | product_id, product_name, category, supplier_name, unit_price, units_in_stock |
| `dim_clientes` | Dimensión | 93 | customer_id, company_name, contact_name, city, region, country |
| `dim_empleados` | Dimensión | 9 | employee_id, full_name, title, hire_date, city, region, country |
| `dim_envios` | Dimensión | 3 | shipper_id, company_name, phone |
| `dim_tiempo` | Dimensión | 4,053 | order_date, day, month, year, quarter |
| `fact_ventas` | Hechos | 609,283 | order_id, product_id, customer_id, employee_id, shipper_id, order_date, unit_price, quantity, discount |

### `data/parquet_gold/*.parquet`
Exportación del modelo estrella en formato Parquet, uno por tabla:

```
data/parquet_gold/
├── dim_productos.parquet
├── dim_clientes.parquet
├── dim_empleados.parquet
├── dim_envios.parquet
├── dim_tiempo.parquet
└── fact_ventas.parquet
```

---

## Tablas procesadas

| Tabla | Filas aprox. | PK | Notas |
|-------|-------------|-----|-------|
| Categories | 8 | CategoryID | Contiene columna BLOB `Picture` (se excluye del SQLite) |
| CustomerCustomerDemo | 0 | — | Vacía en Northwind. Tabla puente many-to-many |
| CustomerDemographics | 0 | — | Vacía en Northwind |
| Customers | 91 | CustomerID | |
| Employees | 9 | EmployeeID | Contiene columna BLOB `Photo` (se excluye del SQLite) |
| EmployeeTerritories | 49 | EmployeeID + TerritoryID | PK compuesta. Solo PKs, sin columnas adicionales |
| Order_Details | 2155 | OrderID + ProductID | PK compuesta. Nulos se eliminan (integridad transaccional) |
| Orders | 830 | OrderID | Contiene columnas datetime: OrderDate, RequiredDate, ShippedDate |
| Products | 77 | ProductID | Columnas nullable: SupplierID, CategoryID (Int64) |
| Regions | 4 | RegionID | Catálogo maestro con validación estricta |
| Shippers | 3 | ShipperID | |
| Suppliers | 29 | SupplierID | |
| Territories | 53 | TerritoryID | TerritoryID es string (contiene ceros a la izquierda) |

---

## Arquitectura del pipeline

```
src/main.py
    │
    ├── 1. extract_data()              src/extract.py
    │      └── Lee northwind.db (SQLite) con SQLAlchemy + pandas
    │          Retorna: Dict[str, pd.DataFrame]   ← CAPA BRONCE
    │
    ├── 2. cleaning_data()             src/orquesta_cleaning.py
    │      └── Limpia cada tabla: nulos, tipos, duplicados
    │          Retorna: Dict[str, pd.DataFrame]   ← CAPA SILVER (en memoria)
    │
    ├── 3. run_load_pipeline()         src/load/orquesta_load.py
    │      ├── Con PK  → UPSERT incremental en SQLite
    │      ├── Sin PK  → df.to_sql(append)
    │      ├── Siempre → export_to_parquet()
    │      └── Siempre → register_metadata()      ← CAPA SILVER (persistida)
    │
    └── 4. GOLD (Data Warehouse)       src/gold/
           ├── extract_parquet()       ← Lee Parquets Silver
           ├── transform_*()           ← Construye modelo estrella
           │   ├── dim_productos (Products + Categories + Suppliers)
           │   ├── dim_clientes  (Customers)
           │   ├── dim_empleados (Employees)
           │   ├── dim_envios    (Shippers)
           │   ├── dim_tiempo    (Orders → fechas únicas)
           │   └── fact_ventas   (Orders + Order_Details)
           └── run_gold_load()         ← DuckDB + Parquet Gold
```

### Estrategias de carga por capa

| Capa | Motor | Estrategia | Descripción |
|------|-------|-----------|-------------|
| **Silver** | SQLite | UPSERT incremental | `INSERT ... ON CONFLICT DO UPDATE` — actualiza si existe, inserta si no |
| **Gold** | DuckDB | Full refresh | `DELETE + INSERT` en cada ejecución. El DW siempre se reconstruye desde Silver |

### DuckDB como motor del Data Warehouse

[DuckDB](https://duckdb.org/) es un motor OLAP embebido que reemplaza a SQLite en la capa Gold porque:

| Característica | SQLite | DuckDB |
|---------------|--------|--------|
| Orientación | OLTP (transaccional) | OLAP (analítico) |
| Almacenamiento | Row-oriented | Columnar |
| Velocidad agregaciones | Lento en SUM/AVG sobre millones de filas | 10-100x más rápido |
| Lectura Parquet | No nativa | Nativa (`SELECT * FROM 'file.parquet'`) |
| Exportación Parquet | pandas.to_parquet() | `COPY table TO 'file.parquet'` (nativa) |

Ejemplo de consulta analítica en DuckDB:

```python
import duckdb
conn = duckdb.connect("data/gold/northwind_gold.db")

conn.execute("""
    SELECT p.category,
           COUNT(DISTINCT f.order_id) AS pedidos,
           ROUND(SUM(f.unit_price * f.quantity * (1 - f.discount)), 2) AS ventas_totales
    FROM fact_ventas f
    JOIN dim_productos p ON f.product_id = p.product_id
    GROUP BY p.category
    ORDER BY ventas_totales DESC
""").fetchall()
```

---

## Logging

El sistema de logging escribe en dos destinos simultáneamente:

- **Consola:** nivel INFO — muestra el progreso en tiempo real
- **Archivo:** `logs/app.log` — nivel INFO con rotación diaria, retención de 7 días

Formato:
```
2026-05-20 10:30:01 | INFO | src.extract | Tabla 'Orders' extraída como 'Orders'. Rows: 830
```

Los archivos rotados se nombran automáticamente:
```
logs/app.log
logs/app.log.2026-05-19
logs/app.log.2026-05-18
...
```

---

## Documentación adicional

### Paquete `src/load/` (capa Silver)

- **`src/load/LOAD_PACKAGE_GUIDE.md`** — Manual completo del paquete de carga: qué hace cada función, por qué se tomó cada decisión de diseño, bugs corregidos, y guía para replicar el patrón en otros proyectos.

- **`src/load/LOAD_DIAGRAMS.md`** — 9 diagramas Mermaid del flujo del pipeline, incluyendo el flujo de UPSERT, manejo de tablas vacías y mapa de dependencias entre módulos.

### Documentación general del pipeline (raíz del proyecto)

- **`ARCHITECTURE.md`** — 8 diagramas Mermaid de la arquitectura completa (Bronce → Silver → Gold): modelo estrella, flujo por capa, estrategias de carga, DuckDB vs SQLite, dependencias entre módulos, secuencia de ejecución y comparación profesional vs principiante.

- **`PIPELINE_GUIDE.md`** — Guía técnica detallada de todo el pipeline: qué hace cada paso (extracción, limpieza, carga Silver, carga Gold), por qué se hace así, por qué es la mejor práctica, comparación con enfoques no profesionales, y 7 buenas prácticas de ingeniería de datos aplicadas.

> Los diagramas Mermaid se renderizan en VS Code con la extensión "Markdown Preview Mermaid Support" (`Cmd+Shift+V`).
