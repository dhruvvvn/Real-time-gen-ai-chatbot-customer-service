import os
import time
import subprocess
import requests

def run_demo():
    print("--- GenAI Chatbot Task 1 Demo ---")
    
    # 1. Start API (in background, manually for actual demo, here just printing steps)
    print("Step 1: Start the FastAPI server")
    print("   uvicorn api.main:app --reload")
    
    # 2. Seed Source
    print("\nStep 2: Add local directory source")
    print("   python scripts/seed_sources.py")
    
    # 3. Create a file
    print("\nStep 3: Creating a sample knowledge file...")
    sample_dir = "data/knowledge_sources/sample"
    os.makedirs(sample_dir, exist_ok=True)
    with open(f"{sample_dir}/test_doc.txt", "w") as f:
        f.write("The magic word for the secret system is 'Antigravity'.")
        
    print(f"Created file in {sample_dir}/test_doc.txt")
    
    # 4. Trigger ingestion
    print("\nStep 4: Trigger ingestion")
    print("   python scripts/run_ingestion.py")
    
    # 5. UI
    print("\nStep 5: Run UI")
    print("   streamlit run ui/app.py")
    
if __name__ == "__main__":
    run_demo()
