from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_port: int = 8000
    database_url: str = "mysql+aiomysql://tile_user:tile_secret@db:3306/tile_orders"
    manticore_host: str = "manticore"
    manticore_port: int = 9308

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
