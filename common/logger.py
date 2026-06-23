import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path 

LOG_DIR = Path(__file__).resolve().parent.parent / 'logs'
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / 'app.log'

def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # Handler de archivo con rotacion diaria 
    file_handler = TimedRotatingFileHandler(
        LOG_FILE, when="midnight", interval=1, backupCount=7, encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)

    # Handler de consola
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    # Formateador
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ) 
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    if not logger.hasHandlers():
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    return logger



if __name__ == "__main__":
    # Crear un logger de prueba
    logger = get_logger("ETL_Test")

    # Generar algunos mensajes de log
    logger.debug("Este es un mensaje DEBUG (no se verá en consola, pero sí en archivo).")
    logger.info("Este es un mensaje INFO.")
    logger.warning("Este es un mensaje WARNING.")
    logger.error("Este es un mensaje ERROR.")
    logger.critical("Este es un mensaje CRITICAL.")
    # Verificar que el archivo de log se ha creado y contiene los mensajes
    if LOG_FILE.exists():
        print(f"Archivo de log creado: {LOG_FILE}")
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            print("Contenido del archivo de log:")
            print(f.read())
    else:        print("No se pudo crear el archivo de log.")   
    
