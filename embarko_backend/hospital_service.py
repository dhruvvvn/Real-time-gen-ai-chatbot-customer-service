"""Hospital Doctors, Slots & Real-Time Appointment Booking Service.

Provides:
- Persistent dataset storage backed by `data/hospital/hospital_appointments_dataset.json`
- Full lookup & booking for `Doctor 1` .. `Doctor 8` (by number, name, or specialty)
- Slot availability validation, conflict prevention, cancellation, and rescheduling
- Natural-language conversational appointment handler integrated into the chatbot
"""
from __future__ import annotations

import json
import random
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import os
import shutil

APP_ROOT = Path(__file__).resolve().parent
SEED_DATASET_PATH = APP_ROOT / "data" / "hospital_appointments_dataset.json"
DATA_DIR = Path(os.environ.get("DATA_DIR", str(APP_ROOT / "data")))
DATASET_PATH = DATA_DIR / "hospital_appointments_dataset.json"
if not DATASET_PATH.exists() and SEED_DATASET_PATH.exists():
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SEED_DATASET_PATH, DATASET_PATH)


@dataclass
class ChatAppointmentAction:
    handled: bool = False
    action_type: str = ""  # "booked" | "cancelled" | "rescheduled" | "status" | "schedule" | "doctors_list"
    answer: str = ""
    appointment: Optional[dict[str, Any]] = None
    appointments: list[dict[str, Any]] = field(default_factory=list)
    doctor: Optional[dict[str, Any]] = None


class HospitalAppointmentService:
    def __init__(self, dataset_path: Path | str = DATASET_PATH):
        self.dataset_path = Path(dataset_path)
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        with self._lock:
            if self.dataset_path.exists():
                self._data = json.loads(self.dataset_path.read_text(encoding="utf-8"))
            else:
                self._data = {"doctors": [], "health_packages": [], "appointments": []}

    def _save(self) -> None:
        self.dataset_path.parent.mkdir(parents=True, exist_ok=True)
        self.dataset_path.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def list_doctors(self, date: Optional[str] = None) -> list[dict[str, Any]]:
        target_date = date or datetime.now().strftime("%Y-%m-%d")
        doctors = []
        for doc in self._data.get("doctors", []):
            d_copy = dict(doc)
            booked_slots = {
                a["slot"]
                for a in self._data.get("appointments", [])
                if a.get("doctor_id") == doc["doctor_id"]
                and a.get("date") == target_date
                and a.get("status") not in ("Cancelled",)
            }
            all_slots = list(doc.get("slots", []))
            d_copy["booked_slots"] = sorted(booked_slots)
            d_copy["available_slots"] = [s for s in all_slots if s not in booked_slots]
            d_copy["total_appointments"] = sum(
                1
                for a in self._data.get("appointments", [])
                if a.get("doctor_id") == doc["doctor_id"] and a.get("status") != "Cancelled"
            )
            doctors.append(d_copy)
        return doctors

    def list_packages(self) -> list[dict[str, Any]]:
        return list(self._data.get("health_packages", []))

    def resolve_doctor(self, query_or_id: str) -> Optional[dict[str, Any]]:
        if not query_or_id:
            return None
        text = query_or_id.lower().strip()
        doctors = self._data.get("doctors", [])

        # 1. Exact doctor_id or name match
        for doc in doctors:
            if text in (
                doc["doctor_id"].lower(),
                doc["name"].lower(),
                doc["specialist_name"].lower(),
                doc["short_code"].lower(),
            ):
                return doc

        # 2. Explicit "Doctor <N>" / "Doc <N>" / "Dr <N>" / "Dr. <N>" pattern
        m = re.search(r"\b(?:doctor|doc|dr\.?)\s*#?\s*([1-8])\b", text)
        if m:
            target_id = f"Doctor {m.group(1)}"
            for doc in doctors:
                if doc["doctor_id"] == target_id:
                    return doc

        # 3. Specialist surname / keyword match
        best_doc = None
        best_hits = 0
        for doc in doctors:
            hits = sum(1 for kw in doc.get("keywords", []) if kw in text)
            if hits > best_hits:
                best_hits = hits
                best_doc = doc
        return best_doc

    def list_appointments(
        self,
        doctor_id: Optional[str] = None,
        patient_name: Optional[str] = None,
        reference_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        items = list(self._data.get("appointments", []))
        if doctor_id:
            doc = self.resolve_doctor(doctor_id)
            canonical_id = doc["doctor_id"] if doc else doctor_id
            items = [a for a in items if a.get("doctor_id", "").lower() == canonical_id.lower()]
        if reference_id:
            ref_clean = reference_id.strip().upper()
            items = [a for a in items if a.get("reference_id", "").upper() == ref_clean]
        if patient_name:
            p_low = patient_name.strip().lower()
            items = [a for a in items if p_low in a.get("patient_name", "").lower()]
        if status:
            s_low = status.strip().lower()
            items = [a for a in items if a.get("status", "").lower() == s_low]
        return list(reversed(items))

    def _next_reference_id(self) -> str:
        existing = {a.get("reference_id", "") for a in self._data.get("appointments", [])}
        base = 204813 + len(existing)
        while True:
            cand = f"SSH-{base}"
            if cand not in existing:
                return cand
            base += 1

    def book_appointment(
        self,
        doctor_query: str,
        patient_name: str,
        phone: str = "+91 9800000000",
        date: Optional[str] = None,
        slot: Optional[str] = None,
        reason: str = "General OPD Consultation",
        booked_via: str = "Web Portal",
    ) -> dict[str, Any]:
        doc = self.resolve_doctor(doctor_query)
        if not doc:
            raise ValueError(
                "Could not identify the requested doctor. Please specify Doctor 1 through Doctor 8 (or the specialist's name/department)."
            )

        target_date = (date or "").strip() or datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            booked_slots = {
                a["slot"]
                for a in self._data.get("appointments", [])
                if a.get("doctor_id") == doc["doctor_id"]
                and a.get("date") == target_date
                and a.get("status") != "Cancelled"
            }
            all_slots = list(doc.get("slots", []))
            open_slots = [s for s in all_slots if s not in booked_slots]

            chosen_slot = (slot or "").strip()
            slot_adjusted = False
            if chosen_slot:
                # Normalize e.g. "10:30 am" -> "10:30 AM"
                norm = self._normalize_slot(chosen_slot, all_slots)
                if norm in booked_slots:
                    if not open_slots:
                        raise ValueError(f"All slots for {doc['doctor_id']} on {target_date} are currently booked.")
                    chosen_slot = open_slots[0]
                    slot_adjusted = True
                else:
                    chosen_slot = norm
            else:
                chosen_slot = open_slots[0] if open_slots else (all_slots[0] if all_slots else "10:30 AM")

            ref_id = self._next_reference_id()
            record = {
                "reference_id": ref_id,
                "doctor_id": doc["doctor_id"],
                "doctor_name": doc["name"],
                "department": doc["department"],
                "room": doc["room"],
                "consultation_fee_inr": doc["consultation_fee_inr"],
                "patient_name": (patient_name or "").strip() or "Walk-In Patient",
                "phone": (phone or "").strip() or "+91 9800000000",
                "date": target_date,
                "slot": chosen_slot,
                "reason": (reason or "").strip() or "OPD Consultation",
                "status": "Confirmed",
                "booked_via": booked_via,
                "slot_adjusted": slot_adjusted,
                "created_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            }
            self._data.setdefault("appointments", []).append(record)
            self._save()
            return record

    def cancel_appointment(self, reference_id: str) -> Optional[dict[str, Any]]:
        ref_clean = (reference_id or "").strip().upper()
        with self._lock:
            for a in self._data.get("appointments", []):
                if a.get("reference_id", "").upper() == ref_clean:
                    a["status"] = "Cancelled"
                    self._save()
                    return dict(a)
        return None

    def reschedule_appointment(
        self, reference_id: str, new_date: Optional[str] = None, new_slot: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        ref_clean = (reference_id or "").strip().upper()
        with self._lock:
            for a in self._data.get("appointments", []):
                if a.get("reference_id", "").upper() == ref_clean:
                    doc = self.resolve_doctor(a.get("doctor_id", "Doctor 1"))
                    all_slots = doc.get("slots", []) if doc else []
                    if new_date:
                        a["date"] = new_date.strip()
                    if new_slot:
                        a["slot"] = self._normalize_slot(new_slot.strip(), all_slots)
                    a["status"] = "Confirmed"
                    self._save()
                    return dict(a)
        return None

    @staticmethod
    def _normalize_slot(raw_slot: str, valid_slots: list[str]) -> str:
        s = raw_slot.strip().upper().replace(".", "")
        m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?$", s)
        if m:
            hh = int(m.group(1))
            mm = m.group(2) or "00"
            mer = m.group(3)
            if not mer:
                mer = "AM" if 8 <= hh <= 11 else "PM"
            formatted = f"{hh:02d}:{mm} {mer}"
            for v in valid_slots:
                if v.upper() == formatted:
                    return v
            return formatted
        for v in valid_slots:
            if v.lower() == raw_slot.strip().lower():
                return v
        return raw_slot.strip()

    # -------------------------------------------------------------------------
    # Natural-Language Chatbot Intent Parser & Executor
    # -------------------------------------------------------------------------
    def try_handle_chat(self, raw_query: str, pivot_query: str = "") -> ChatAppointmentAction:
        combined = f"{raw_query or ''} {pivot_query or ''}".strip()
        low = combined.lower()
        if not low:
            return ChatAppointmentAction(handled=False)

        # 1. Cancel appointment intent: "cancel appointment SSH-204801"
        ref_match = re.search(r"\b(SSH-\d{5,7})\b", combined, re.I)
        if ref_match and any(w in low for w in ("cancel", "delete", "remove", "drop", "रद्द")):
            ref_id = ref_match.group(1).upper()
            cancelled = self.cancel_appointment(ref_id)
            if cancelled:
                ans = (
                    f"Your appointment **{ref_id}** with **{cancelled['doctor_name']}** "
                    f"(Patient: {cancelled['patient_name']}, {cancelled['date']} at {cancelled['slot']}) "
                    f"has been **Cancelled**, and the time slot has been released."
                )
                return ChatAppointmentAction(True, "cancelled", ans, appointment=cancelled)
            return ChatAppointmentAction(
                True, "status", f"No active appointment was found with reference ID **{ref_id}**."
            )

        # 2. Reschedule appointment intent: "reschedule SSH-204802 to 02:30 PM"
        if ref_match and any(w in low for w in ("reschedule", "change time", "move", "shift", "postpone")):
            ref_id = ref_match.group(1).upper()
            new_slot = self._extract_time_slot(combined)
            new_date = self._extract_date(combined)
            updated = self.reschedule_appointment(ref_id, new_date=new_date, new_slot=new_slot)
            if updated:
                ans = (
                    f"Appointment **{ref_id}** for **{updated['patient_name']}** with **{updated['doctor_name']}** "
                    f"has been rescheduled to **{updated['date']} at {updated['slot']}** ({updated['room']})."
                )
                return ChatAppointmentAction(True, "rescheduled", ans, appointment=updated)

        # 3. Lookup specific appointment by reference ID: "check appointment SSH-204801"
        if ref_match and not any(w in low for w in ("book", "schedule", "set up")):
            ref_id = ref_match.group(1).upper()
            matches = self.list_appointments(reference_id=ref_id)
            if matches:
                a = matches[0]
                ans = (
                    f"**Appointment Status ({a['reference_id']})**\n"
                    f"- **Status:** {a['status']}\n"
                    f"- **Patient:** {a['patient_name']} ({a['phone']})\n"
                    f"- **Consultant:** {a['doctor_name']}\n"
                    f"- **Department & Room:** {a['department']} · {a['room']}\n"
                    f"- **Date & Slot:** {a['date']} at {a['slot']}\n"
                    f"- **Visit Reason:** {a['reason']}"
                )
                return ChatAppointmentAction(True, "status", ans, appointment=a, appointments=matches)
            return ChatAppointmentAction(
                True, "status", f"No appointment record found matching reference **{ref_id}**."
            )

        # 4. Book / Set up / Schedule an appointment
        is_booking_intent = any(
            phrase in low
            for phrase in (
                "book appointment",
                "book an appointment",
                "book a consultation",
                "book with doctor",
                "book doctor",
                "schedule appointment",
                "schedule an appointment",
                "set up appointment",
                "set up an appointment",
                "setup appointment",
                "appointment with doctor",
                "appointment with dr",
                "consult doctor",
                "fix appointment",
                "make an appointment",
                "appointment book",
            )
        ) or (
            ("book" in low or "schedule" in low or "appointment" in low)
            and re.search(r"\b(?:doctor|doc|dr\.?)\s*[1-8]\b", low) is not None
            and not any(w in low for w in ("show appointments", "list appointments", "who is", "timings of", "available slots for"))
        )

        if is_booking_intent:
            doc = self.resolve_doctor(combined)
            if not doc:
                docs = self.list_doctors()
                lines = [
                    "Please specify which doctor (`Doctor 1` to `Doctor 8`) you would like to book an appointment with:"
                ]
                for d in docs:
                    lines.append(
                        f"- **{d['doctor_id']}**: {d['specialist_name']} ({d['department']}) — Next Slot: {d['available_slots'][0] if d['available_slots'] else 'Full'} · Fee: Rs. {d['consultation_fee_inr']}"
                    )
                lines.append(
                    "\nExample: *\"Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210\"*"
                )
                return ChatAppointmentAction(True, "doctors_list", "\n".join(lines))

            patient_name = self._extract_patient_name(raw_query) or self._extract_patient_name(pivot_query) or "OPD Portal Patient"
            phone = self._extract_phone(combined) or "+91 9823000000"
            target_date = self._extract_date(combined) or datetime.now().strftime("%Y-%m-%d")
            target_slot = self._extract_time_slot(combined)
            reason = self._extract_reason(raw_query) or f"Consultation with {doc['doctor_id']} ({doc['department']})"

            booked = self.book_appointment(
                doctor_query=doc["doctor_id"],
                patient_name=patient_name,
                phone=phone,
                date=target_date,
                slot=target_slot,
                reason=reason,
                booked_via="AI Care Chatbot",
            )
            note = (
                " *(Requested slot was already occupied; assigned next available slot)*"
                if booked.get("slot_adjusted")
                else ""
            )
            ans = (
                f"**Appointment Confirmed — Reference: {booked['reference_id']}**\n"
                f"- **Consultant:** {booked['doctor_name']}\n"
                f"- **Department & Location:** {booked['department']} · {booked['room']}\n"
                f"- **Patient Name:** {booked['patient_name']} ({booked['phone']})\n"
                f"- **Date & Time Slot:** {booked['date']} at **{booked['slot']}**{note}\n"
                f"- **Consultation Fee:** Rs. {booked['consultation_fee_inr']}\n"
                f"- **Clinical Notes:** {booked['reason']}\n\n"
                f"Please arrive 15 minutes prior to your slot at {booked['room']}. You can view or manage this booking anytime using reference **{booked['reference_id']}**."
            )
            return ChatAppointmentAction(True, "booked", ans, appointment=booked, doctor=doc)

        # 5. List appointments for a specific doctor or all appointments
        if any(
            p in low
            for p in (
                "show appointments",
                "list appointments",
                "booked appointments",
                "current appointments",
                "appointments for doctor",
                "today's appointments",
                "my appointments",
            )
        ):
            doc = self.resolve_doctor(combined)
            appts = self.list_appointments(doctor_id=doc["doctor_id"] if doc else None)
            active = [a for a in appts if a.get("status") != "Cancelled"][:8]
            header = (
                f"**Active Scheduled Appointments for {doc['name']} ({len(active)} shown):**"
                if doc
                else f"**Recent Hospital OPD Appointments ({len(active)} shown):**"
            )
            lines = [header]
            for a in active:
                lines.append(
                    f"- **{a['reference_id']}** · **{a['doctor_id']}** ({a['department']}) · Patient: **{a['patient_name']}** · {a['date']} at **{a['slot']}** ({a['status']})"
                )
            return ChatAppointmentAction(True, "status", "\n".join(lines), appointments=active)

        # 6. Check doctor schedule / available slots / list all doctors
        if any(
            p in low
            for p in (
                "available slots",
                "show doctors",
                "list doctors",
                "all doctors",
                "doctor schedule",
                "opd schedule",
                "who is doctor",
                "doctor 1",
                "doctor 2",
                "doctor 3",
                "doctor 4",
                "doctor 5",
                "doctor 6",
                "doctor 7",
                "doctor 8",
            )
        ):
            doc = self.resolve_doctor(combined) if re.search(r"\b(?:doctor|doc|dr\.?)\s*[1-8]\b", low) else None
            if doc:
                live_docs = {d["doctor_id"]: d for d in self.list_doctors()}
                d = live_docs.get(doc["doctor_id"], doc)
                open_slots = ", ".join(d.get("available_slots", [])[:6]) or "No slots remaining today"
                ans = (
                    f"**{d['name']}**\n"
                    f"- **Department:** {d['department']} ({d['qualification']})\n"
                    f"- **Experience:** {d['experience']}\n"
                    f"- **OPD Room:** {d['room']}\n"
                    f"- **OPD Timings:** {d['opd_days']} · {d['timings']} (Consultation Fee: Rs. {d['consultation_fee_inr']})\n"
                    f"- **Available Open Slots:** {open_slots}\n\n"
                    f"To book immediately, reply: *\"Book appointment with {d['doctor_id']} at {d.get('available_slots', ['10:30 AM'])[0]} for [Your Name]\"*"
                )
                return ChatAppointmentAction(True, "schedule", ans, doctor=d)

            if any(p in low for p in ("show doctors", "list doctors", "all doctors", "doctor schedule", "opd schedule", "available doctors")):
                docs = self.list_doctors()
                lines = ["**Sumitra Hospital Senior Consultants & OPD Schedule (Doctor 1 – Doctor 8):**"]
                for d in docs:
                    next_s = d["available_slots"][0] if d["available_slots"] else "Full"
                    lines.append(
                        f"- **{d['doctor_id']}** — {d['specialist_name']} (*{d['department']}*) · {d['room']} · Fee: Rs. {d['consultation_fee_inr']} · Next Open Slot: **{next_s}**"
                    )
                lines.append("\nYou can book any consultant directly by saying: *\"Book appointment with Doctor 1 at 10:30 AM for [Your Name]\"*.")
                return ChatAppointmentAction(True, "doctors_list", "\n".join(lines))

        return ChatAppointmentAction(handled=False)

    @staticmethod
    def _extract_time_slot(text: str) -> Optional[str]:
        m = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.))\b", text, re.I)
        if m:
            return m.group(1).upper().replace(".", "")
        m2 = re.search(r"\bat\s+(\d{1,2}:\d{2})\b", text, re.I)
        if m2:
            return m2.group(1)
        return None

    @staticmethod
    def _extract_date(text: str) -> Optional[str]:
        low = text.lower()
        now = datetime.now()
        if "day after tomorrow" in low or "parso" in low:
            return (now + timedelta(days=2)).strftime("%Y-%m-%d")
        if "tomorrow" in low or "kal" in low or "mañana" in low or "demain" in low:
            return (now + timedelta(days=1)).strftime("%Y-%m-%d")
        if "today" in low or "aaj" in low or "hoy" in low:
            return now.strftime("%Y-%m-%d")
        m = re.search(r"\b(202\d-\d{2}-\d{2})\b", text)
        if m:
            return m.group(1)
        return None

    @staticmethod
    def _extract_phone(text: str) -> Optional[str]:
        m = re.search(r"(\+?\d{1,3}[-\s]?)?\b([6-9]\d{9})\b", text)
        if m:
            return f"+91 {m.group(2)}"
        return None

    @staticmethod
    def _extract_patient_name(text: str) -> Optional[str]:
        if not text:
            return None
        patterns = [
            r"\b(?:patient\s+name\s+is|my\s+name\s+is|name\s*[:=-]|patient\s*[:=-])\s*([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,2})",
            r"\bfor\s+(?:patient\s+)?([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,2})",
        ]
        stop_words = {
            "doctor", "doc", "dr", "tomorrow", "today", "chest", "heart", "diabetes",
            "knee", "general", "opd", "consultation", "checkup", "pain", "fever", "skin",
            "neuro", "cardiology", "morning", "evening", "afternoon",
        }
        for pat in patterns:
            for m in re.finditer(pat, text):
                cand = m.group(1).strip()
                tokens = cand.lower().split()
                if tokens and not any(t in stop_words for t in tokens):
                    return cand
        return None

    @staticmethod
    def _extract_reason(text: str) -> Optional[str]:
        m = re.search(r"\b(?:reason|symptoms?|regarding|for\s+checkup\s+of)\s*[:=-]?\s*([a-zA-Z0-9 ,.-]{4,60})", text, re.I)
        if m:
            return m.group(1).strip()
        return None


hospital_service = HospitalAppointmentService()
