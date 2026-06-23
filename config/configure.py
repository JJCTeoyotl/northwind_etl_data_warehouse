from pathlib import Path

# ── Rutas Bronze / Silver ──────────────────────────────
SOURCE_DATA   = Path(__file__).resolve().parent.parent / 'data' / 'raw' / 'northwind.db'
CLEAN_DATA    = Path(__file__).resolve().parent.parent / 'data' / 'output'
PARQUET_DATA  = Path(__file__).resolve().parent.parent / 'data' / 'parquet'
METADATA_LOAD = Path(__file__).resolve().parent.parent / 'data' / 'metadata'

# ── Rutas Gold (Data Warehouse) ────────────────────────
PARQUET_SILVER = PARQUET_DATA                               # ← alias semántico
GOLD_DATA      = Path(__file__).resolve().parent.parent / 'data' / 'gold'
PARQUET_GOLD   = Path(__file__).resolve().parent.parent / 'data' / 'parquet_gold'


###### 
PRIMARY_KEYS = {

    "Categories": ["CategoryID"],

    "Customers": ["CustomerID"],

    "Employees": ["EmployeeID"],

    "EmployeeTerritories": [
        "EmployeeID",
        "TerritoryID"
    ],

    "Order_Details": [
        "OrderID",
        "ProductID"
    ],

    "Orders": ["OrderID"],

    "Products": ["ProductID"],

    "Regions": ["RegionID"],

    "Shippers": ["ShipperID"],

    "Suppliers": ["SupplierID"],

    "Territories": ["TerritoryID"]

}


# ══════════════════════════════════════════════════════════
# ESQUEMA GOLD — MODELO ESTRELLA (Data Warehouse)
# ══════════════════════════════════════════════════════════
#
# Define la estructura del Data Warehouse en capa Gold.
# 5 dimensiones (dim_*) + 1 tabla de hechos (fact_ventas).
#
# Los tipos siguen convención SQLite/estándar:
#   INTEGER → DuckDB INTEGER (32 bits)
#   TEXT    → DuckDB VARCHAR
#   REAL    → DuckDB DOUBLE
#
# Las PRIMARY KEY son lógicas (documentación del modelo),
# DuckDB no las enforced pero load_gold las usa para
# determinar el orden de carga.

GOLD_SCHEMA = {
    "dim_productos": {
        "columns": [
            ("product_id",     "INTEGER PRIMARY KEY"),
            ("product_name",   "TEXT"),
            ("category",       "TEXT"),
            ("supplier_name",  "TEXT"),
            ("unit_price",     "REAL"),
            ("units_in_stock", "INTEGER"),
        ],
    },
    "dim_clientes": {
        "columns": [
            ("customer_id",    "TEXT PRIMARY KEY"),
            ("company_name",   "TEXT"),
            ("contact_name",   "TEXT"),
            ("city",           "TEXT"),
            ("region",         "TEXT"),
            ("country",        "TEXT"),
        ],
    },
    "dim_empleados": {
        "columns": [
            ("employee_id",   "INTEGER PRIMARY KEY"),
            ("full_name",     "TEXT"),
            ("title",         "TEXT"),
            ("hire_date",     "TEXT"),
            ("city",          "TEXT"),
            ("region",        "TEXT"),
            ("country",       "TEXT"),
        ],
    },
    "dim_envios": {
        "columns": [
            ("shipper_id",    "INTEGER PRIMARY KEY"),
            ("company_name",  "TEXT"),
            ("phone",         "TEXT"),
        ],
    },
    "dim_tiempo": {
        "columns": [
            ("order_date",    "TEXT PRIMARY KEY"),
            ("day",           "INTEGER"),
            ("month",         "INTEGER"),
            ("year",          "INTEGER"),
            ("quarter",       "INTEGER"),
        ],
    },
    "fact_ventas": {
        "columns": [
            ("order_id",     "INTEGER"),
            ("product_id",   "INTEGER"),
            ("customer_id",  "TEXT"),
            ("employee_id",  "INTEGER"),
            ("shipper_id",   "INTEGER"),
            ("order_date",   "TEXT"),
            ("unit_price",   "REAL"),
            ("quantity",     "INTEGER"),
            ("discount",     "REAL"),
        ],
    },
}
