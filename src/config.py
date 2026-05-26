"""CDP Service 配置"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    host: str = os.getenv("CDP_HOST", "0.0.0.0")
    port: int = int(os.getenv("CDP_PORT", "8103"))
    debug: bool = os.getenv("CDP_DEBUG", "false").lower() == "true"


config = Config()
