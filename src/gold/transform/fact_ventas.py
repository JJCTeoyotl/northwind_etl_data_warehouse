# ==========================================================
# ARCHIVO: src/gold/transform/fact_ventas.py
#
# RESPONSABILIDAD:
#   Construir la tabla de hechos 'ventas' del modelo
#   estrella — la tabla central del DW.
#
# TRANSFORMACIÓN:
#   Order_Details (609,283 filas)
#   └─ INNER JOIN Orders (16,282 filas) via OrderID
#   └─ Convertir OrderDate a string 'YYYY-MM-DD'
#   └─ Renombrar columnas al español
#
# POR QUÉ INNER JOIN:
#   Order_Details sin Orders correspondiente no tiene
#   sentido de negocio (una línea de detalle huérfana).
#   INNER JOIN elimina esos casos. En Northwind no hay
#   huérfanos, pero es buena práctica asegurarlo.
#
# GRANO (granularidad):
#   Una fila = una línea de detalle de una orden
#   (un producto en una orden). Esto significa que
#   fact_ventas tiene el máximo nivel de detalle
#   y permite agregar hacia arriba (por orden, por
#   producto, por cliente, etc.)
#
# FK relationships:
#   product_id  → dim_productos.product_id
#   customer_id → dim_clientes.customer_id
#   employee_id → dim_empleados.employee_id
#   shipper_id  → dim_envios.shipper_id
#   order_date  → dim_tiempo.order_date
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_fact_ventas(
    orders: pd.DataFrame,
    order_details: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la tabla de hechos 'ventas' del modelo estrella.

    Joinea Order_Details → Orders (inner join) y renombra
    columnas al español.

    Las órdenes sin fecha válida se eliminan.

    Parámetros
    ----------
    orders        : pd.DataFrame — Tabla Orders (Silver)
    order_details : pd.DataFrame — Tabla Order_Details (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        order_id, product_id, customer_id, employee_id,
        shipper_id, order_date, unit_price, quantity, discount
    """

    logger.info("Transformando fact_ventas ...")

    # ── Inner Join ─────────────────────────────────────
    # Se mergea Order_Details (lado izquierdo) con Orders.
    # INNER JOIN garantiza que solo existan filas con
    # OrderID válido en ambas tablas.
    df = order_details.merge(orders, on="OrderID", how="inner")

    # ── Normalizar OrderDate ───────────────────────────
    # Se convierte a datetime y luego a string ISO
    # para que coincida con dim_tiempo.order_date.
    df["OrderDate"] = pd.to_datetime(
        df["OrderDate"].astype(str).str.strip(),
        errors="coerce",
    )

    # ── Eliminar filas con fecha nula ──────────────────
    # Si OrderDate es nulo después de la conversión,
    # no podemos vincular esta venta a dim_tiempo,
    # por lo que se elimina.
    antes = len(df)
    df = df.dropna(subset=["OrderDate"])
    despues = len(df)

    if antes != despues:
        logger.warning(
            f"Se eliminaron {antes - despues} filas "
            f"con OrderDate nulo"
        )

    # ── Fecha como string para FK con dim_tiempo ──────
    df["order_date"] = df["OrderDate"].dt.date.astype(str)

    # ── Renombrar al español ───────────────────────────
    df = df.rename(columns={
        "OrderID":    "order_id",
        "ProductID":  "product_id",
        "CustomerID": "customer_id",
        "EmployeeID": "employee_id",
        "ShipVia":    "shipper_id",
        "UnitPrice":  "unit_price",
        "Quantity":   "quantity",
        "Discount":   "discount",
    })

    # ── Columnas del modelo ────────────────────────────
    # Se excluyen columnas de Orders que no son relevantes
    # para el análisis de ventas (RequiredDate, ShippedDate,
    # Freight, ShipName, direcciones de envío, etc.)
    columnas = [
        "order_id", "product_id", "customer_id",
        "employee_id", "shipper_id", "order_date",
        "unit_price", "quantity", "discount",
    ]

    result = df[columnas].copy()

    logger.info(
        f"fact_ventas lista | filas={len(result)}"
    )

    return result
