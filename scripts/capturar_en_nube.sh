#!/usr/bin/env bash
# Guarda una captura de los retrasos de Renfe en la rama `capturas` de un repositorio git.
#
# Lo ejecuta `.github/workflows/captura.yml` para que no se pierdan datos mientras la ingesta está
# parada; `src/pipeline/recuperacion.py` los recoge después. Una vez por semana guarda también el
# GTFS estático, que hace falta para importar huecos de más de siete días.
#
# Uso: capturar_en_nube.sh <repositorio> [opciones de git push, p. ej. --dry-run]
set -euo pipefail

remoto=${1:?Falta el repositorio de destino}
shift

RAMA=capturas
GTFS_RT_URL=${GTFS_RT_URL:-https://gtfsrt.renfe.com/trip_updates_LD.json}
GTFS_STATIC_URL=${GTFS_STATIC_URL:-https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip}

trabajo=$(mktemp -d)
trap 'rm -rf "$trabajo"' EXIT

descargar() {
  curl --fail --silent --show-error --location --max-time 60 --retry 3 \
    --user-agent 'Mozilla/5.0 (compatible; OpenTren/0.1.0; +https://github.com/jan-rodson/open-tren)' \
    "$1" --output "$2"
}

# Añade un archivo al índice sin necesidad de tener el resto de la rama en disco.
anadir() {
  git update-index --add --cacheinfo "100644,$(git hash-object -w "$1"),$2"
}

instante=$(date -u +%s)
descargar "$GTFS_RT_URL" "$trabajo/feed.json"
jq --exit-status '.header.timestamp and ((.entity // []) | type == "array")' \
  "$trabajo/feed.json" >/dev/null
gzip --best --no-name "$trabajo/feed.json"

git init --quiet --bare "$trabajo/repo"
export GIT_DIR=$trabajo/repo
export GIT_AUTHOR_NAME='github-actions[bot]' GIT_COMMITTER_NAME='github-actions[bot]'
export GIT_AUTHOR_EMAIL='41898282+github-actions[bot]@users.noreply.github.com'
export GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL
git remote add origin "$remoto"

# La primera vez la rama no existe y el commit no tiene padre: no comparte historia con el código.
padre=()
if [ -n "$(git ls-remote origin "refs/heads/$RAMA")" ]; then
  git fetch --quiet --depth 1 --filter=blob:none origin "$RAMA"
  git read-tree FETCH_HEAD
  padre=(-p "$(git rev-parse FETCH_HEAD)")
fi

anadir "$trabajo/feed.json.gz" "$(date -u -d "@$instante" +%Y-%m-%d/%H-%M-%S).json.gz"

cat > "$trabajo/README.md" <<EOF
# Capturas de Renfe

Origen de los datos: Renfe Operadora.

- Actualizaciones de viaje: $GTFS_RT_URL
- Horarios: $GTFS_STATIC_URL
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es)
- [Condiciones de reutilización de Renfe](https://data.renfe.com/legal)

La fecha y la hora del nombre del archivo indican cuándo lo descargó Open Tren (UTC).
El JSON está comprimido sin cambiar su contenido. Conserva la marca de tiempo que
declara Renfe en la cabecera. Los ZIP de horarios se guardan tal como se descargaron.

Open Tren es un proyecto independiente. Los datos pueden contener errores.
EOF
anadir "$trabajo/README.md" README.md

ultimo_gtfs=$(git ls-files 'gtfs/*.zip' | sort | tail -n 1)
if [[ $ultimo_gtfs < gtfs/google_transit_$(date -u -d "@$((instante - 7 * 86400))" +%Y%m%d_%H%M%S).zip ]]; then
  # Es secundario: si falla, se guarda la captura igualmente y se reintenta en la siguiente.
  if descargar "$GTFS_STATIC_URL" "$trabajo/gtfs.zip" && unzip -tqq "$trabajo/gtfs.zip"; then
    anadir "$trabajo/gtfs.zip" "gtfs/google_transit_$(date -u -d "@$instante" +%Y%m%d_%H%M%S).zip"
  else
    echo "::warning::No se ha podido guardar el GTFS estático"
  fi
fi

commit=$(git commit-tree "$(git write-tree --missing-ok)" "${padre[@]}" \
  -m "datos: captura del $(date -u -d "@$instante" '+%Y-%m-%d %H:%M') UTC")
git push "$@" origin "$commit:refs/heads/$RAMA"
