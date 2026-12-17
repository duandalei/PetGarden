"""Alembic 环境：数据库路径由程序注入（config.attributes['db_path']），
也可用环境变量 PETGARDEN_DB_URL 覆盖（开发手工跑 alembic 时）。
迁移脚本随发布包 _internal/migrations 分发，运行时离线执行。
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _db_url() -> str:
    url = os.environ.get("PETGARDEN_DB_URL")
    if url:
        return url
    db_path = config.attributes.get("db_path")
    if db_path is None:
        raise RuntimeError("未提供数据库路径（config.attributes['db_path']）")
    return f"sqlite:///{db_path}"


def run_migrations_offline() -> None:
    context.configure(url=_db_url(), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_db_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
