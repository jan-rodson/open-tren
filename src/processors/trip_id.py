"""Interpretación del `trip_id` de Renfe.

Renfe identifica cada viaje como `[codigo_tren]YYYY-MM-DD`, donde la fecha es el día de
servicio. Por ejemplo, `0019012026-02-19` es el tren `00190` del 19 de febrero de 2026.
"""

import re
from datetime import date

PATTERN_TRIP_ID = re.compile(r"^(.+)(\d{4})-(\d{2})-(\d{2})$")


def extraer_codigo_y_fecha(trip_id: str) -> tuple[str, date]:
    """Extrae el código del tren y la fecha de servicio de un `trip_id`.

    Args:
        trip_id: Identificador de viaje, con formato `[codigo]YYYY-MM-DD`.

    Returns:
        Tupla `(codigo_tren, fecha)`.

    Raises:
        ValueError: Si el `trip_id` no tiene el formato esperado o la fecha no es válida.
    """
    match = PATTERN_TRIP_ID.match(trip_id)
    if not match:
        raise ValueError(f"trip_id '{trip_id}' no tiene formato esperado [codigo]YYYY-MM-DD")

    codigo = match.group(1)
    anio, mes, dia = int(match.group(2)), int(match.group(3)), int(match.group(4))
    try:
        return codigo, date(anio, mes, dia)
    except ValueError:
        raise ValueError(
            f"trip_id '{trip_id}' con fecha inválida: {anio:04d}-{mes:02d}-{dia:02d}"
        ) from None


def extraer_fecha(trip_id: str) -> date | None:
    """Fecha de servicio del `trip_id`, o `None` si no se puede interpretar.

    Args:
        trip_id: Identificador de viaje.

    Returns:
        Fecha de servicio, o `None` cuando el formato o la fecha no son válidos.
    """
    try:
        return extraer_codigo_y_fecha(trip_id)[1]
    except ValueError:
        return None
