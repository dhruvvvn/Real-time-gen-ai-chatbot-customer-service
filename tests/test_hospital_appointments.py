import shutil
from pathlib import Path
from fastapi.testclient import TestClient

from api.main import app
from chatbot.hospital.service import DATASET_PATH, HospitalAppointmentService


def test_hospital_doctors_and_dataset_seeded():
    svc = HospitalAppointmentService()
    docs = svc.list_doctors()
    assert len(docs) == 8
    assert docs[0]["doctor_id"] == "Doctor 1"
    assert docs[7]["doctor_id"] == "Doctor 8"
    appts = svc.list_appointments()
    assert len(appts) >= 12


def test_hospital_appointment_lifecycle_and_chat_intents(tmp_path):
    temp_ds = tmp_path / "hospital_appointments_dataset.json"
    shutil.copy2(DATASET_PATH, temp_ds)
    svc = HospitalAppointmentService(dataset_path=temp_ds)

    # 1. Book appointment via conversational chat intent with Doctor 1
    act = svc.try_handle_chat(
        "Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210",
        "",
    )
    assert act.handled is True
    assert act.action_type == "booked"
    assert act.appointment is not None
    ref_id = act.appointment["reference_id"]
    assert ref_id.startswith("SSH-")
    assert act.appointment["doctor_id"] == "Doctor 1"
    assert act.appointment["patient_name"] == "Rahul Sharma"
    assert act.appointment["slot"] == "10:30 AM"

    # 2. Check appointment status by reference ID via chat
    status_act = svc.try_handle_chat(f"Check appointment status for {ref_id}", "")
    assert status_act.handled is True
    assert status_act.action_type == "status"
    assert ref_id in status_act.answer
    assert "Rahul Sharma" in status_act.answer

    # 3. Reschedule appointment via chat
    resched_act = svc.try_handle_chat(f"Reschedule {ref_id} to 02:30 PM", "")
    assert resched_act.handled is True
    assert resched_act.action_type == "rescheduled"
    assert resched_act.appointment["slot"] == "02:30 PM"

    # 4. Cancel appointment via chat
    cancel_act = svc.try_handle_chat(f"Cancel appointment {ref_id}", "")
    assert cancel_act.handled is True
    assert cancel_act.action_type == "cancelled"
    assert cancel_act.appointment["status"] == "Cancelled"


def test_appointments_rest_endpoints():
    client = TestClient(app)
    r_docs = client.get("/api/v1/appointments/doctors")
    assert r_docs.status_code == 200
    data = r_docs.json()
    assert len(data["doctors"]) == 8
    assert len(data["packages"]) >= 3

    r_list = client.get("/api/v1/appointments?doctor_id=Doctor%201")
    assert r_list.status_code == 200
    assert r_list.json()["total"] >= 2
