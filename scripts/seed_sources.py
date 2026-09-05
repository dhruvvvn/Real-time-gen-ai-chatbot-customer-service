import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from chatbot.db.engine import get_session
from chatbot.db.models import Source

def seed_sources():
    db = next(get_session())
    
    # Check if exists
    config = {
        "path": "data/knowledge_sources/sample",
        "extensions": [".txt", ".md", ".pdf", ".html"],
        "recursive": True,
    }
    existing = db.query(Source).filter(Source.name == "local_docs").first()
    if existing:
        existing.config = config
        db.commit()
        print("Updated source 'local_docs'.")
        db.close()
        return
        
    source = Source(
        name="local_docs",
        source_type="local_directory",
        config=config
    )
    db.add(source)
    db.commit()
    db.close()
    print("Added source 'local_docs'.")

if __name__ == "__main__":
    seed_sources()
