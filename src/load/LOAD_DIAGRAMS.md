# 📊 Diagramas del Paquete `src/load`

> Todos los diagramas usan sintaxis **Mermaid**, que se renderiza automáticamente en VS Code (con extensión "Markdown Preview Mermaid Support"), GitHub, GitLab y Notion.
> Para ver la vista previa en VS Code: `Cmd+Shift+V` (Mac) o `Ctrl+Shift+V` (Windows).

---

## Diagrama 1 — Arquitectura general del paquete

```mermaid
graph TD
    subgraph ENTRADA["📥 ENTRADA"]
        MAIN["main.py\nrun_load_pipeline(tables)"]
    end

    subgraph ORQUESTADOR["🎯 ORQUESTADOR — orquesta_load.py"]
        ORC["run_load_pipeline()\n• Crea directorios\n• Abre conexiones SQLite\n• Itera cada tabla\n• Cierra conexiones (finally)"]
    end

    subgraph MODULOS["⚙️ MÓDULOS ACTIVOS"]
        INC["sqlite_incremental.py\nincremental_load_sqlite()\nUPSERT — tablas CON PK"]
        CRT["create_table.py\ncreate_table_sqlite()\nCrea tabla con PK real"]
        PAR["parquet_export.py\nexport_to_parquet()\nGuarda .parquet\n(incluso vacíos)"]
        META["metadata.py\nregister_metadata()\nRegistra auditoría"]
        TOSQL["pandas df.to_sql()\nappend — tablas SIN PK"]
    end

    subgraph SOPORTE["🔧 MÓDULOS DE SOPORTE (disponibles)"]
        ENG["engine.py\ncreate_sqlite_engine()"]
        VAL["validation.py\ntable_exists()\nvalidate_empty_dataframe()\nvalidate_primary_keys()"]
        UTL["utils.py\ngenerate_timestamp()\ncreate_merge_key()"]
    end

    subgraph SALIDA["💾 SALIDA EN DISCO"]
        DB["data/output/\nnorthwind_clean.db\n(todas las tablas,\nincluso vacías)"]
        PQ["data/parquet/\n*.parquet\n(incluso vacíos\ncon esquema)"]
        MD["data/metadata/\netl_metadata.db\n(historial acumulado)"]
    end

    subgraph CONFIG["⚙️ CONFIGURACIÓN"]
        CFG["config/configure.py\nCLEAN_DATA\nPARQUET_DATA\nMETADATA_LOAD\nPRIMARY_KEYS"]
    end

    MAIN --> ORC
    CFG --> ORC
    ORC -->|"tablas CON PK"| INC
    ORC -->|"tablas SIN PK"| TOSQL
    ORC --> PAR
    ORC --> META
    INC --> CRT
    INC --> DB
    TOSQL --> DB
    PAR --> PQ
    META --> MD

    style ENTRADA fill:#4a90d9,color:#fff,stroke:#2c5f8a
    style ORQUESTADOR fill:#e67e22,color:#fff,stroke:#a04000
    style MODULOS fill:#27ae60,color:#fff,stroke:#1a7a40
    style SOPORTE fill:#8e44ad,color:#fff,stroke:#5b2c6f
    style SALIDA fill:#2c3e50,color:#fff,stroke:#1a252f
    style CONFIG fill:#7f8c8d,color:#fff,stroke:#4d5656
```

---

## Diagrama 2 — Flujo completo de `run_load_pipeline` (corregido)

```mermaid
flowchart TD
    A([▶ run_load_pipeline\ntables: dict]) --> B

    B["📁 Crear directorios\ndata/output/ data/parquet/ data/metadata/"]
    B --> C

    C["🔌 Abrir conexiones SQLite\noutput_conn → northwind_clean.db\nmetadata_conn → etl_metadata.db"]
    C --> D

    D{{"🔄 Para cada tabla\nen el diccionario"}}
    D --> E["⏱️ start_time = time.time()"]
    E --> F["🔑 primary_keys = PRIMARY_KEYS.get(table_name)\n→ None si no está en configure.py"]

    F --> G{¿Tiene PRIMARY KEY\nen configure.py?}

    G -- "SÍ\n11 tablas" --> H["✅ incremental_load_sqlite()\nUPSERT con ON CONFLICT\n(una sola llamada)"]

    G -- "NO\nCustomerCustomerDemo\nCustomerDemographics" --> I["📎 df.to_sql(\n  if_exists='append'\n)\nNo destruye datos previos"]

    H --> J
    I --> J

    J["📦 export_to_parquet()\nSiempre, incluso si df está vacío\n→ genera esquema aunque no haya filas"]
    J --> K["⏱️ execution_time = round(time.time() - start_time, 4)"]
    K --> L["📋 register_metadata()\nstatus='SUCCESS'\nrows=len(df)\ntime=execution_time"]

    L --> M{¿Más tablas?}
    M -- SÍ --> D
    M -- NO --> N["✅ LOAD PIPELINE FINALIZADO"]

    H -- ❌ Error --> ERR1
    I -- ❌ Error --> ERR1
    J -- ❌ Error --> ERR1
    ERR1["🚨 logger.exception()\nRegistrar error con traceback"]
    ERR1 --> ERR2["📋 register_metadata()\nstatus='FAILED'\nrows=0"]
    ERR2 --> M

    N --> FIN
    ERR2 --> FIN

    FIN["🔒 finally:\noutput_conn.close()\nmetadata_conn.close()\n→ siempre se ejecuta"]
    FIN --> STOP([⏹ FIN])

    style A fill:#27ae60,color:#fff
    style STOP fill:#c0392b,color:#fff
    style G fill:#f39c12,color:#fff
    style M fill:#f39c12,color:#fff
    style ERR1 fill:#e74c3c,color:#fff
    style ERR2 fill:#e74c3c,color:#fff
    style H fill:#2980b9,color:#fff
    style I fill:#8e44ad,color:#fff
    style N fill:#27ae60,color:#fff
    style FIN fill:#2c3e50,color:#fff
```

---

## Diagrama 3 — Flujo interno de `incremental_load_sqlite` (corregido)

```mermaid
flowchart TD
    A([▶ incremental_load_sqlite\nconn, table_name, df, primary_keys]) --> B

    B["🔍 Consultar sqlite_master\nSELECT name FROM sqlite_master\nWHERE type='table' AND name=?\n(parámetro posicional, no f-string)"]
    B --> C{¿Existe\nla tabla?}

    C -- NO --> D["🧹 df_schema = df.copy()\nEliminar BLOBs del esquema\n(Picture, Photo)\n→ tabla SQLite no tendrá\ncolumnas que nunca se llenan"]
    D --> E["🏗️ create_table_sqlite()\nCREATE TABLE IF NOT EXISTS\ncon PRIMARY KEY definida"]
    C -- SÍ --> F
    E --> F

    F["📋 df_work = df.copy()\nCopia de trabajo\n(no modifica el df original\nque se usará para Parquet)"]
    F --> G

    G["🗑️ Eliminar BLOBs de df_work\n['Picture', 'Photo']\nNo aportan valor analítico"]
    G --> H

    H["📅 Convertir datetime → TEXT\nselect_dtypes('datetime64')\ncol.astype(str).replace('NaT', None)\n→ NaT se convierte a NULL real\n   no a la cadena 'NaT'"]
    H --> I

    I{¿df_work\nestá vacío?}
    I -- SÍ --> J["ℹ️ logger.info()\nTabla ya creada en paso anterior\nreturn  ← salir sin error\n(tabla existe en SQLite sin filas)"]
    I -- NO --> K

    K["🔧 Construir SQL dinámico\ncolumns_sql, placeholders, pk_sql\nupdate_columns = cols que NO son PK"]
    K --> L{¿Existen columnas\nadicionales a las PK?}

    L -- "SÍ\nTabla normal" --> M["📝 UPSERT con DO UPDATE SET\nINSERT INTO tabla (cols)\nVALUES (?)\nON CONFLICT (pk)\nDO UPDATE SET col=excluded.col\n\n'excluded' = valores nuevos\nque causaron el conflicto"]

    L -- "NO\nSolo PKs\n(EmployeeTerritories)" --> N["📝 UPSERT con DO NOTHING\nINSERT INTO tabla (cols)\nVALUES (?)\nON CONFLICT (pk)\nDO NOTHING\n\nNo hay nada que actualizar"]

    M --> O
    N --> O

    O["⚡ data = df_work.values.tolist()\nConvertir DataFrame a lista de listas\n[[val1,val2,...],[val1,val2,...]]"]
    O --> P["🚀 cursor.executemany(sql, data)\nEjecuta UPSERT para todas las filas\nen una sola transacción"]
    P --> Q["💾 conn.commit()\nConfirmar cambios en disco"]
    Q --> R([✅ UPSERT completado])

    P -- ❌ Error --> ERR["🚨 conn.rollback()\nDeshacer todos los cambios\nde esta tabla\nraise → propagar a orquesta_load"]

    style A fill:#27ae60,color:#fff
    style R fill:#27ae60,color:#fff
    style J fill:#f39c12,color:#fff
    style ERR fill:#e74c3c,color:#fff
    style M fill:#2980b9,color:#fff
    style N fill:#8e44ad,color:#fff
    style C fill:#f39c12,color:#fff
    style I fill:#f39c12,color:#fff
    style L fill:#f39c12,color:#fff
```

---

## Diagrama 4 — Flujo de `parquet_export` con manejo de vacíos

```mermaid
flowchart TD
    A([▶ export_to_parquet\ndf, table_name, parquet_path]) --> B

    B["📁 parquet_path.mkdir(parents=True, exist_ok=True)\nCrea directorio si no existe"]
    B --> C["📄 output_file = parquet_path / f'{table_name}.parquet'"]
    C --> D{¿df.empty?\n¿0 filas?}

    D -- "SÍ\nCustomerCustomerDemo\nCustomerDemographics" --> E

    E["🔄 Convertir esquema pandas → Arrow\narrow_schema = pa.Schema.from_pandas(df)\n\n¿Por qué no df.to_parquet() directo?\npyarrow falla con tipos nullable\n(Int64, string) en arrays vacíos\nporque no puede inferir el tipo Arrow"]
    E --> F["📋 empty_table = arrow_schema.empty_table()\nTabla Arrow vacía con esquema correcto"]
    F --> G["💾 pq.write_table(empty_table, output_file)\nEscribe .parquet con 0 filas\npero con columnas y tipos correctos"]
    G --> H(["✅ Parquet vacío generado\n(esquema preservado para\nherramientas downstream)"])

    D -- "NO\nTiene datos" --> I["💾 df.to_parquet(\n  engine='pyarrow'\n  compression='snappy'\n  index=False\n)\nExporta con tipos datetime reales\n(no strings como en SQLite)"]
    I --> J(["✅ Parquet con datos generado"])

    style A fill:#27ae60,color:#fff
    style H fill:#27ae60,color:#fff
    style J fill:#27ae60,color:#fff
    style D fill:#f39c12,color:#fff
    style E fill:#e67e22,color:#fff
```

---

## Diagrama 5 — Flujo de `create_table_sqlite`

```mermaid
flowchart TD
    A([▶ create_table_sqlite\nconn, table_name, df_sin_blobs, primary_keys]) --> B

    B["🔄 Para cada columna del DataFrame\n(ya sin columnas BLOB)"]
    B --> C["🔀 pandas_to_sqlite_type(dtype)"]

    C --> D{Tipo pandas}
    D -- "int64 / Int64" --> E["INTEGER\nEnteros 1-8 bytes"]
    D -- "float64" --> F["REAL\nIEEE 754 8 bytes"]
    D -- "datetime64" --> G["TEXT\nISO 8601 string"]
    D -- "bool" --> H["INTEGER\n0=False 1=True"]
    D -- "string/object/category" --> I["TEXT"]

    E --> J
    F --> J
    G --> J
    H --> J
    I --> J

    J["📋 column_definitions.append\n'\"NombreCol\" TIPO'"]
    J --> K{¿Más columnas?}
    K -- SÍ --> B
    K -- NO --> L

    L["🔑 pk_sql = '\"col1\"' o '\"col1\", \"col2\"'\nPK simple o compuesta"]
    L --> M

    M["📝 CREATE TABLE IF NOT EXISTS 'tabla' (\n  col1 TIPO,\n  col2 TIPO,\n  ...\n  PRIMARY KEY (pk_cols)\n)\n\nIF NOT EXISTS → idempotente:\nse puede llamar múltiples veces\nsin error"]
    M --> N["⚡ cursor.execute(create_query)"]
    N --> O["💾 conn.commit()"]
    O --> P([✅ Tabla lista en SQLite])

    style A fill:#27ae60,color:#fff
    style P fill:#27ae60,color:#fff
    style D fill:#f39c12,color:#fff
    style K fill:#f39c12,color:#fff
```

---

## Diagrama 6 — Lógica del UPSERT explicada con datos reales

```mermaid
flowchart LR
    subgraph NUEVO["📥 Datos nuevos del ETL"]
        R1["OrderID=10248\nCustomerID='VINET'\nFreight=32.38\n(sin cambios)"]
        R2["OrderID=10249\nCustomerID='TOMSP'\nFreight=99.99\n(Freight cambió)"]
        R3["OrderID=99999\nCustomerID='NUEVO'\nFreight=5.00\n(registro nuevo)"]
    end

    subgraph SQLITE["🗄️ SQLite — tabla Orders (estado previo)"]
        E1["OrderID=10248\nCustomerID='VINET'\nFreight=32.38"]
        E2["OrderID=10249\nCustomerID='TOMSP'\nFreight=11.61"]
        E3["(no existe)"]
    end

    subgraph RESULTADO["✅ Resultado después del UPSERT"]
        F1["OrderID=10248\nCustomerID='VINET'\nFreight=32.38\n→ DO UPDATE SET\n(mismo valor, sin cambio real)"]
        F2["OrderID=10249\nCustomerID='TOMSP'\nFreight=99.99\n→ DO UPDATE SET\n(Freight actualizado)"]
        F3["OrderID=99999\nCustomerID='NUEVO'\nFreight=5.00\n→ INSERT\n(fila nueva)"]
    end

    R1 -->|"ON CONFLICT (OrderID)"| E1 --> F1
    R2 -->|"ON CONFLICT (OrderID)"| E2 --> F2
    R3 -->|"No hay conflicto"| E3 --> F3

    style NUEVO fill:#2980b9,color:#fff
    style SQLITE fill:#7f8c8d,color:#fff
    style RESULTADO fill:#27ae60,color:#fff
```

---

## Diagrama 7 — Estrategia por tipo de tabla

```mermaid
flowchart TD
    A["Tabla a cargar"] --> B{¿Tiene PK en\nconfigure.py?}

    B -- SÍ --> C{¿DataFrame\nvacío?}
    B -- NO --> D{¿DataFrame\nvacío?}

    C -- NO --> E["UPSERT incremental\nON CONFLICT DO UPDATE SET\n→ inserta o actualiza\n→ no duplica en re-ejecuciones"]
    C -- SÍ --> F["Crea tabla en SQLite con PK\nSin insertar filas\n→ estructura lista para datos futuros"]

    D -- NO --> G["df.to_sql(if_exists='append')\n→ agrega filas\n→ no destruye datos previos"]
    D -- SÍ --> H["df.to_sql(if_exists='append')\n→ crea tabla vacía si no existe\n→ no hace nada si ya existe"]

    E --> I["export_to_parquet()\ncon datos reales"]
    F --> J["export_to_parquet()\nParquet vacío con esquema"]
    G --> I
    H --> J

    I --> K["register_metadata()\nrows=N, status=SUCCESS"]
    J --> L["register_metadata()\nrows=0, status=SUCCESS"]

    style B fill:#f39c12,color:#fff
    style C fill:#f39c12,color:#fff
    style D fill:#f39c12,color:#fff
    style E fill:#27ae60,color:#fff
    style F fill:#2980b9,color:#fff
    style G fill:#8e44ad,color:#fff
    style H fill:#8e44ad,color:#fff
```

---

## Diagrama 8 — Resumen de bugs corregidos

```mermaid
flowchart TD
    subgraph ANTES["❌ ANTES — Código con bugs"]
        B1["Bug 1: Doble UPSERT\nincremental_load_sqlite() llamado 2 veces\n→ doble trabajo para 11 tablas"]
        B2["Bug 2: replace destruía datos\ndf.to_sql(if_exists='replace')\n→ borraba tabla en cada ejecución"]
        B3["Bug 3: TypeError con None\nSegunda llamada pasaba primary_keys=None\n→ 'NoneType' is not iterable"]
        B4["Bug 4: Tabla vacía no se creaba\nreturn antes de create_table_sqlite\n→ tabla ausente en SQLite"]
        B5["Bug 5: Tabla con columnas BLOB\ncreate_table recibía df con BLOBs\n→ columnas vacías en SQLite"]
        B6["Bug 6: NaT como string\nNaT → 'NaT' en SQLite\n→ WHERE col IS NULL no funcionaba"]
        B7["Bug 7: Parquet vacío fallaba\nto_parquet() con tipos nullable vacíos\n→ error de pyarrow"]
    end

    subgraph DESPUES["✅ DESPUÉS — Código corregido"]
        A1["Una sola llamada a\nincremental_load_sqlite()"]
        A2["df.to_sql(if_exists='append')\nNo destruye datos previos"]
        A3["Eliminado al corregir Bug 1\nNo hay segunda llamada"]
        A4["create_table_sqlite() en paso 2\nAntes de verificar si está vacío"]
        A5["df_schema sin BLOBs\npasado a create_table_sqlite()"]
        A6[".replace('NaT', None)\nNaT → NULL real en SQLite"]
        A7["pa.Schema.from_pandas()\n+ arrow_schema.empty_table()\npara DataFrames vacíos"]
    end

    B1 --> A1
    B2 --> A2
    B3 --> A3
    B4 --> A4
    B5 --> A5
    B6 --> A6
    B7 --> A7

    style ANTES fill:#e74c3c,color:#fff
    style DESPUES fill:#27ae60,color:#fff
```

---

## Diagrama 9 — Mapa de dependencias entre módulos

```mermaid
graph TD
    subgraph EXTERNO["Código externo"]
        MAIN["main.py"]
    end

    subgraph LOAD["src/load/"]
        INIT["__init__.py\nexporta run_load_pipeline"]
        ORC["orquesta_load.py\nrun_load_pipeline()"]
        INC["sqlite_incremental.py\nincremental_load_sqlite()"]
        CRT["create_table.py\ncreate_table_sqlite()\npandas_to_sqlite_type()"]
        PAR["parquet_export.py\nexport_to_parquet()"]
        META["metadata.py\nregister_metadata()"]
        ENG["engine.py ⚪\ncreate_sqlite_engine()"]
        VAL["validation.py ⚪\ntable_exists()\nvalidate_empty_dataframe()\nvalidate_primary_keys()"]
        UTL["utils.py ⚪\ngenerate_timestamp()\ncreate_merge_key()"]
    end

    subgraph CONFIG["config/"]
        CFG["configure.py\nCLEAN_DATA, PARQUET_DATA\nMETADATA_LOAD, PRIMARY_KEYS"]
    end

    MAIN -->|"from src.load import"| INIT
    INIT -->|"importa"| ORC
    ORC -->|"importa"| INC
    ORC -->|"importa"| PAR
    ORC -->|"importa"| META
    ORC -->|"importa"| CFG
    INC -->|"importa"| CRT

    ENG -.->|"⚪ disponible\nno activo"| ORC
    VAL -.->|"⚪ disponible\nno activo"| ORC
    UTL -.->|"⚪ disponible\nno activo"| ORC

    style EXTERNO fill:#4a90d9,color:#fff
    style LOAD fill:#2c3e50,color:#fff
    style CONFIG fill:#7f8c8d,color:#fff
    style ENG fill:#5d6d7e,color:#fff
    style VAL fill:#5d6d7e,color:#fff
    style UTL fill:#5d6d7e,color:#fff
```

---

> 💡 **Tip para VS Code:** Instala la extensión **"Markdown Preview Mermaid Support"** para ver todos estos diagramas renderizados. Abre el archivo y presiona `Cmd+Shift+V` (Mac) o `Ctrl+Shift+V` (Windows).
