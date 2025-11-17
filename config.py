import os
from dotenv import load_dotenv

# Proje klasörünün tam yolu (C:\Users\MSI\PyCharmProjects\PythonProject gibi)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# instance klasörünün tam yolu
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev")
    # Varsayılan: instance/app.db'ye tam path ile bağlan
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "SQLALCHEMY_DATABASE_URI",
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'app.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt")

    IYZICO_API_KEY = os.getenv("IYZICO_API_KEY")
    IYZICO_SECRET_KEY = os.getenv("IYZICO_SECRET_KEY")
    IYZICO_BASE_URL = os.getenv("IYZICO_BASE_URL", "https://sandbox-api.iyzipay.com")
