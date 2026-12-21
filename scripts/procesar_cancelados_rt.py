#!/usr/bin/env python3
"""Script para procesar todos los GTFS-RT y marcar viajes cancelados."""

import json
import asyncio
import asyncpg
from pathlib import Path
from collections import defaultdict
from datetime import datetime, date

DATABASE_URL = "postgresql://opentren:opentren@localhost:5432/opentren"
DATA_RT_PATH = Path("../data/rt")


def extraer_cancelados_por_fecha(rt_path: Path) -> dict[str, set[str]]:
    """Extrae trip_ids cancelados de un archivo GTFS-RT, agrupados por fecha."""
    cancelados_por_fecha = defaultdict(set)

    try:
        with open(rt_path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(f"  Error leyendo {rt_path}: {e}")
        return cancelados_por_fecha

    entidades = data.get("entity", [])
    for entidad in entidades:
        trip_update = entidad.get("tripUpdate")
        if not trip_update:
            continue

        trip = trip_update.get("trip", {})
        trip_id = trip.get("tripId")

        if not trip_id:
            continue

        schedule_relationship = trip.get("scheduleRelationship", "SCHEDULED")

        if schedule_relationship == "CANCELED":
            # Extraer fecha del trip_id (formato: CODIGOYYYY-MM-DD)
            # Ejemplo: 1700012026-02-16
            if len(trip_id) >= 10:
                try:
                    fecha_str = trip_id[-10:]  # Últimos 10 caracteres: YYYY-MM-DD
                    datetime.strptime(fecha_str, "%Y-%m-%d")  # Validar formato
                    cancelados_por_fecha[fecha_str].add(trip_id)
                except ValueError:
                    # Si no tiene formato de fecha, usar fecha genérica
                    cancelados_por_fecha["unknown"].add(trip_id)

    return cancelados_por_fecha


async def main():
    print("=" * 60)
    print("PROCESANDO GTFS-RT PARA MARCAR CANCELADOS")
    print("=" * 60)

    # 1. Buscar todos los archivos GTFS-RT
    archivos_gtfs_rt = sorted(DATA_RT_PATH.rglob("*.json"))
    print(f"\nTotal de archivos GTFS-RT encontrados: {len(archivos_gtfs_rt)}")

    # 2. Extraer todos los cancelados
    print("\nExtrayendo viajes cancelados...")
    todos_cancelados = defaultdict(set)  # fecha -> set de trip_ids

    for i, archivo in enumerate(archivos_gtfs_rt, 1):
        if i % 100 == 0:
            print(f"  Procesados {i}/{len(archivos_gtfs_rt)} archivos...")

        cancelados = extraer_cancelados_por_fecha(archivo)
        for fecha, trip_ids in cancelados.items():
            todos_cancelados[fecha].update(trip_ids)

    # 3. Mostrar resumen
    print("\n" + "=" * 60)
    print("RESUMEN DE VIAJES CANCELADOS POR FECHA")
    print("=" * 60)

    total_cancelados = 0
    for fecha in sorted(todos_cancelados.keys()):
        count = len(todos_cancelados[fecha])
        total_cancelados += count
        print(f"  {fecha}: {count} cancelados")

    print(f"\nTotal de trip_ids cancelados únicos: {total_cancelados}")

    if total_cancelados == 0:
        print("\nNo se encontraron viajes cancelados.")
        return

    # 4. Conectar a BD y actualizar
    print("\n" + "=" * 60)
    print("ACTUALIZANDO BASE DE DATOS")
    print("=" * 60)

    conn = await asyncpg.connect(DATABASE_URL)
    try:
        total_actualizados = 0

        for fecha_str, trip_ids in todos_cancelados.items():
            if fecha_str == "unknown":
                continue

            if not trip_ids:
                continue

            # Convertir fecha string a objeto date
            fecha_obj = date.fromisoformat(fecha_str)

            # Verificar cuántos de estos trip_ids existen en la BD para esta fecha
            query_check = """
                SELECT trip_id 
                FROM circulaciones 
                WHERE fecha = $1 AND trip_id = ANY($2)
            """
            existentes = await conn.fetch(query_check, fecha_obj, list(trip_ids))
            existentes_set = {row[0] for row in existentes}

            if existentes_set:
                # Marcar como cancelados
                query_update = """
                    UPDATE circulaciones 
                    SET cancelado = TRUE, updated_at = NOW()
                    WHERE fecha = $1 AND trip_id = ANY($2)
                """
                result = await conn.execute(query_update, fecha_obj, list(existentes_set))

                # Extraer número de filas actualizadas
                try:
                    filas = int(result.split()[1])
                    total_actualizados += filas
                    print(
                        f"  {fecha_str}: {filas}/{len(trip_ids)} cancelados marcados (encontrados en BD)"
                    )
                except:
                    print(f"  {fecha_str}: marcados {len(existentes_set)} cancelados")
            else:
                print(f"  {fecha_str}: 0/{len(trip_ids)} cancelados (no encontrados en BD)")

        print(f"\nTotal de viajes marcados como cancelados: {total_actualizados}")

        # 5. Verificar resultado final
        row = await conn.fetchrow("SELECT COUNT(*) FROM circulaciones WHERE cancelado = TRUE")
        print(f"Total en BD con cancelado=TRUE: {row[0]}")

    finally:
        await conn.close()
        print("\nConexión cerrada")


if __name__ == "__main__":
    asyncio.run(main())
