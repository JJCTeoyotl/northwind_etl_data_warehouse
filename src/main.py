# ==========================================================
# IMPORTS
# ==========================================================
from common.logger import get_logger

from config.configure import (
    SOURCE_DATA,
    PARQUET_SILVER,
    GOLD_DATA,
    PARQUET_GOLD,
)

from src.extract import extract_data

from src.orquesta_cleaning import (
    cleaning_data
)

from src.load.orquesta_load import (
    run_load_pipeline
)

from src.gold.extract_parquet import extract_parquet

from src.gold.transform.dim_productos import (
    transform_dim_productos
)
from src.gold.transform.dim_clientes import (
    transform_dim_clientes
)
from src.gold.transform.dim_empleados import (
    transform_dim_empleados
)
from src.gold.transform.dim_envios import (
    transform_dim_envios
)
from src.gold.transform.dim_tiempo import (
    transform_dim_tiempo
)
from src.gold.transform.fact_ventas import (
    transform_fact_ventas
)

from src.gold.load_gold import run_gold_load

# ==========================================================
# LOGGER
# ==========================================================
logger = get_logger(__file__)


def main():
    """
    Pipeline principal ETL + Data Warehouse.

    Flujo:

    1. Extracción SQLite
    2. Limpieza y transformación
    3. Carga incremental SQLite + Parquet (capas Bronze/Silver)
    4. Carga Data Warehouse Gold (modelo estrella)
    """

    try:

        # ==========================================================
        # 1) EXTRACCIÓN
        # ==========================================================
        logger.info(
            "========== INICIO EXTRACCION =========="
        )

        dataframe = extract_data(SOURCE_DATA)

        logger.info(
            "Extraccion finalizada correctamente"
        )

        # ==========================================================
        # 2) LIMPIEZA
        # ==========================================================
        logger.info(
            "========== INICIO LIMPIEZA =========="
        )

        clean_tables = cleaning_data(dataframe)

        logger.info(
            "Limpieza finalizada correctamente"
        )

        # ==========================================================
        # 3) LOAD PIPELINE (Bronce → Silver)
        # ==========================================================
        logger.info(
            "========== INICIO LOAD (SILVER) =========="
        )

        run_load_pipeline(clean_tables)

        logger.info(
            "Carga Silver finalizada correctamente"
        )

        # ==========================================================
        # 4) GOLD — DATA WAREHOUSE (Silver → Gold)
        # ==========================================================
        logger.info(
            "========== INICIO GOLD (DATA WAREHOUSE) =========="
        )

        silver_data = extract_parquet(PARQUET_SILVER)

        gold_data = {
            "dim_productos": transform_dim_productos(
                silver_data["Products"],
                silver_data["Categories"],
                silver_data["Suppliers"],
            ),
            "dim_clientes": transform_dim_clientes(
                silver_data["Customers"],
            ),
            "dim_empleados": transform_dim_empleados(
                silver_data["Employees"],
            ),
            "dim_envios": transform_dim_envios(
                silver_data["Shippers"],
            ),
            "dim_tiempo": transform_dim_tiempo(
                silver_data["Orders"],
            ),
            "fact_ventas": transform_fact_ventas(
                silver_data["Orders"],
                silver_data["Order_Details"],
            ),
        }

        gold_db_path = GOLD_DATA / "northwind_gold.db"

        run_gold_load(gold_data, gold_db_path, PARQUET_GOLD)

        logger.info(
            "Carga Gold finalizada correctamente"
        )

        logger.info(
            "========== ETL + DW FINALIZADO =========="
        )

    except Exception as e:

        logger.exception(
            f"Error crítico en pipeline ETL: {e}"
        )

        raise


# ==========================================================
# ENTRYPOINT
# ==========================================================
if __name__ == "__main__":
    main()