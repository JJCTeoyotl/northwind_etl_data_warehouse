# ==========================================================
# ARCHIVO: src/gold/transform/dim_clientes.py
#
# RESPONSABILIDAD:
#   Construir la dimensión 'clientes' del modelo estrella.
#
# TRANSFORMACIÓN:
#   Customers (93 filas) → rename + select columns
#
# NOTA:
#   Esta es la dimensión más simple porque Customers ya
#   tiene la estructura casi exacta que necesita el DW.
#   Solo renombramos y seleccionamos columnas.
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_dim_clientes(
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la dimensión 'clientes' del modelo estrella.

    Renombra columnas de Customers al español y selecciona
    solo las relevantes para el DW.

    Parámetros
    ----------
    customers : pd.DataFrame — Tabla Customers (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        customer_id, company_name, contact_name,
        city, region, country
    """

    logger.info("Transformando dim_clientes ...")

    df = customers.rename(columns={
        "CustomerID":   "customer_id",
        "CompanyName":  "company_name",
        "ContactName":  "contact_name",
        "City":         "city",
        "Region":       "region",
        "Country":      "country",
    })

    # ── Columnas del modelo ────────────────────────────
    # Se excluyen Address, PostalCode, Phone, Fax porque
    # no son relevantes para análisis de ventas (aunque
    # podrían agregarse si el negocio los requiere).
    columnas = [
        "customer_id", "company_name", "contact_name",
        "city", "region", "country",
    ]

    result = df[columnas].copy()

    logger.info(
        f"dim_clientes lista | filas={len(result)}"
    )

    return result
