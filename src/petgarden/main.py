"""FastAPI 应用工厂。

启动时先做数据自检（完整性/迁移/自动备份，见 services/database.py），
再建 engine。写接口在启动器模式下必须携带启动令牌（header 或 cookie）。
"""

from __future__ import annotations

import logging
import secrets

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from petgarden.api import classes, data, ecology, pets, rollcall, scoring, students, system
from petgarden.api import settings as settings_api
from petgarden.config import Settings
from petgarden.db import create_engine_for, make_session_factory, seed_defaults
from petgarden.errors import register_error_handlers
from petgarden.logging_setup import setup_logging
from petgarden.services.backup import MAX_IMPORT_BYTES
from petgarden.services.database import prepare_database
from petgarden.static import mount_static

logger = logging.getLogger("petgarden.main")

_DEV_ORIGINS = {"http://127.0.0.1:5173", "http://localhost:5173"}
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
TOKEN_COOKIE = "petgarden_token"
TOKEN_HEADER = "x-petgarden-token"
# 导入请求体上限：备份 JSON 5MB + confirm 等外层开销，在解析前按 Content-Length 拦截
_MAX_IMPORT_REQUEST_BYTES = MAX_IMPORT_BYTES + 64 * 1024


def _token_ok(request: Request, expected: str) -> bool:
    provided = request.headers.get(TOKEN_HEADER) or request.cookies.get(TOKEN_COOKIE) or ""
    return bool(provided) and secrets.compare_digest(provided, expected)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.ensure_dirs()
    setup_logging(settings.logs_dir)

    result = prepare_database(settings)
    if result.notice and not settings.startup_notice:
        settings.startup_notice = result.notice

    engine = create_engine_for(settings.db_path)
    seed_defaults(engine)

    app = FastAPI(
        title="PetGarden",
        version=settings.version,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.shutdown_callback = None

    register_error_handlers(app)

    @app.middleware("http")
    async def guard(request: Request, call_next):  # noqa: ANN001, ANN202
        # 导入大小前置拦截，避免超大 JSON 全量解析进内存
        if request.url.path == "/api/import" and request.method == "POST":
            length = request.headers.get("content-length")
            if length and length.isdigit() and int(length) > _MAX_IMPORT_REQUEST_BYTES:
                return JSONResponse(
                    status_code=422,
                    content={"error": {"code": "IMPORT_INVALID", "message": "备份文件超过 5MB 限制。"}},
                )
        if request.method in _WRITE_METHODS:
            origin = request.headers.get("origin")
            if origin:
                host = request.headers.get("host", "")
                allowed = {f"http://{host}", f"https://{host}", *_DEV_ORIGINS}
                if origin not in allowed:
                    return JSONResponse(
                        status_code=403,
                        content={"error": {"code": "FORBIDDEN", "message": "跨站请求被拒绝。"}},
                    )
            # 启动令牌：本机其他程序/网页猜到端口也改不了分
            if settings.launch_token and not _token_ok(request, settings.launch_token):
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "TOKEN_REQUIRED",
                            "message": "请从 PetGarden 程序窗口里操作。",
                        }
                    },
                )
        response = await call_next(request)
        # 启动器以 ?t=<令牌> 打开页面时种 cookie，刷新后写接口仍可用
        token_param = request.query_params.get("t")
        if (
            settings.launch_token
            and token_param
            and secrets.compare_digest(token_param, settings.launch_token)
        ):
            response.set_cookie(
                TOKEN_COOKIE, settings.launch_token, httponly=True, samesite="strict", path="/"
            )
        return response

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": settings.version}

    app.include_router(classes.router)
    app.include_router(students.router)
    app.include_router(scoring.router)
    app.include_router(pets.router)
    app.include_router(rollcall.router)
    app.include_router(data.router)
    app.include_router(settings_api.router)
    app.include_router(system.router)
    app.include_router(ecology.router)

    mount_static(app, settings.frontend_dist, portable=settings.portable)
    return app


app = create_app()
