from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class PortableError(Exception):
    """启动/数据层致命错误，message 为教师可懂文案（设计 §3.6）。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


TEACHER_MESSAGES = {
    "READONLY": (
        "U 盘现在不能写入，宠物园没法保存数据。"
        "请检查 U 盘的写保护开关，或换一个 U 盘把整个文件夹拷过去。"
    ),
    "INCOMPLETE": "程序文件不完整，可能是拷贝时漏了隐藏文件夹。请把整个 PetGarden 文件夹重新拷到 U 盘。",
    "DATA_CORRUPT": "数据文件损坏了，先别删任何文件，联系开发者处理。",
    "NO_SPACE": "U 盘空间不够了，请删掉一些不用的文件再打开。",
    "UNSUPPORTED": "这台电脑的系统版本太旧，宠物园需要 Windows 10 或 11（64 位）。",
    "START_FAILED": "宠物园没能打开，错误记录已保存在 U 盘里，把 U 盘交给开发者就能查。",
}


def teacher_message(code: str) -> str:
    return TEACHER_MESSAGES.get(code, TEACHER_MESSAGES["START_FAILED"])


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        parts: list[str] = []
        for err in exc.errors()[:3]:
            loc = ".".join(
                str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")
            )
            parts.append(f"{loc or '参数'}: {err.get('msg', '')}")
        message = "；".join(parts) or "参数校验失败"
        return JSONResponse(
            status_code=422, content=error_body("VALIDATION_ERROR", message)
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse | PlainTextResponse:
        if request.url.path.startswith("/api"):
            code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
            message = "接口不存在" if exc.status_code == 404 else "请求失败"
            return JSONResponse(
                status_code=exc.status_code, content=error_body(code, message)
            )
        return PlainTextResponse("Not Found", status_code=exc.status_code)