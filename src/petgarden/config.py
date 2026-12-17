"""应用配置：路径全部按便携锚点规则解析（见 paths.py）。"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from petgarden import paths

VERSION = "0.2.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PETGARDEN_")

    # 显式传参仅供开发/测试注入临时目录；冻结版生产入口从不传，
    # 且冻结版忽略 PETGARDEN_DATA_DIR 环境变量（见 paths.resolve_data_dir）。
    data_dir: Path | None = None
    version: str = VERSION
    build_time: str = Field(default_factory=lambda: os.environ.get("PETGARDEN_BUILD_TIME", "dev"))
    # 启动令牌：启动器每次启动随机生成，写接口必须携带；开发模式为空则不校验。
    launch_token: str | None = None
    # 启动期提示（异常退出/恢复等教师语言文案），由启动器/数据自检填充。
    startup_notice: str | None = None

    @model_validator(mode="after")
    def _resolve_data_dir(self) -> Settings:
        # 环境变量已由 pydantic-settings 注入 data_dir；冻结版必须丢弃它，
        # 防止数据被误配到学校电脑系统盘。
        explicit = self.data_dir
        if paths.is_frozen() and os.environ.get("PETGARDEN_DATA_DIR"):
            explicit = None
        object.__setattr__(self, "data_dir", paths.resolve_data_dir(explicit))
        return self

    @property
    def portable(self) -> bool:
        return paths.is_frozen()

    @property
    def db_path(self) -> Path:
        return self.data_dir / "petgarden.db"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def runtime_dir(self) -> Path:
        return self.data_dir / ".runtime"

    @property
    def frontend_dist(self) -> Path:
        return paths.frontend_dist_dir()

    @property
    def migrations_dir(self) -> Path:
        return paths.migrations_dir()

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.backups_dir, self.exports_dir, self.logs_dir, self.runtime_dir):
            d.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    return Settings()
