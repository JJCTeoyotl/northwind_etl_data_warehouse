# Diagramas de Arquitectura — Northwind ETL + DW

> Documento de diagramas del pipeline completo: capas Bronce, Silver y Gold.
> Los diagramas usan sintaxis Mermaid y se renderizan en VS Code con la
> extensión "Markdown Preview Mermaid Support" (`Cmd+Shift+V`).

---

## Índice de diagramas

1. [Arquitectura general del pipeline](#1-arquitectura-general-del-pipeline)
2. [Flujo detallado por capa](#2-flujo-detallado-por-capa)
3. [Modelo estrella Gold (Data Warehouse)](#3-modelo-estrella-gold-data-warehouse)
4. [Estrategias de carga: Silver vs Gold](#4-estrategias-de-carga-silver-vs-gold)
5. [DuckDB vs SQLite en Gold](#5-duckdb-vs-sqlite-en-gold)
6. [Mapa de dependencias entre módulos](#6-mapa-de-dependencias-entre-módulos)
7. [Flujo de una ejecución completa](#7-flujo-de-una-ejecución-completa)
8. [Comparación: proyecto profesional vs principiante](#8-comparación-proyecto-profesional-vs-principiante)

---

## 1. Arquitectura general del pipeline

```mermaid
graph TB
    subgraph BRONCE["🟤 CAPA BRONCE (Raw)"]
        SQLITE[(northwind.db<br/>SQLite)]
        EXTRACT[src/extract.py<br/>Extracción con SQLAlchemy]
    end

    subgraph SILVER["⚪ CAPA SILVER (Clean)"]
        CLEAN[src/orquesta_cleaning.py<br/>13 limpiadores por tabla]
        CLEANDB[(northwind_clean.db<br/>SQLite)]
        PARQUET[(*.parquet<br/>13 archivos)]
        META[(etl_metadata.db<br/>Auditoría)]
    end

    subgraph GOLD["🟡 CAPA GOLD (Data Warehouse)"]
        EXTRACT_PQ[src/gold/extract_parquet.py<br/>Lee 8 Parquets Silver]
        TRANSFORM[src/gold/transform/<br/>6 transformaciones]
        GOLDDB[(northwind_gold.db<br/>DuckDB)]
        GOLDPQ[(*.parquet Gold<br/>6 archivos modelo estrella)]
    end

    SQLITE -->|1. Extract| EXTRACT
    EXTRACT -->|dict[str, DataFrame]| CLEAN
    CLEAN -->|2. Load Silver| CLEANDB
    CLEAN -->|3. Export Parquet| PARQUET
    CLEAN -->|4. Metadata| META
    PARQUET -->|5. Extract Parquet| EXTRACT_PQ
    EXTRACT_PQ -->|dict[str, DataFrame]| TRANSFORM
    TRANSFORM -->|6. Load Gold DuckDB| GOLDDB
    TRANSFORM -->|7. Export Parquet Gold| GOLDPQ

    style BRONCE fill:#d4a574,color:#000
    style SILVER fill:#ccc,color:#000
    style GOLD fill:#f0d060,color:#000
```

---

## 2. Flujo detallado por capa

```mermaid
flowchart LR
    subgraph EXT["1. Extracción<br/>(Bronce)"]
        A1[SQLite<br/>northwind.db] --> A2[SQLAlchemy<br/>inspector.get_table_names]
        A2 --> A3[13 tablas<br/>normalizadas]
        A3 --> A4[Dict[str,<br/>pd.DataFrame]]
    end

    subgraph TRANS["2. Transformación<br/>(Silver)"]
        B1[Por cada tabla...] --> B2[Validar<br/>columnas]
        B2 --> B3[Manejar<br/>nulos]
        B3 --> B4[Convertir<br/>tipos]
        B4 --> B5[Eliminar<br/>duplicados]
        B5 --> B6[Dict[str,<br/>pd.DataFrame]]
    end

    subgraph LOAD["3. Carga Silver"]
        C1{¿Tiene PK?}
        C1 -->|Sí| C2[UPSERT<br/>incremental]
        C1 -->|No| C3[Append<br/>controlado]
        C2 --> C4[(SQLite<br/>northwind_clean.db)]
        C3 --> C4
        C4 --> C5[Exportar<br/>Parquet]
        C4 --> C6[Registrar<br/>Metadata]
    end

    subgraph GOLD["4. Carga Gold<br/>(Data Warehouse)"]
        D1[Leer 8<br/>Parquets Silver] --> D2[Transformar<br/>a modelo estrella]
        D2 --> D3[Crear tablas<br/>DuckDB]
        D3 --> D4[INSERT<br/>full refresh]
        D4 --> D5[(DuckDB<br/>northwind_gold.db)]
        D4 --> D6[COPY TO<br/>Parquet Gold]
    end

    EXT --> TRANS --> LOAD --> GOLD
```

---

## 3. Modelo estrella Gold (Data Warehouse)

```mermaid
erDiagram
    dim_productos ||--o{ fact_ventas : tiene
    dim_clientes  ||--o{ fact_ventas : realiza
    dim_empleados ||--o{ fact_ventas : atiende
    dim_envios    ||--o{ fact_ventas : transporta
    dim_tiempo    ||--o{ fact_ventas : ocurre

    dim_productos {
        int     product_id      PK
        string  product_name
        string  category
        string  supplier_name
        float   unit_price
        int     units_in_stock
    }

    dim_clientes {
        string  customer_id     PK
        string  company_name
        string  contact_name
        string  city
        string  region
        string  country
    }

    dim_empleados {
        int     employee_id     PK
        string  full_name
        string  title
        string  hire_date
        string  city
        string  region
        string  country
    }

    dim_envios {
        int     shipper_id      PK
        string  company_name
        string  phone
    }

    dim_tiempo {
        string  order_date      PK
        int     day
        int     month
        int     year
        int     quarter
    }

    fact_ventas {
        int     order_id        FK
        int     product_id      FK
        string  customer_id     FK
        int     employee_id     FK
        int     shipper_id      FK
        string  order_date      FK
        float   unit_price
        int     quantity
        float   discount
    }
```

---

## 4. Estrategias de carga: Silver vs Gold

```mermaid
flowchart TD
    subgraph SILVER_CARGA["CARGA SILVER — UPSERT incremental"]
        SC1[DataFrame limpio] --> SC2{¿Existe PK<br/>en configure.py?}
        SC2 -->|Sí| SC3[Construir SQL<br/>INSERT ... ON CONFLICT<br/>DO UPDATE SET]
        SC2 -->|No| SC4[df.to_sql<br/>if_exists='append']
        SC3 --> SC5[(SQLite<br/>northwind_clean.db)]
        SC4 --> SC5
        SC5 --> SC6[Re-ejecutable<br/>sin duplicados]
    end

    subgraph GOLD_CARGA["CARGA GOLD — Full Refresh"]
        GC1[DataFrames<br/>transformados] --> GC2[DELETE FROM<br/>fact_ventas]
        GC2 --> GC3[DELETE FROM<br/>dim_tiempo]
        GC3 --> GC4[DELETE FROM<br/>dim_*]
        GC4 --> GC5[INSERT INTO<br/>dim_*]
        GC5 --> GC6[INSERT INTO<br/>fact_ventas]
        GC6 --> GC7[(DuckDB<br/>northwind_gold.db)]
        GC7 --> GC8[COPY TO Parquet]
    end

    SC6 -.->|Silver genera<br/>Parquet| GC1
```

---

## 5. DuckDB vs SQLite en Gold

```mermaid
graph LR
    subgraph SQLITE["SQLite en Gold (ejercicio_4 original)"]
        S1[to_sql()<br/>row by row] --> S2[pandas<br/>to_parquet]
        S2 --> S3[Lento en<br/>SUM/AVG]
    end

    subgraph DUCKDB["DuckDB en Gold (este proyecto)"]
        D1[INSERT INTO<br/>columnar] --> D2[COPY TO<br/>nativo]
        D2 --> D3[10-100x más<br/>rápido]
    end

    SQLITE -->|"❌"| MENOS["Menos profesional:<br/>- Sin tipado columnar<br/>- Sin compresión<br/>- Sin paralelismo"]
    DUCKDB -->|"✅"| MAS["Más profesional:<br/>- Almacenamiento columnar<br/>- Compresión nativa<br/>- Ejecución paralela<br/>- SQL analítico completo"]

    style SQLITE fill:#ffcccc,color:#000
    style DUCKDB fill:#ccffcc,color:#000
```

---

## 6. Mapa de dependencias entre módulos

```mermaid
graph TB
    MAIN[src/main.py] --> EXT[src/extract.py]
    MAIN --> ORQ[src/orquesta_cleaning.py]
    MAIN --> LOAD[src/load/orquesta_load.py]
    MAIN --> GOLD[src/gold/]

    EXT -->|SQLAlchemy| DB[(northwind.db)]

    ORQ --> CAT[src/cleaning_table/Categories.py]
    ORQ --> CUS[src/cleaning_table/Customers.py]
    ORQ --> EMP[src/cleaning_table/Employees.py]
    ORQ --> ORD[src/cleaning_table/Orders.py]
    ORQ --> ODT[src/cleaning_table/Order_Details.py]
    ORQ --> PRD[src/cleaning_table/Products.py]
    ORQ --> SHP[src/cleaning_table/Shippers.py]
    ORQ --> SUP[src/cleaning_table/Suppliers.py]
    ORQ --> TER[src/cleaning_table/Territories.py]
    ORQ --> REG[src/cleaning_table/Regions.py]
    ORQ --> CCD[src/cleaning_table/CustomerCustomerDemo.py]
    ORQ --> CDG[src/cleaning_table/CustomerDemographics.py]
    ORQ --> ETR[src/cleaning_table/EmployeeTerritories.py]

    CAT --> FUNC[src/funciones/*]
    CUS --> FUNC

    LOAD --> SQLINC[src/load/sqlite_incremental.py]
    LOAD --> PARQ[src/load/parquet_export.py]
    LOAD --> META[src/load/metadata.py]

    GOLD --> EXT_PQ[src/gold/extract_parquet.py]
    GOLD --> D_PROD[src/gold/transform/dim_productos.py]
    GOLD --> D_CLI[src/gold/transform/dim_clientes.py]
    GOLD --> D_EMP[src/gold/transform/dim_empleados.py]
    GOLD --> D_ENV[src/gold/transform/dim_envios.py]
    GOLD --> D_TMP[src/gold/transform/dim_tiempo.py]
    GOLD --> F_VEN[src/gold/transform/fact_ventas.py]
    GOLD --> LD_G[src/gold/load_gold.py]

    EXT_PQ -->|Lee 8 parquets| PARQ
    D_PROD --> LD_G
    D_CLI --> LD_G
    D_EMP --> LD_G
    D_ENV --> LD_G
    D_TMP --> LD_G
    F_VEN --> LD_G

    LD_G --> DUCK[(DuckDB<br/>northwind_gold.db)]
    LD_G --> GOLD_PQ[(Parquets Gold)]

    style MAIN fill:#4488ff,color:#fff
    style GOLD fill:#f0d060,color:#000
    style LOAD fill:#88ccff,color:#000
```

---

## 7. Flujo de una ejecución completa

```mermaid
sequenceDiagram
    participant M as main.py
    participant E as extract.py
    participant C as orquesta_cleaning.py
    participant L as load/orquesta_load.py
    participant G as gold/

    M->>E: 1. extract_data()
    E-->>M: dict[13 DataFrames]
    M->>C: 2. cleaning_data(dataframes)
    C-->>M: dict[13 DataFrames clean]
    M->>L: 3. run_load_pipeline(clean_tables)
    L->>L: UPSERT 13 tablas en SQLite
    L->>L: Exportar 13 Parquets
    L->>L: Registrar metadata
    L-->>M: OK
    M->>G: 4. Iniciar Gold
    G->>G: extract_parquet() → 8 DataFrames
    G->>G: transform_*() → 6 tablas estrella
    G->>G: run_gold_load() → DuckDB + Parquet
    G-->>M: OK
    M-->>M: ETL + DW COMPLETO
```

---

## 8. Comparación: proyecto profesional vs principiante

```mermaid
graph LR
    subgraph PRINC["🚫 Proyecto principiante"]
        P1[Script único<br/>todo en un .py]
        P2[Sin logging<br/>print() por todos lados]
        P3[Sin manejo de errores<br/>try/except genérico]
        P4[Sin tipos de datos<br/>todo object]
        P5[Sin documentación<br/>0 comentarios]
        P6[Sin separación<br/>por capas]
    end

    subgraph PROF["✅ Proyecto profesional (este)"]
        R1[Código modular<br/>20+ archivos organizados]
        R2[Logger centralizado<br/>archivo + consola + rotación]
        R3[Manejo de errores<br/>por tabla + metadata FAILED]
        R4[Tipos nullable<br/>Int64, string, datetime]
        R5[Documentación<br/>comentarios + README + diagramas]
        R6[3 capas<br/>Bronce → Silver → Gold]
    end

    PRINC -->|vs| PROF

    style PRINC fill:#ffcccc,color:#000
    style PROF fill:#ccffcc,color:#000
```

### Tabla comparativa detallada

| Aspecto | Proyecto principiante | Este proyecto | Beneficio |
|---------|----------------------|---------------|-----------|
| **Estructura** | 1 script de 500 líneas | 20+ módulos organizados | Mantenible, testeable, escalable |
| **Logging** | `print()` | Logger con rotación diaria | Auditoría, debugging, producción |
| **Errores** | `except: pass` | Por tabla + metadata FAILED | No pierde datos, trazabilidad |
| **Formatos** | Solo CSV | SQLite + Parquet + DuckDB | Estándar industria, compresión |
| **Incremental** | No soportado | UPSERT con ON CONFLICT | Re-ejecutable sin duplicados |
| **Data Warehouse** | No existe | Modelo estrella en DuckDB | Analíticas rápidas, negocio |
| **Documentación** | Ninguna | README + diagramas + guías | Incorporación rápida, colaboración |
| **Configuración** | Hardcoded paths | Centralizado en configure.py | Portable, configurable |
| **Tipos de datos** | Inferencia pandas | Nullable types + conversión explícita | Sin pérdida de información |
