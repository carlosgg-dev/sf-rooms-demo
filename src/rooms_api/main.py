import os

from fastapi import FastAPI

from rooms_api.api.app import create_app
from rooms_api.config import Settings
from rooms_api.storage.database import Database


def app_from_env() -> FastAPI:
    settings = Settings.from_env(os.environ)
    return create_app(check_database=Database(settings.database_path).ping)
