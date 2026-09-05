import sys
import os

# Add src to Python path so we can import chatbot module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from chatbot.db.engine import engine, Base
import chatbot.db.models  # Import to register models with Base

def init_db():
    print("Creating tables in database...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")

if __name__ == "__main__":
    init_db()
