import os
from dotenv import load_dotenv

# Load environment variables from a .env file if present
load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'mabarqueue-secret-key-12345'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///mabarqueue.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
