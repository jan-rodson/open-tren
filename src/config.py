"""Configuración y constantes del proyecto."""

from os import PathLike
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# Directorios base
BASE_DIR: Path = Path(__file__).parent.parent
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
GTFS_DIR: Path = DATA_DIR / "gtfs"

# Endpoints de Renfe
GTFS_RT_URL: str = "https://gtfsrt.renfe.com/trip_updates_LD.json"
POSICIONES_URL: str = "https://gtfsrt.renfe.com/vehicle_positions_LD.json"
GTFS_STATIC_URL: str = "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip"
AVISOS_URL: str = "https://www.renfe.com/content/renfe/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/jcr:content/root/responsivegrid/rfincidentreports_co.noticeresults.json"

#: Zona de los horarios de Renfe.
ZONA_HORARIA: ZoneInfo = ZoneInfo("Europe/Madrid")

# User agent por defecto
DEFAULT_USER_AGENT: str = (
    "Mozilla/5.0 (compatible; OpenTren/0.1.0; +https://github.com/jan-rodson/open-tren)"
)


def load_env(env_file: str | PathLike[str] | None = None) -> None:
    """Carga las variables de entorno desde la raíz del proyecto.

    Lee primero `.env` y luego `.env.local` (este último no se commitea). Las variables que
    ya existen en el entorno tienen prioridad, así que un contenedor puede pasar su
    configuración directamente sin que los ficheros la pisen.

    Args:
        env_file: Fichero adicional a cargar en último lugar (opcional).
    """
    load_dotenv(BASE_DIR / ".env", override=False)
    load_dotenv(BASE_DIR / ".env.local", override=False)
    if env_file is not None:
        load_dotenv(env_file, override=False)
