from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from common.logger import get_logger

logger = get_logger(__file__)


# ==========================================================
# FUNCIÓN PARA CREAR ENGINE SQLITE
# ==========================================================

def create_sqlite_engine(database_path: Path) -> Engine:
    """
    Crea un engine SQLite reutilizable.

    Parameters
    ----------
    database_path : Path
        Ruta física de la base de datos.

    Returns
    -------
    Engine
        Engine SQLAlchemy.
    """

    try:

        database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        engine = create_engine(
            f"sqlite:///{database_path}",
            future=True
        )

        logger.info(
            f"Engine SQLite creado correctamente: "
            f"{database_path}"
        )

        return engine

    except Exception as e:

        logger.exception(
            f"Error creando engine SQLite: {e}"
        )

        raise