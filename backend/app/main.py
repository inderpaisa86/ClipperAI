from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import composicion
from app.core.configuracion import (
    HOSTS_PERMITIDOS,
    ORIGENES_PERMITIDOS,
    Configuracion,
    cargar_configuracion,
)
from app.core.errores import ErrorAplicacion
from app.core.rutas import RaizDatos
from app.core.seguridad import escribir_token, generar_token, token_valido
from app.db.conexion import conectar
from app.db.migraciones import aplicar_migraciones
from app.jobs.router import router as router_trabajos
from app.jobs.worker import Worker
from app.modules.ajustes.router import router as router_ajustes
from app.modules.biblioteca.router import router as router_biblioteca
from app.modules.contexto_visual.router import router as router_contexto_visual
from app.modules.seleccion.router import router as router_seleccion
from app.modules.produccion.router import router as router_produccion
from app.modules.analisis import service as analisis
from app.modules.analisis.router import router as router_analisis
from app.modules.candidates import service as candidatos
from app.modules.candidates.router import router as router_candidatos
from app.modules.contenido.router import router as router_contenido
from app.modules.exportacion.router import router as router_exportacion
from app.modules.paquetes.router import router as router_paquetes
from app.modules.transcripcion.router import router as router_transcripcion
from app.perfiles.cargador import cargar_perfiles
from app.modules.projects.router import router as router_proyectos
from app.modules.sistema.router import router as router_sistema
from app.modules.videos.router import router as router_videos
from app.modules.videos.selecciones import RegistroSelecciones

ENCABEZADO_TOKEN = "X-ClipperAI-Token"
PREFIJO_API = "/api/v1"
log = logging.getLogger("clipperai")


def _limpiar_huerfanos(conexion, raiz: RaizDatos) -> None:
    """Retira miniaturas y archivos de características huérfanos. Un fallo se registra y no impide arrancar."""
    try:
        analisis.limpiar_derivados_huerfanos(conexion, raiz)
    except Exception:  # noqa: BLE001 - la limpieza nunca debe impedir que la aplicación arranque
        log.warning("La limpieza de miniaturas huérfanas falló al arrancar.")
    try:
        candidatos.limpiar_derivados_huerfanos(conexion, raiz)
    except Exception:  # noqa: BLE001 - igual que arriba
        log.warning("La limpieza de archivos de características huérfanos falló al arrancar.")


def crear_aplicacion(configuracion: Configuracion | None = None) -> FastAPI:
    config = configuracion or cargar_configuracion()
    composicion.registrar()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        config.data_dir.mkdir(parents=True, exist_ok=True)
        conexion = conectar(config.ruta_base_datos)
        try:
            aplicar_migraciones(conexion)
            _limpiar_huerfanos(conexion, RaizDatos(config.data_dir))
        finally:
            conexion.close()

        token = generar_token()
        escribir_token(config.ruta_token, token)
        app.state.configuracion = config
        app.state.token = token
        worker: Worker | None = None
        if config.iniciar_trabajos:
            worker = Worker(
                config.ruta_base_datos,
                config.ruta_bloqueo_worker,
                RaizDatos(config.data_dir),
            )
            worker.iniciar()
        app.state.worker = worker
        try:
            yield
        finally:
            if worker is not None:
                worker.detener()
            config.ruta_token.unlink(missing_ok=True)

    app = FastAPI(title="ClipperAI", version="0.1.0", lifespan=ciclo_de_vida)
    app.state.selecciones = RegistroSelecciones()
    app.state.lanzadores = composicion.lanzadores()
    app.state.configuraciones = composicion.configuraciones()
    # Un perfil inválido impide construir la aplicación, con un mensaje que nombra el archivo (sección 7.2).
    app.state.perfiles = cargar_perfiles()

    @app.exception_handler(ErrorAplicacion)
    async def manejar_error_aplicacion(request: Request, error: ErrorAplicacion) -> JSONResponse:
        return JSONResponse({"detalle": error.mensaje}, status_code=error.estado)

    @app.exception_handler(RequestValidationError)
    async def manejar_datos_invalidos(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        primero = error.errors()[0] if error.errors() else {}
        campo = ".".join(str(parte) for parte in primero.get("loc", [])[1:]) or "datos"
        return JSONResponse(
            {"detalle": f"Dato no válido en '{campo}'."},
            status_code=422,
        )

    @app.middleware("http")
    async def proteger_acceso(
        request: Request, siguiente: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.headers.get("host", "") not in HOSTS_PERMITIDOS:
            return JSONResponse({"detalle": "Host no permitido"}, status_code=403)

        origen = request.headers.get("origin")
        if origen is not None and origen not in ORIGENES_PERMITIDOS:
            return JSONResponse({"detalle": "Origen no permitido"}, status_code=403)

        if request.url.path.startswith(PREFIJO_API):
            recibido = request.headers.get(ENCABEZADO_TOKEN)
            if not token_valido(recibido, request.app.state.token):
                return JSONResponse({"detalle": "Token de sesión inválido"}, status_code=401)

        return await siguiente(request)

    app.include_router(router_sistema, prefix=PREFIJO_API)
    app.include_router(router_proyectos, prefix=PREFIJO_API)
    app.include_router(router_videos, prefix=PREFIJO_API)
    app.include_router(router_trabajos, prefix=PREFIJO_API)
    app.include_router(router_analisis, prefix=PREFIJO_API)
    app.include_router(router_candidatos, prefix=PREFIJO_API)
    app.include_router(router_ajustes, prefix=PREFIJO_API)
    app.include_router(router_exportacion, prefix=PREFIJO_API)
    app.include_router(router_contenido, prefix=PREFIJO_API)
    app.include_router(router_paquetes, prefix=PREFIJO_API)
    app.include_router(router_biblioteca, prefix=PREFIJO_API)
    app.include_router(router_contexto_visual, prefix=PREFIJO_API)
    app.include_router(router_seleccion, prefix=PREFIJO_API)
    app.include_router(router_produccion, prefix=PREFIJO_API)
    app.include_router(router_transcripcion, prefix=PREFIJO_API)
    return app


app = crear_aplicacion()
