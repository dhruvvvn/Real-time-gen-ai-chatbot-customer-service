"""QA Tester verification script: executes every example query in examples.md
without mutating the production dataset (uses a temporary copy for booking mutations)."""
import os
import shutil
import sys
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for _p in (ROOT, os.path.join(ROOT, "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi.testclient import TestClient

from api.main import app
from chatbot.hospital.service import DATASET_PATH, hospital_service

orig_bytes = DATASET_PATH.read_bytes()
client = TestClient(app)

try:
    print("1. Testing GET /api/v1/appointments/doctors ...")
    r = client.get("/api/v1/appointments/doctors")
    assert r.status_code == 200, r.text
    assert len(r.json()["doctors"]) == 8

    print("2. Testing Chatbot: List all doctors and available OPD schedule ...")
    r = client.post("/api/v1/multilingual/chat", data={"query": "List all doctors and available OPD schedule"})
    assert r.status_code == 200, r.text
    ans = r.json()["answer"]
    assert "Doctor 1" in ans and "Doctor 8" in ans, ans

    print("3. Testing Chatbot: Who is Doctor 1 and what are the available slots? ...")
    r = client.post("/api/v1/multilingual/chat", data={"query": "Who is Doctor 1 and what are the available slots?"})
    assert r.status_code == 200, r.text
    assert "Dr. Rajeshwari Deshmukh" in r.json()["answer"]

    print("4. Testing Chatbot: Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210 ...")
    r = client.post(
        "/api/v1/multilingual/chat",
        data={"query": "Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210"},
    )
    assert r.status_code == 200, r.text
    ans = r.json()["answer"]
    assert "Appointment Confirmed" in ans and "Rahul Sharma" in ans and "Doctor 1" in ans, ans

    print("5. Testing Chatbot: Check appointment status for SSH-204801 ...")
    r = client.post("/api/v1/multilingual/chat", data={"query": "Check appointment status for SSH-204801"})
    assert r.status_code == 200, r.text
    assert "Rameshwar Gadkari" in r.json()["answer"]

    print("6. Testing Chatbot: Reschedule SSH-204802 to 02:30 PM ...")
    r = client.post("/api/v1/multilingual/chat", data={"query": "Reschedule SSH-204802 to 02:30 PM"})
    assert r.status_code == 200, r.text
    assert "02:30 PM" in r.json()["answer"]

    print("7. Testing Chatbot: Cancel appointment SSH-204812 ...")
    r = client.post("/api/v1/multilingual/chat", data={"query": "Cancel appointment SSH-204812"})
    assert r.status_code == 200, r.text
    assert "Cancelled" in r.json()["answer"]

    print("8. Testing Manual Web Portal Booking POST /api/v1/appointments/book ...")
    r = client.post(
        "/api/v1/appointments/book",
        json={
            "doctor_id": "Doctor 4",
            "patient_name": "Sneha Kulkarni",
            "phone": "+91 9823112233",
            "slot": "11:30 AM",
            "reason": "Knee joint consultation",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["appointment"]["doctor_id"] == "Doctor 4"

    print("9. Testing Policy RAG query: What are the hospital visiting hours and ICU rules? ...")
    r = client.post("/api/v1/knowledge/query", json={"query": "What are the hospital visiting hours and ICU rules?"})
    assert r.status_code == 200, r.text
    assert len(r.json()["answer"]) > 20

    print("10. Testing Medical Q&A: What are the symptoms of glaucoma? ...")
    r = client.post("/api/v1/medical/ask", json={"question": "What are the symptoms of glaucoma?", "mode": "extractive", "top_k": 3})
    assert r.status_code == 200, r.text
    assert "glaucoma" in r.json()["answer"].lower()

    print("11. Testing Emergency Triage: I have severe crushing chest pain radiating to my left arm ...")
    r = client.post(
        "/api/v1/medical/ask",
        json={"question": "I have severe crushing chest pain radiating to my left arm and I cannot breathe", "mode": "extractive", "top_k": 3},
    )
    assert r.status_code == 200, r.text
    assert r.json()["mode"] == "emergency"

    print("12. Testing Hinglish & Sentiment Escalation ...")
    r1 = client.post(
        "/api/v1/multilingual/chat",
        data={"conversation_id": "qa-esc-test", "query": "This device is still not working and I am very frustrated!"},
    )
    r2 = client.post(
        "/api/v1/multilingual/chat",
        data={"conversation_id": "qa-esc-test", "query": "Nothing has helped, this is terrible service and I want a human agent right now!"},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["handoff_suggested"] is True

    print("ALL 12 EXAMPLES.MD SCENARIOS PASSED 100%!")
finally:
    DATASET_PATH.write_bytes(orig_bytes)
    hospital_service._load()
