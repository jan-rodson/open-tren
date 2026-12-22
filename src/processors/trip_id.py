"""Interpretación del `trip_id` de Renfe.

Renfe identifica cada viaje como `[codigo][YYYY-MM-DD]`. El código son las cinco cifras del tren
más una de variante (recorrido parcial o rama). La fecha **no es el día de servicio**: es el
inicio del calendario del viaje en el GTFS vigente. `0440512026-12-20` circula cada día del 20 al
23 de diciembre, y en el siguiente GTFS el mismo tren lleva otra fecha.

El día en que circula solo se sabe con `calendar.txt` y `calendar_dates.txt`, así que una
circulación se identifica por su código y su fecha de servicio.
"""

import re

PATTERN_TRIP_ID = re.compile(r"^(.+)\d{4}-\d{2}-\d{2}$")


def extraer_codigo(trip_id: str) -> str:
    """Extrae el código del tren (con su variante) de un `trip_id`.

    Args:
        trip_id: Identificador de viaje, con formato `[codigo]YYYY-MM-DD`.

    Returns:
        Código del tren.

    Raises:
        ValueError: Si el `trip_id` no tiene el formato esperado.
    """
    match = PATTERN_TRIP_ID.match(trip_id)
    if not match:
        raise ValueError(f"trip_id '{trip_id}' no tiene formato esperado [codigo]YYYY-MM-DD")
    return match.group(1)
