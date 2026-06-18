from pydantic_settings import BaseSettings
import os

# Root folder ka absolute path
ROOT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../..")
)

class Settings(BaseSettings):
    NEO4J_URI: str = "neo4j://127.0.0.1:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "neo4j"

    DB_PATH: str = os.path.join(ROOT_DIR, "data/goe.db")
    CHROMA_PATH: str = os.path.join(ROOT_DIR, "data/chroma_db")

    # Domain configuration
    DOMAINS: list = ["GEO", "DEFENSE", "TECH", "CLIMATE"]
    
    # API settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    
    class Config:
        env_file = os.path.join(ROOT_DIR, ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()
print(f"ENV file path: {os.path.join(ROOT_DIR, '.env')}")
print(f"NEO4J_URI loaded: {settings.NEO4J_URI}")
print(f"Domains: {settings.DOMAINS}")