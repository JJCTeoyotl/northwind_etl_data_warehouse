# ==========================================================
# ARCHIVO: src/gold/transform/dim_empleados.py
#
# RESPONSABILIDAD:
#   Construir la dimensión 'empleados' del modelo estrella.
#
# TRANSFORMACIÓN:
#   Employees (9 filas) → create full_name → rename
#
# DETALLE IMPORTANTE:
#   full_name se crea concatenando FirstName + ' ' + LastName
#   porque en el modelo de negocio interesa el nombre completo
#   (ventas por vendedor), no el nombre separado.
# ==========================================================

import pandas as pd

from common.logger import get_logger

logger = get_logger(__file__)


def transform_dim_empleados(
    employees: pd.DataFrame,
) -> pd.DataFrame:
    """
    Crea la dimensión 'empleados' del modelo estrella.

    Genera full_name concatenando FirstName + LastName
    y renombra columnas al español.

    Parámetros
    ----------
    employees : pd.DataFrame — Tabla Employees (Silver)

    Retorna
    -------
    pd.DataFrame con columnas:
        employee_id, full_name, title, hire_date,
        city, region, country
    """

    logger.info("Transformando dim_empleados ...")

    df = employees.copy()

    # ── Crear nombre completo ──────────────────────────
    # Se asume que FirstName y LastName no son nulos
    # (en Northwind siempre tienen valor).
    df["full_name"] = df["FirstName"] + " " + df["LastName"]

    df = df.rename(columns={
        "EmployeeID": "employee_id",
        "Title":      "title",
        "HireDate":   "hire_date",
        "City":       "city",
        "Region":     "region",
        "Country":    "country",
    })

    # ── Columnas del modelo ────────────────────────────
    # Se excluyen BirthDate, Address, HomePhone, Notes,
    # ReportsTo, Photo, PhotoPath por no ser relevantes
    # para análisis de ventas.
    columnas = [
        "employee_id", "full_name", "title",
        "hire_date", "city", "region", "country",
    ]

    result = df[columnas].copy()

    logger.info(
        f"dim_empleados lista | filas={len(result)}"
    )

    return result
