"""文件日志：落 data/logs，按日文件、单文件 2MB 封顶、保留 7 天（设计 §9）。

只记录启动/退出/迁移/备份/降级/错误，绝不记录学生姓名与积分明细。
"""

from __future__ import annotations

import contextlib
import logging
from datetime import date, timedelta
from pathlib import Path

MAX_LOG_BYTES = 2 * 1024 * 1024
KEEP_DAYS = 7
_CONFIGURED: set[str] = set()


class _DailySizeHandler(logging.Handler):
    def __init__(self, logs_dir: Path) -> None:
        super().__init__()
        self.logs_dir = logs_dir
        self._stream = None
        self._current: Path | None = None

    def _path_for_today(self) -> Path:
        return self.logs_dir / f"petgarden-{date.today():%Y%m%d}.log"

    def emit(self, record: logging.LogRecord) -> None:
        try:
            path = self._path_for_today()
            if path != self._current:
                self.close_stream()
                self.logs_dir.mkdir(parents=True, exist_ok=True)
                self._stream = open(path, "a", encoding="utf-8")  # noqa: SIM115 日志流跨 emit 复用
                self._current = path
            if self._stream is not None and self._stream.tell() > MAX_LOG_BYTES:
                return  # 当日已封顶，丢弃后续日志保课堂
            self._stream.write(self.format(record) + "\n")
            self._stream.flush()
        except OSError:
            pass  # 日志失败绝不阻塞上课

    def close_stream(self) -> None:
        if self._stream is not None:
            with contextlib.suppress(OSError):
                self._stream.close()
            self._stream = None
            self._current = None

    def close(self) -> None:
        self.close_stream()
        super().close()


def prune_old_logs(logs_dir: Path, keep_days: int = KEEP_DAYS) -> None:
    cutoff = date.today() - timedelta(days=keep_days)
    try:
        for path in logs_dir.glob("petgarden-*.log"):
            stamp = path.stem.removeprefix("petgarden-")
            try:
                file_date = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))
            except (ValueError, IndexError):
                continue
            if file_date < cutoff:
                path.unlink(missing_ok=True)
    except OSError:
        pass


def setup_logging(logs_dir: Path) -> logging.Logger:
    logger = logging.getLogger("petgarden")
    key = str(logs_dir.resolve())
    if key in _CONFIGURED:
        return logger
    logs_dir.mkdir(parents=True, exist_ok=True)
    prune_old_logs(logs_dir)
    handler = _DailySizeHandler(logs_dir)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    # uvicorn 的 logger 不挂在 petgarden 下；windowed exe 里 sys.stderr 为
    # None，默认 lastResort 写标准流会出问题，统一接管到同一个文件 handler。
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(name)
        uv_logger.handlers = [handler]
        uv_logger.setLevel(logging.WARNING)
        uv_logger.propagate = False
    _CONFIGURED.add(key)
    return logger
