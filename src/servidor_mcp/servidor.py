"""Herramientas que ve un agente y arranque del servidor.

Uso::

    API_URL=http://localhost:8080/rest/v1 python -m src.servidor_mcp.servidor

Las respuestas van resumidas y acotadas: un agente paga por cada palabra que lee. Un retraso que no
se conoce es siempre `null`, nunca 0.
"""

import os
import re
from base64 import b64encode
from collections import Counter, defaultdict
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
from typing import Annotated, Literal
from urllib.parse import urlencode

import httpx
from mcp.server import MCPServer
from mcp.server.apps import Apps, ResourceCsp
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse

from src.config import ZONA_HORARIA
from src.models import Parada
from src.servidor_mcp.api import ApiPublica, Catalogo, Tren

#: Días que se pueden pedir de una vez: la búsqueda de un mes ya tarda cerca de un segundo.
MAX_DIAS = 31

#: Con este retraso o más, un tren no es puntual: el límite del informe de Renfe, como en la web.
SEGUNDOS_RETRASO = 300

#: Trayectos que caben en una respuesta de estadísticas.
MAX_GRUPOS = 60

#: Barras que se leen bien en un gráfico.
MAX_BARRAS = 10

#: Página que dibuja los gráficos, dentro de un chat o suelta en el navegador.
PAGINA = Path(__file__).with_name("grafico.html").read_text(encoding="utf-8")
VISTA = "ui://open-tren/grafico.html"

#: De donde salen las letras de la web, lo único que la página pide fuera.
LETRAS = ("https://fonts.googleapis.com", "https://fonts.gstatic.com")

#: Estaciones que se proponen cuando un nombre no es único.
MAX_SUGERENCIAS = 20

INSTRUCCIONES = """\
Puntualidad de los trenes de Renfe en España: alta velocidad, larga y media distancia y \
regionales. No incluye Cercanías ni otras compañías (Iryo, Ouigo).

- Renfe no informa de todos los trenes. `retraso_min: null` o estado `sin_datos` significa que no \
se sabe, no que fuera puntual: no lo cuentes como puntual y dilo si afecta a la respuesta.
- Renfe dejó de incluir el retraso en estos datos abiertos el 29 de diciembre de 2026. Ese día \
tiene cobertura parcial. `dias_sin_datos` indica días sin retrasos registrados, aunque hubiese \
trenes y la recogida siguiese en marcha.
- Un tren cuenta como retrasado si llega con 5 minutos o más, el límite que usa Renfe. En las \
estadísticas solo entran los que ya han llegado, y los cancelados se cuentan aparte.
- Las horas son las de Madrid. Los horarios llegan hasta 7 días por delante de hoy.
- Para enseñar una tendencia o una comparación, usa `grafico_puntualidad` o `grafico_tren`, y da \
siempre su `enlace`: no todos los clientes muestran el gráfico.
- Las ciudades grandes tienen varias estaciones y cada consulta admite una por extremo.
- Es un proyecto independiente, sin relación con Renfe, y sus cifras no son las oficiales. Cita la \
fuente así: «Origen de los datos: Renfe Operadora, vía Open Tren».
"""

Estado = Literal["programado", "en_marcha", "llegado", "cancelado", "sin_datos"]

Retraso = Annotated[
    float | None,
    Field(description="Minutos de retraso; negativo si va adelantado. null si no se sabe."),
]


class Estacion(BaseModel):
    """Estación encontrada."""

    nombre: str
    latitud: float
    longitud: float


class TrenResumen(BaseModel):
    """Un tren de un día en el trayecto consultado."""

    numero: Annotated[str, Field(description="Número comercial, el del billete.")]
    tipo: str | None
    fecha: Annotated[date, Field(description="Día de servicio.")]
    origen: str
    destino: str
    salida: Annotated[datetime, Field(description="Salida programada de `origen`.")]
    llegada: Annotated[datetime, Field(description="Llegada programada a `destino`.")]
    estado: Estado
    retraso_min: Retraso


class ListaTrenes(BaseModel):
    """Trenes encontrados."""

    total: Annotated[int, Field(description="Los que cumplen la búsqueda, se muestren o no.")]
    trenes: list[TrenResumen]
    dias_sin_datos: list[date]


class PasoEstacion(BaseModel):
    """Paso de un tren por una estación."""

    estacion: str
    llegada: datetime
    salida: datetime
    retraso_min: Retraso


class Posicion(BaseModel):
    """Situación de un tren en el momento indicado."""

    latitud: float
    longitud: float
    capturado_en: datetime


class DetalleTren(BaseModel):
    """Recorrido completo de un tren en un día."""

    numero: str
    otros_numeros: Annotated[
        list[str], Field(description="Otros números con los que se vende el mismo tren.")
    ]
    tipo: str | None
    fecha: date
    estado: Estado
    retraso_min: Retraso
    proxima_estacion: str | None
    posicion: Posicion | None
    paradas: list[PasoEstacion]


class Puntualidad(BaseModel):
    """Cifras de un grupo de trenes. Solo cuentan los medidos: con datos y que ya han llegado."""

    trenes_medidos: int
    con_retraso: Annotated[int, Field(description="Medidos con 5 minutos o más de retraso.")]
    pct_con_retraso: float | None
    retraso_medio_min: float | None
    retraso_mediano_min: float | None
    cancelados: int


class Grupo(Puntualidad):
    """Cifras de un día, un tipo de servicio o un trayecto."""

    grupo: str


class Estadisticas(Puntualidad):
    """Puntualidad de un periodo."""

    desde: date
    hasta: date
    sin_datos: Annotated[
        int, Field(description="Trenes que debieron salir y de los que Renfe no informó.")
    ]
    dias_sin_datos: list[date]
    grupos: list[Grupo]
    grupos_omitidos: int


class TrenEnMarcha(BaseModel):
    """Tren en circulación."""

    numero: str
    tipo: str | None
    trayecto: str | None
    retraso_min: Retraso
    proxima_estacion: str | None
    latitud: float
    longitud: float


class TrenesEnMarcha(BaseModel):
    """Trenes en circulación en la última captura."""

    capturado_en: datetime | None
    total: int
    trenes: list[TrenEnMarcha]


class Punto(BaseModel):
    """Una columna o una barra."""

    etiqueta: str
    valor: Annotated[float | None, Field(description="null si no se sabe.")]
    detalle: str


class Grafico(BaseModel):
    """Lo que dibuja la página. El cliente lo muestra si puede; si no, vale el enlace."""

    titulo: str
    subtitulo: str
    unidad: Literal["%", "min"]
    forma: Literal["linea", "barras"]
    puntos: list[Punto]
    nota: str | None
    enlace: Annotated[
        str, Field(description="Abre el gráfico en el navegador. Dáselo siempre al usuario.")
    ]


@asynccontextmanager
async def _con_api(_: MCPServer[ApiPublica]) -> AsyncGenerator[ApiPublica]:
    """Mantiene una sola conexión con la API mientras el servidor está en marcha."""
    url = os.environ.get("API_URL", "http://localhost:8080/rest/v1")
    async with httpx.AsyncClient(base_url=url, timeout=30) as http:
        yield ApiPublica(http)


apps = Apps()
apps.add_html_resource(
    VISTA,
    PAGINA,
    title="Gráfico de Open Tren",
    csp=ResourceCsp(resource_domains=list(LETRAS)),
    prefers_border=True,
)

mcp = MCPServer(
    "open-tren",
    title="Open Tren",
    description="Puntualidad de los trenes de Renfe",
    instructions=INSTRUCCIONES,
    lifespan=_con_api,
    extensions=[apps],
    # Las herramientas no cambian: sin esto, cada cliente podría dejar una conexión abierta.
    subscriptions=False,
)

SOLO_LECTURA = ToolAnnotations(read_only_hint=True, open_world_hint=False)
CON_VISTA = {"ui": {"resourceUri": VISTA}}

Contexto = Context[ApiPublica]

Origen = Annotated[
    str | None, Field(description="Estación de subida, aunque el tren empiece antes.")
]
Destino = Annotated[
    str | None, Field(description="Estación de bajada, aunque el tren siga después.")
]
NumeroTren = Annotated[
    str | None, Field(description="Número del billete, por ejemplo «03162» o «AVE 3162».")
]
Tipo = Annotated[
    str | None, Field(description="Tipo de servicio: AVE, AVLO, AVANT, ALVIA, INTERCITY, MD...")
]
InicioPeriodo = Annotated[
    date | None, Field(description="Primer día. Por defecto, 30 días hasta `hasta`.")
]
FinPeriodo = Annotated[date | None, Field(description="Último día, incluido. Por defecto, hoy.")]
Limite = Annotated[int, Field(ge=1, le=100, description="Trenes que se devuelven como mucho.")]


# region Apoyo


def _ahora() -> datetime:
    """Hora de Madrid."""
    return datetime.now(ZONA_HORARIA)


def _contexto(ctx: Contexto) -> tuple[ApiPublica, str | None]:
    """API y visitante de una petición. La IP la pone nginx, no quien llama."""
    return ctx.request_context.lifespan_context, (ctx.headers or {}).get("x-forwarded-for")


def _minutos(segundos: float | None) -> float | None:
    """Segundos en minutos con un decimal."""
    return None if segundos is None else round(segundos / 60, 1)


def _comercial(codigo: str) -> str:
    """Número del billete: el código le añade una cifra para la variante."""
    return codigo[:5]


def _comprobar_periodo(desde: date, hasta: date) -> None:
    """Rechaza los periodos del revés o demasiado largos."""
    if desde > hasta:
        raise ToolError(f"El periodo está del revés: {desde} es posterior a {hasta}.")
    if (hasta - desde).days >= MAX_DIAS:
        raise ToolError(f"Como mucho {MAX_DIAS} días por consulta. Divide el periodo en varias.")


def _estacion(catalogo: Catalogo, texto: str | None) -> Parada | None:
    """La única estación que corresponde a un texto."""
    if texto is None:
        return None
    candidatas = catalogo.buscar(texto)
    if not candidatas:
        raise ToolError(f"No hay ninguna estación «{texto}». Prueba con parte del nombre.")
    exactas = [parada for parada in candidatas if parada.nombre.lower() == texto.strip().lower()]
    if len(candidatas) > 1 and len(exactas) != 1:
        nombres = "; ".join(parada.nombre for parada in candidatas[:MAX_SUGERENCIAS])
        raise ToolError(
            f"«{texto}» puede ser varias estaciones: {nombres}. Repite con el nombre completo de "
            + "una; si quieres toda la ciudad, haz una consulta por estación."
        )
    return exactas[0] if exactas else candidatas[0]


def _filtros(
    catalogo: Catalogo,
    origen: str | None,
    destino: str | None,
    numero: str | None,
    tipo: str | None,
) -> dict[str, str | None]:
    """Convierte lo que escribe el agente en los filtros de `buscar_trenes`."""
    subida, bajada = _estacion(catalogo, origen), _estacion(catalogo, destino)
    cifras = None
    if numero is not None:
        cifras = "".join(cifra for cifra in numero if cifra in "0123456789")
        if not 1 <= len(cifras) <= 6:
            raise ToolError(f"«{numero}» no es un número de tren: tiene entre 1 y 6 cifras.")
    if tipo is not None and tipo.strip().upper() not in catalogo.tipos():
        raise ToolError(f"No existe el tipo «{tipo}». Los que hay: {', '.join(catalogo.tipos())}.")
    return {
        "p_origen": subida.parada_id if subida else None,
        "p_destino": bajada.parada_id if bajada else None,
        "p_numero": cifras,
        "p_tipo": tipo.strip() if tipo else None,
    }


def _estado(tren: Tren, ahora: datetime) -> Estado:
    """En qué punto está un tren, con el mismo criterio que la web."""
    if tren.cancelado:
        return "cancelado"
    if tren.salida > ahora:
        return "programado"
    if tren.delay_segundos is None:
        return "sin_datos"
    llegada = tren.llegada + timedelta(seconds=tren.delay_segundos)
    return "llegado" if llegada <= ahora else "en_marcha"


def _tipo(catalogo: Catalogo, route_id: str | None) -> str | None:
    """Tipo de servicio de una ruta. El GTFS trae el mismo con mayúsculas distintas."""
    ruta = catalogo.rutas.get(route_id or "")
    return ruta.tipo_servicio.upper() if ruta else None


def _trayecto(catalogo: Catalogo, route_id: str | None) -> str | None:
    """Primera y última estación de una ruta."""
    ruta = catalogo.rutas.get(route_id or "")
    return f"{ruta.origen_nombre} → {ruta.destino_nombre}" if ruta else None


async def _dias_sin_datos(
    api: ApiPublica, desde: date, hasta: date, visitante: str | None
) -> tuple[list[date], int]:
    """Días sin retrasos registrados y trenes que ya debieron salir sin demora conocida."""
    cubiertos = await api.cobertura(desde, hasta, visitante)
    dias = [desde + timedelta(days=n) for n in range((hasta - desde).days + 1)]
    hoy = _ahora().date()
    vacios = [
        dia
        for dia in dias
        if (dia in cubiertos and cubiertos[dia].con_datos == 0)
        or (dia < hoy and dia not in cubiertos)
    ]
    return vacios, sum(dia.trenes - dia.con_datos for dia in cubiertos.values())


def _puntualidad(trenes: Sequence[Tren], ahora: datetime) -> Puntualidad:
    """Resume un grupo de trenes."""
    retrasos = [
        tren.delay_segundos
        for tren in trenes
        if tren.delay_segundos is not None and _estado(tren, ahora) == "llegado"
    ]
    con_retraso = sum(retraso >= SEGUNDOS_RETRASO for retraso in retrasos)
    return Puntualidad(
        trenes_medidos=len(retrasos),
        con_retraso=con_retraso,
        pct_con_retraso=round(100 * con_retraso / len(retrasos), 1) if retrasos else None,
        retraso_medio_min=_minutos(mean(retrasos)) if retrasos else None,
        retraso_mediano_min=_minutos(median(retrasos)) if retrasos else None,
        cancelados=sum(tren.cancelado for tren in trenes),
    )


def _enlace(ctx: Contexto, grafico: str, **argumentos: object) -> str:
    """Dirección de la página del gráfico en la misma web por la que ha entrado la petición."""
    cabeceras = ctx.headers or {}
    protocolo = cabeceras.get("x-forwarded-proto", "http")
    consulta = {"grafico": grafico} | {k: v for k, v in argumentos.items() if v is not None}
    return f"{protocolo}://{cabeceras.get('host', 'localhost:8080')}/grafico?{urlencode(consulta)}"


# endregion

# region Herramientas


@mcp.tool(title="Buscar estaciones", annotations=SOLO_LECTURA)
async def buscar_estaciones(
    texto: Annotated[str, Field(min_length=2, description="Parte del nombre, con o sin tildes.")],
    ctx: Contexto,
) -> list[Estacion]:
    """Busca estaciones por parte del nombre, para saber cuáles tiene una ciudad."""
    api, visitante = _contexto(ctx)
    catalogo = await api.catalogo(visitante)
    return [
        Estacion(nombre=p.nombre, latitud=p.latitud, longitud=p.longitud)
        for p in catalogo.buscar(texto)[:MAX_SUGERENCIAS]
    ]


@mcp.tool(title="Buscar trenes", annotations=SOLO_LECTURA)
async def buscar_trenes(
    ctx: Contexto,
    origen: Origen = None,
    destino: Destino = None,
    numero: NumeroTren = None,
    tipo: Tipo = None,
    desde: Annotated[date | None, Field(description="Primer día. Por defecto, hoy.")] = None,
    hasta: Annotated[
        date | None, Field(description="Último día, incluido. Por defecto, el mismo que `desde`.")
    ] = None,
    orden: Annotated[
        Literal["salida", "retraso"], Field(description="`retraso` pone primero los peores.")
    ] = "salida",
    limite: Limite = 20,
) -> ListaTrenes:
    """Lista los trenes entre dos estaciones, de un número o de un tipo, con horario y retraso.

    Sirve para días pasados, para hoy y para los próximos 7. Las horas y el retraso son los del
    trayecto pedido, no los del recorrido completo. Sin ningún filtro salen solo los trenes con
    datos. Para porcentajes y medias usa `estadisticas_puntualidad`.
    """
    api, visitante = _contexto(ctx)
    ahora = _ahora()
    desde = desde or ahora.date()
    hasta = hasta or desde
    _comprobar_periodo(desde, hasta)
    catalogo = await api.catalogo(visitante)
    filtros = _filtros(catalogo, origen, destino, numero, tipo)
    trenes = await api.buscar_trenes(desde, hasta, filtros, visitante)
    trenes.sort(key=lambda tren: tren.salida)
    if orden == "retraso":
        # Los que no se sabe van al final.
        trenes.sort(key=lambda t: (t.delay_segundos is None, -(t.delay_segundos or 0)))
    vacios, _ = await _dias_sin_datos(api, desde, hasta, visitante)
    return ListaTrenes(
        total=len(trenes),
        trenes=[
            TrenResumen(
                numero=_comercial(tren.numero),
                tipo=_tipo(catalogo, tren.route_id),
                fecha=tren.fecha,
                origen=catalogo.nombre(tren.subida),
                destino=catalogo.nombre(tren.bajada),
                salida=tren.salida.astimezone(ZONA_HORARIA),
                llegada=tren.llegada.astimezone(ZONA_HORARIA),
                estado=_estado(tren, ahora),
                retraso_min=_minutos(tren.delay_segundos),
            )
            for tren in trenes[:limite]
        ],
        dias_sin_datos=vacios,
    )


@mcp.tool(title="Consultar un tren", annotations=SOLO_LECTURA)
async def consultar_tren(
    ctx: Contexto,
    numero: Annotated[str, Field(description="Número del billete, por ejemplo «03162».")],
    fecha: Annotated[date | None, Field(description="Día de servicio. Por defecto, hoy.")] = None,
) -> list[DetalleTren]:
    """Muestra el recorrido de un tren en un día: paradas, retraso en cada una y dónde está ahora.

    Casi siempre devuelve uno; algunos números tienen variantes que son trenes distintos.
    """
    api, visitante = _contexto(ctx)
    ahora = _ahora()
    fecha = fecha or ahora.date()
    catalogo = await api.catalogo(visitante)
    filtros = _filtros(catalogo, None, None, numero, None)
    trenes = await api.buscar_trenes(fecha, fecha, filtros, visitante)
    if not trenes:
        raise ToolError(
            f"No consta el tren {numero} el {fecha}. Puede que ese día no circule o que Open Tren "
            + "no tenga sus horarios; `buscar_trenes` lo busca en varios días a la vez."
        )
    detalles: list[DetalleTren] = []
    for tren in trenes:
        detalle, codigos = await api.detalle(tren, visitante)
        estado = _estado(tren, ahora)
        propio = _comercial(tren.numero)
        proxima = detalle.proxima_parada if estado == "en_marcha" else None
        punto = detalle.posiciones[0] if detalle.posiciones else None
        detalles.append(
            DetalleTren(
                numero=propio,
                otros_numeros=sorted({_comercial(codigo) for codigo in codigos} - {propio}),
                tipo=_tipo(catalogo, tren.route_id),
                fecha=tren.fecha,
                estado=estado,
                retraso_min=_minutos(tren.delay_segundos),
                proxima_estacion=catalogo.nombre(proxima) if proxima else None,
                posicion=Posicion(
                    latitud=punto.latitud,
                    longitud=punto.longitud,
                    capturado_en=punto.capturado_en.astimezone(ZONA_HORARIA),
                )
                if punto
                else None,
                paradas=[
                    PasoEstacion(
                        estacion=catalogo.nombre(paso.parada_id),
                        llegada=paso.llegada.astimezone(ZONA_HORARIA),
                        salida=paso.salida.astimezone(ZONA_HORARIA),
                        retraso_min=_minutos(paso.delay_segundos),
                    )
                    for paso in detalle.horarios
                ],
            )
        )
    return detalles


@mcp.tool(title="Estadísticas de puntualidad", annotations=SOLO_LECTURA)
async def estadisticas_puntualidad(
    ctx: Contexto,
    desde: InicioPeriodo = None,
    hasta: FinPeriodo = None,
    origen: Origen = None,
    destino: Destino = None,
    numero: NumeroTren = None,
    tipo: Tipo = None,
    agrupar_por: Annotated[
        Literal["dia", "tipo", "trayecto"] | None,
        Field(description="Desglosa las cifras, además del total."),
    ] = None,
) -> Estadisticas:
    """Calcula el porcentaje de trenes con retraso, el retraso medio y los cancelados de un periodo.

    Admite hasta 31 días por consulta y los mismos filtros que `buscar_trenes`. Los grupos van por
    fecha o, si no, de más a menos trenes: fíjate en `trenes_medidos` antes de comparar.
    """
    api, visitante = _contexto(ctx)
    ahora = _ahora()
    hasta = hasta or ahora.date()
    desde = desde or hasta - timedelta(days=29)
    _comprobar_periodo(desde, hasta)
    catalogo = await api.catalogo(visitante)
    filtros = _filtros(catalogo, origen, destino, numero, tipo)
    trenes = await api.buscar_trenes(desde, hasta, filtros, visitante)
    vacios, sin_datos = await _dias_sin_datos(api, desde, hasta, visitante)
    if any(filtros.values()):
        # Con filtros, la búsqueda sí trae los trenes sin datos; sin ellos hay que contarlos aparte.
        sin_datos = Counter(_estado(tren, ahora) for tren in trenes)["sin_datos"]

    por_grupo: dict[str, list[Tren]] = defaultdict(list)
    if agrupar_por is not None:
        for tren in trenes:
            clave = {
                "dia": tren.fecha.isoformat(),
                "tipo": _tipo(catalogo, tren.route_id),
                "trayecto": _trayecto(catalogo, tren.route_id),
            }[agrupar_por]
            por_grupo[clave or "Desconocido"].append(tren)
    grupos = [
        Grupo(grupo=nombre, **_puntualidad(suyos, ahora).model_dump())
        for nombre, suyos in sorted(por_grupo.items())
    ]
    if agrupar_por != "dia":
        grupos.sort(key=lambda grupo: grupo.trenes_medidos, reverse=True)
    return Estadisticas(
        **_puntualidad(trenes, ahora).model_dump(),
        desde=desde,
        hasta=hasta,
        sin_datos=sin_datos,
        dias_sin_datos=vacios,
        grupos=grupos[:MAX_GRUPOS],
        grupos_omitidos=max(0, len(grupos) - MAX_GRUPOS),
    )


@mcp.tool(title="Trenes en circulación", annotations=SOLO_LECTURA)
async def trenes_en_circulacion(
    ctx: Contexto, tipo: Tipo = None, limite: Limite = 20
) -> TrenesEnMarcha:
    """Dice qué trenes circulan ahora, dónde están y su retraso, primero los más retrasados."""
    api, visitante = _contexto(ctx)
    catalogo = await api.catalogo(visitante)
    buscado = (_filtros(catalogo, None, None, None, tipo)["p_tipo"] or "").upper()
    vehiculos = await api.vehiculos(visitante)
    trenes: list[TrenEnMarcha] = []
    for vehiculo in vehiculos:
        actual = vehiculo.circulaciones
        route_id = actual.route_id if actual else None
        if buscado and _tipo(catalogo, route_id) != buscado:
            continue
        proxima = actual.proxima_parada if actual else None
        trenes.append(
            TrenEnMarcha(
                numero=_comercial(vehiculo.codigo_tren),
                tipo=_tipo(catalogo, route_id),
                trayecto=_trayecto(catalogo, route_id),
                retraso_min=_minutos(actual.delay_segundos)
                if actual and actual.con_datos
                else None,
                proxima_estacion=catalogo.nombre(proxima) if proxima else None,
                latitud=vehiculo.latitud,
                longitud=vehiculo.longitud,
            )
        )
    # Los que no tienen datos van al final.
    trenes.sort(key=lambda t: (t.retraso_min is None, -(t.retraso_min or 0)))
    ultima = max((vehiculo.capturado_en for vehiculo in vehiculos), default=None)
    return TrenesEnMarcha(
        capturado_en=ultima.astimezone(ZONA_HORARIA) if ultima else None,
        total=len(trenes),
        trenes=trenes[:limite],
    )


@mcp.tool(title="Gráfico de puntualidad", annotations=SOLO_LECTURA, meta=CON_VISTA)
async def grafico_puntualidad(
    ctx: Contexto,
    desde: InicioPeriodo = None,
    hasta: FinPeriodo = None,
    origen: Origen = None,
    destino: Destino = None,
    numero: NumeroTren = None,
    tipo: Tipo = None,
    eje: Annotated[
        Literal["dia", "tipo", "trayecto"],
        Field(
            description="`dia` para ver la evolución; los otros comparan los que más trenes tienen."
        ),
    ] = "dia",
    medida: Annotated[
        Literal["pct_con_retraso", "retraso_medio_min"], Field(description="Qué se dibuja.")
    ] = "pct_con_retraso",
) -> Grafico:
    """Dibuja la puntualidad de un periodo por días, tipos de servicio o trayectos.

    Admite los mismos filtros y días que `estadisticas_puntualidad`, que da las cifras sin dibujar.
    """
    cifras = await estadisticas_puntualidad(
        ctx, desde, hasta, origen, destino, numero, tipo, agrupar_por=eje
    )
    if not cifras.trenes_medidos:
        raise ToolError(
            f"Entre el {cifras.desde} y el {cifras.hasta} no ha llegado ningún tren con datos con "
            + "esos filtros: no hay nada que dibujar. No significa que los trenes fueran puntuales."
        )
    api, visitante = _contexto(ctx)
    catalogo = await api.catalogo(visitante)
    subida, bajada = _estacion(catalogo, origen), _estacion(catalogo, destino)
    grupos = {grupo.grupo: grupo for grupo in cifras.grupos if grupo.trenes_medidos}
    nota = None
    if eje == "dia":
        # Van todos los días, también los que no tienen datos: el hueco tiene que verse.
        dias = [
            cifras.desde + timedelta(days=n) for n in range((cifras.hasta - cifras.desde).days + 1)
        ]
        etiquetas = {dia.isoformat(): f"{dia:%d/%m}" for dia in dias}
        if len(grupos) < len(dias):
            nota = "Los huecos son días sin ningún retraso conocido, no días puntuales."
    else:
        mayores = list(grupos)[:MAX_BARRAS]
        mayores.sort(key=lambda nombre: getattr(grupos[nombre], medida), reverse=True)
        etiquetas = {nombre: nombre for nombre in mayores}
        if omitidos := len(grupos) + cifras.grupos_omitidos - len(mayores):
            nota = f"Solo los {MAX_BARRAS} con más trenes; hay {omitidos} más."
    partes = [
        tipo and tipo.strip().upper(),
        numero and f"Tren {numero}",
        subida and f"Desde {subida.nombre}",
        bajada and f"Hasta {bajada.nombre}",
        f"Del {cifras.desde:%d/%m/%Y} al {cifras.hasta:%d/%m/%Y}",
        f"{cifras.trenes_medidos} trenes medidos",
    ]
    return Grafico(
        titulo="Trenes con 5 minutos o más de retraso"
        if medida == "pct_con_retraso"
        else "Retraso medio",
        subtitulo=" · ".join(parte for parte in partes if parte),
        unidad="%" if medida == "pct_con_retraso" else "min",
        forma="linea" if eje == "dia" else "barras",
        puntos=[
            Punto(
                etiqueta=etiqueta,
                valor=getattr(grupo, medida),
                detalle=f"{grupo.con_retraso} de {grupo.trenes_medidos} con retraso",
            )
            if (grupo := grupos.get(clave))
            else Punto(etiqueta=etiqueta, valor=None, detalle="")
            for clave, etiqueta in etiquetas.items()
        ],
        nota=nota,
        enlace=_enlace(
            ctx,
            "puntualidad",
            desde=cifras.desde,
            hasta=cifras.hasta,
            origen=origen,
            destino=destino,
            numero=numero,
            tipo=tipo,
            eje=eje,
            medida=medida,
        ),
    )


@mcp.tool(title="Gráfico de un tren", annotations=SOLO_LECTURA, meta=CON_VISTA)
async def grafico_tren(
    ctx: Contexto,
    numero: Annotated[str, Field(description="Número del billete, por ejemplo «03162».")],
    fecha: Annotated[date | None, Field(description="Día de servicio. Por defecto, hoy.")] = None,
) -> Grafico:
    """Dibuja cómo cambia el retraso de un tren parada a parada en un día."""
    # Si el número tiene variantes, la que más se conoce.
    tren = max(
        await consultar_tren(ctx, numero, fecha),
        key=lambda t: sum(paso.retraso_min is not None for paso in t.paradas),
    )
    if all(paso.retraso_min is None for paso in tren.paradas):
        raise ToolError(
            f"No se conoce el retraso del tren {tren.numero} en ninguna parada el {tren.fecha}: "
            + f"su estado es «{tren.estado}». No significa que fuera puntual."
        )
    return Grafico(
        titulo=f"Retraso del tren {tren.numero} en cada parada",
        subtitulo=" · ".join(
            [
                *([tren.tipo] if tren.tipo else []),
                f"{tren.paradas[0].estacion} → {tren.paradas[-1].estacion}",
                f"{tren.fecha:%d/%m/%Y}",
            ]
        ),
        unidad="min",
        forma="linea",
        puntos=[
            Punto(
                etiqueta=paso.estacion,
                valor=paso.retraso_min,
                detalle=f"{paso.llegada if n else paso.salida:%H:%M}",
            )
            for n, paso in enumerate(tren.paradas)
        ],
        nota="La línea se corta en las paradas sin retraso conocido.",
        enlace=_enlace(ctx, "tren", numero=tren.numero, fecha=tren.fecha),
    )


# endregion

# region Sin MCP
# Las mismas herramientas con una dirección normal, para quien solo sabe abrir páginas (ADR-025).


@mcp.custom_route("/consulta", methods=["GET"])
@mcp.custom_route("/consulta/", methods=["GET"])
async def ayuda(_: Request) -> JSONResponse:
    """Dice qué se puede consultar y con qué argumentos."""
    return JSONResponse(
        {
            "uso": "/consulta/<nombre>?<argumento>=<valor>&…",
            "instrucciones": INSTRUCCIONES,
            "consultas": {
                herramienta.name: {
                    "descripcion": herramienta.description,
                    "argumentos": herramienta.input_schema["properties"],
                }
                for herramienta in await mcp.list_tools()
            },
        }
    )


@mcp.custom_route("/consulta/{nombre}", methods=["GET"])
async def consultar(peticion: Request) -> JSONResponse:
    """Llama a una herramienta con los argumentos de la dirección.

    Un error también lleva el código 200: con otro, muchos asistentes solo ven el número y no lo que
    tienen que corregir.
    """
    nombre, argumentos = peticion.path_params["nombre"], dict(peticion.query_params)
    herramientas = {h.name: h.input_schema["properties"] for h in await mcp.list_tools()}
    if nombre not in herramientas:
        return JSONResponse({"error": f"No existe. Las consultas son: {', '.join(herramientas)}."})
    # Sin esto se ignorarían, y la respuesta parecería la que se ha pedido.
    if sobran := argumentos.keys() - herramientas[nombre].keys():
        return JSONResponse(
            {
                "error": f"«{nombre}» no tiene {', '.join(sorted(sobran))}. "
                + f"Sus argumentos son: {', '.join(herramientas[nombre])}."
            }
        )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(peticion.app), base_url="http://mcp"
    ) as aqui_mismo:
        respuesta = await aqui_mismo.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": nombre, "arguments": argumentos},
            },
            headers={"Accept": "application/json"}
            | {
                cabecera: valor
                for cabecera, valor in peticion.headers.items()
                if cabecera in ("host", "x-forwarded-for", "x-forwarded-proto")
            },
        )
    resultado = respuesta.json()["result"]
    if resultado["isError"]:
        return JSONResponse({"error": resultado["content"][0]["text"]})
    return JSONResponse(resultado["structuredContent"])


# endregion

_guion = re.search(r"<script>(.*)</script>", PAGINA, re.DOTALL)
assert _guion
_firma = b64encode(sha256(_guion[1].encode()).digest()).decode()


@mcp.custom_route("/grafico", methods=["GET"])
async def pagina_grafico(_: Request) -> HTMLResponse:
    """Sirve la página suelta. Los datos los pide ella a `/mcp`, según lo que diga su dirección."""
    return HTMLResponse(
        PAGINA,
        headers={
            "Content-Security-Policy": f"default-src 'none'; script-src 'sha256-{_firma}'; "
            + f"style-src 'unsafe-inline' {LETRAS[0]}; font-src {LETRAS[1]}; "
            + "connect-src 'self'; base-uri 'none'; form-action 'none'; "
            + "frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


def main() -> None:
    """Sirve por HTTP en el puerto 8000. Solo lo alcanza nginx, que limita y publica las rutas."""
    mcp.run(
        "streamable-http",
        host="0.0.0.0",
        port=8000,
        # Ninguna herramienta necesita sesión: así no se guarda nada de cada visitante.
        stateless_http=True,
        json_response=True,
        # La comprobación de `Origin` protege servidores locales con datos privados. Aquí todo es
        # público y no hay sesión que robar, y puede rechazar a los propios clientes.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


if __name__ == "__main__":
    main()
