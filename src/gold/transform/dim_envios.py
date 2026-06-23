# ==========================================================
# ARCHIVO: src/gold/transform/dim_envios.py
#
# RESPONSABILIDAD:
#   Construir la dimensión 'envios' del modelo estrella.
#
# TRANSFORMACIÓN:
#   Shippers (3 filas: Speedy Express, United Package,
#   Federal Shipping) → rename columns
#
# NOTA:
#   Es la dimensión más pequeña del modelo (3 registros).
#   En un DW real, una dimensión de 3 filas sería
#   cuestionable, pero en Northwind tiene sentido de
#   negocio (saber qué transportista usó cada orden).
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_dim_envios(
    shippers: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la dimensión 'envios' del modelo estrella.

    Renombra columnas de Shippers al español.

    Parámetros
    ----------
    shippers : pd.DataFrame — Tabla Shippers (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        shipper_id, company_name, phone
    """

    logger.info("Transformando dim_envios ...")

    df = shippers.rename(columns={
        "ShipperID":   "shipper_id",
        "CompanyName": "company_name",
        "Phone":       "phone",
    })

    columnas = [
        "shipper_id", "company_name", "phone",
    ]

    result = df[columnas].copy()

    logger.info(
        f"dim_envios lista | filas={len(result)}"
    )

    return result
