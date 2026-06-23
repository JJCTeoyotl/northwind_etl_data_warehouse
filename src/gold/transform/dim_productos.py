# ==========================================================
# ARCHIVO: src/gold/transform/dim_productos.py
#
# RESPONSABILIDAD:
#   Construir la dimensión 'productos' del modelo estrella.
#
# TRANSFORMACIÓN:
#   Products (77 filas)
#   └─ LEFT JOIN Categories (8 filas)   → category
#   └─ LEFT JOIN Suppliers (29 filas)   → supplier_name
#
# POR QUÉ LEFT JOIN:
#   Productos como "Northwind Traders Chai" podrían tener
#   CategoryID o SupplierID nulos. LEFT JOIN garantiza que
#   el producto no se pierde aunque su categoría o proveedor
#   no existan. En Northwind esto no ocurre, pero es una
#   buena práctica defensiva.
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_dim_productos(
    products: pd.DataFrame,
    categories: pd.DataFrame,
    suppliers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la dimensión 'productos' del modelo estrella.

    Combina Products, Categories y Suppliers mediante
    left joins para crear una vista desnormalizada
    con nombre de categoría y proveedor.

    Parámetros
    ----------
    products   : pd.DataFrame — Tabla Products (Silver)
    categories : pd.DataFrame — Tabla Categories (Silver)
    suppliers  : pd.DataFrame — Tabla Suppliers (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        product_id, product_name, category,
        supplier_name, unit_price, units_in_stock
    """

    logger.info("Transformando dim_productos ...")

    # ── Joins secuenciales ─────────────────────────────
    # Se mergea primero con Categories, luego con Suppliers.
    # El orden no importa porque son joins independientes
    # (no hay relación entre Categories y Suppliers).
    df = (
        products
        .merge(categories, on="CategoryID", how="left")
        .merge(suppliers, on="SupplierID", how="left")
    )

    # ── Renombrar al español (modelo estrella) ─────────
    # Los nombres en español reflejan el negocio, no la
    # base de datos origen. Esto es estándar en DW: los
    # nombres de negocio facilitan las consultas a usuarios
    # no técnicos.
    df = df.rename(columns={
        "ProductID":     "product_id",
        "ProductName":   "product_name",
        "CategoryName":  "category",
        "CompanyName":   "supplier_name",
        "UnitPrice":     "unit_price",
        "UnitsInStock":  "units_in_stock",
    })

    # ── Seleccionar columnas del modelo ────────────────
    # Se descartan columnas que no pertenecen al DW
    # (QuantityPerUnit, UnitsOnOrder, Discontinued, etc.)
    columnas = [
        "product_id", "product_name", "category",
        "supplier_name", "unit_price", "units_in_stock",
    ]

    result = df[columnas].copy()

    logger.info(
        f"dim_productos lista | filas={len(result)}"
    )

    return result
