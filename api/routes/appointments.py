from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from chatbot.hospital.service import hospital_service

router = APIRouter()


class AppointmentBookRequest(BaseModel):
    doctor_id: str = Field(..., description="Doctor 1..8, doctor name, or specialty")
    patient_name: str = Field(..., min_length=1)
    phone: str = Field(default="+91 9823000000")
    date: Optional[str] = None
    slot: Optional[str] = None
    reason: str = Field(default="OPD Consultation")
    booked_via: str = Field(default="Web Portal")


class AppointmentRescheduleRequest(BaseModel):
    date: Optional[str] = None
    slot: Optional[str] = None


@router.get("/doctors")
def get_doctors(date: Optional[str] = None):
    return {
        "doctors": hospital_service.list_doctors(date=date),
        "packages": hospital_service.list_packages(),
    }


@router.get("")
@router.get("/list")
def get_appointments(
    doctor_id: Optional[str] = None,
    patient_name: Optional[str] = None,
    reference_id: Optional[str] = None,
    status: Optional[str] = None,
):
    items = hospital_service.list_appointments(
        doctor_id=doctor_id,
        patient_name=patient_name,
        reference_id=reference_id,
        status=status,
    )
    return {"total": len(items), "appointments": items}


@router.post("/book")
def book_appointment(req: AppointmentBookRequest):
    try:
        booked = hospital_service.book_appointment(
            doctor_query=req.doctor_id,
            patient_name=req.patient_name,
            phone=req.phone,
            date=req.date,
            slot=req.slot,
            reason=req.reason,
            booked_via=req.booked_via,
        )
        return {"status": "confirmed", "appointment": booked}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{reference_id}/cancel")
def cancel_appointment(reference_id: str):
    cancelled = hospital_service.cancel_appointment(reference_id)
    if not cancelled:
        raise HTTPException(status_code=404, detail=f"Appointment {reference_id} not found")
    return {"status": "cancelled", "appointment": cancelled}


@router.post("/{reference_id}/reschedule")
def reschedule_appointment(reference_id: str, req: AppointmentRescheduleRequest):
    updated = hospital_service.reschedule_appointment(
        reference_id, new_date=req.date, new_slot=req.slot
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Appointment {reference_id} not found")
    return {"status": "rescheduled", "appointment": updated}
