import sys
import os
import argparse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from chatbot.ingestion.pipeline import IngestionPipeline

def run_ingestion():
    parser = argparse.ArgumentParser(description="Run incremental ingestion for a source")
    parser.add_argument("source_id", nargs="?", type=int, default=1)
    source_id = parser.parse_args().source_id
    print(f"Running ingestion for source ID {source_id}...")
    pipeline = IngestionPipeline(source_id=source_id)
    pipeline.run()
    print("Done.")

if __name__ == "__main__":
    run_ingestion()
