"""Rutas, direcciones de Renfe y ajustes que comparten varios módulos."""

from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).parent.parent
RAW_DATA_DIR = RAIZ / "data" / "raw"
GTFS_DIR = RAIZ / "data" / "gtfs"

# Datos abiertos de Renfe: alta velocidad, larga y media distancia.
GTFS_RT_URL = "https://gtfsrt.renfe.com/trip_updates_LD.json"
POSICIONES_URL = "https://gtfsrt.renfe.com/vehicle_positions_LD.json"
GTFS_STATIC_URL = "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip"
AVISOS_URL = "https://www.renfe.com/content/renfe/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/jcr:content/root/responsivegrid/rfincidentreports_co.noticeresults.json"

#: Zona de los horarios de Renfe.
ZONA_HORARIA = ZoneInfo("Europe/Madrid")

#: Cómo se presenta el proyecto a los servidores a los que pide datos.
USER_AGENT = "Mozilla/5.0 (compatible; OpenTren/0.1.0; +https://github.com/jan-rodson/open-tren)"

#: Filas que da la API pública como mucho en cada respuesta (`PGRST_DB_MAX_ROWS`).
FILAS_POR_PAGINA = 1000
