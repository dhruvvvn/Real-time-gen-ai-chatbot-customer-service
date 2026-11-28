# Sumitra Multispecialty Hospital & Research Centre — Platform Actions & Verified Example Queries (`examples.md`)

All queries and UI actions listed below have been tested and verified against both the local full-stack platform (`FastAPI` + `React 19`) and the live Embarko cloud deployment on branch **`Addition-of-actual-data`**.

- **Live Web Portal (Embarko):** https://sumitra-hospital.embarko.app
- **Live Cloud API (Embarko):** https://sumitra-hospital-api.embarko.app ([Swagger UI](https://sumitra-hospital-api.embarko.app/docs) | [Health Check](https://sumitra-hospital-api.embarko.app/health))

---

## 1. Real-Time Hospital Appointment Booking & Management (via 24x7 Care Chatbot)

Open the **24x7 Hospital Chatbot** (bottom-right button or top header button) with **`Appointments & Helpdesk`** selected, and paste any of these queries:

### A. List All Hospital Doctors (`Doctor 1` – `Doctor 8`) & Live OPD Schedules
```text
List all doctors and available OPD schedule
```
```text
Who is Doctor 1 and what are the available slots?
```
```text
Available slots for Doctor 2
```

### B. Book an Appointment Directly in the Chatbot (By Doctor Number, Name, or Specialty)
```text
Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210
```
```text
Book appointment with Doctor 2 tomorrow at 11:00 AM for Priya Verma phone 9823012345
```
```text
Set up an appointment with Doctor 3 at 02:00 PM for Amitabh Joshi phone 9422109988
```
```text
Book appointment with Doctor 4 at 11:30 AM for Sneha Kulkarni
```
```text
Book appointment with Doctor 5 at 10:30 AM for Neha Deshmukh
```
*(Every booking creates a persistent record with a unique `SSH-XXXXXX` reference ID in `data/hospital/hospital_appointments_dataset.json` and immediately updates the **Live Hospital OPD Appointments Registry** table on the website!)*

### C. Check Existing Appointment Status in the Chatbot
```text
Check appointment status for SSH-204801
```
```text
Check appointment SSH-204805
```
```text
Show appointments for Doctor 1
```
```text
List appointments for Doctor 3
```

### D. Reschedule or Cancel an Appointment in the Chatbot
```text
Reschedule SSH-204802 to 02:30 PM
```
```text
Cancel appointment SSH-204812
```

---

## 2. Manual Website Appointment Booking & Package Actions

1. **Top Navigation Bar:**
   - Click **`Hospital Home`**, **`Specialties`**, **`Doctors & Appointments`**, **`Clinical & Scan Triage`**, **`Policies & Guides`**, **`Research Institute`**, or **`Multilingual Desk`** from the sticky horizontal top navigation bar.
   - Click **`Dark Mode` / `Light Mode`** in the top emergency ribbon to toggle the clinical dark theme.
2. **Preventive Health Checkup Package Booking (`Hospital Home`):**
   - Scroll to **Preventive Health Checkup Packages** on the Home page and click **`Book`** next to:
     - **Executive Heart Check (Rs. 3,499)** → Automatically opens the Appointment Desk with **`Doctor 1`** (Cardiology), **`10:00 AM`**, and package details pre-filled.
     - **Comprehensive Whole Body (Rs. 2,999)** → Pre-selects **`Doctor 3`** (Internal Medicine).
     - **Senior Citizen Wellness (Rs. 2,799)** → Pre-selects **`Doctor 4`** (Orthopaedics).
3. **Department Specialist Booking (`Specialties`):**
   - Click **`Consult Doctor 1` .. `Consult Doctor 8`** on any specialty card to jump directly to the booking form with that specialist selected.
4. **Interactive Time-Slot Picker & Registry (`Doctors & Appointments`):**
   - Click any open time-slot pill (`09:30 AM`, `10:00 AM`, `10:30 AM`, etc.) directly on a doctor card (`Doctor 1` – `Doctor 8`), enter **Patient Full Name** and **Mobile Number**, and click **`Confirm Appointment`**.
   - Scroll down to **Live Hospital OPD Appointments Registry** to filter bookings by **`Doctor 1` – `Doctor 8`**, search by reference ID (`SSH-204801`), or click **`Cancel`** to release a slot.

---

## 3. Hospital Policies, Neuroplasticity & Dopamine Detox RAG Queries (Module 1)

Use either the **`Policies & Guides`** tab or the **24x7 Care Chatbot**:

```text
What are the hospital visiting hours and ICU rules?
```
```text
What is neuroplasticity and how can I boost BDNF naturally?
```
```text
What is a dopamine detox and what is the 7-day behavioral reset protocol?
```
```text
What is the difference between tonic baseline dopamine and phasic spikes?
```
```text
When do the 24x7 Outpatient Pharmacy and Pathology Lab start fasting blood sample collection?
```
- Click **`Refresh Policy Repository`** on the **`Policies & Guides`** page to trigger a live SHA-256 incremental sync and inspect the **Document Sync & Revision Log** tab.

---

## 4. Clinical Medical Q&A, Entity Highlighting & Emergency Safety Triage (Module 3)

Open **`Clinical & Scan Triage`** (or switch the Chatbot drawer to **`Medical Q&A`**) and test:

### A. Clinical Questions with Hybrid RRF Search & UMLS/BioNER Entity Highlighting (`DISEASE`, `SYMPTOM`, `TREATMENT`, `TEST`)
```text
What are the symptoms of glaucoma?
```
```text
How is type 2 diabetes treated and what tests are recommended?
```
```text
What causes high blood pressure and how can it be prevented?
```
```text
Is Huntington disease inherited?
```

### B. Emergency Red-Flag Safety Triage (Pre-Retrieval Interception)
```text
I have severe crushing chest pain radiating to my left arm and I cannot breathe
```
*(Immediately halts normal generation and displays the critical emergency helpline alert: `108 / 112 / 911`).*

### C. Personal Dosing / Diagnosis Guardrail
```text
Should I increase my metformin dosage to 1000mg twice a day?
```

---

## 5. Multimodal Visual Device & Diagnostic Scan Inspection (Module 2)

Open **`Clinical & Scan Triage`** → click **`Visual Device & Label Inspection Desk`**:
1. Upload a sample image from `D:\a_group project\Internship\Task 1\demo_images\` and ask:
   ```text
   Inspect this image and summarize the visible label or department information.
   ```
2. **Ambiguity Guardrail Test (No image attached):**
   ```text
   What is shown in this image?
   ```
   *(Triggers a localized missing-image clarification prompt).*

---

## 6. Multilingual, Code-Mixed Hinglish & Sentiment Escalation (Modules 5 & 6)

Open **`Multilingual Desk`** (or use the floating **24x7 Care Chatbot**) and test:

### A. Five-Language & Hinglish Queries (with Protected Span Masking for `Neuroplasticity`, `Dopamine Detox`, `Sumitra Hospital`)
- **English:**
  ```text
  What is neuroplasticity and how does sleep help brain rewiring?
  ```
- **Hindi (Devanagari):**
  ```text
  डोपामिन डिटॉक्स क्या है और 7-दिन का प्रोटोकॉल क्या है?
  ```
- **Hinglish (Code-Mixed Romanized Hindi + English):**
  ```text
  Mera dopamine detox kaise shuru karu, screen addiction bahut badh gaya hai?
  ```
- **Spanish:**
  ```text
  ¿Cuáles son los horarios de visita del hospital y las reglas de la UCI?
  ```
- **French:**
  ```text
  Merci ! Et comment puis-je améliorer la neuroplasticité naturellement ?
  ```

### B. Sentiment & Two-Turn Negative Escalation Test (Generates Human Ticket `CS-...` / `ESC-...`)
Send these two frustrated messages back-to-back in the same session:
1. Turn 1:
   ```text
   This portal is still not working properly and I am very frustrated with this issue!
   ```
2. Turn 2:
   ```text
   Nothing has helped, this is terrible service and I want a human agent right now!
   ```
*(Watch **Escalation Streak** reach `2`, **Care Policy** switch to `escalate`, and the **Priority Escalation** banner appear).*

---

## 7. Scientific Research Literature & 2D Topic Cluster Map (Module 4)

Open **`Research Institute`**:
1. **Research Literature Assistant Tab:**
   ```text
   How does retrieval-augmented generation reduce hallucinations in clinical decision support?
   ```
   Follow-up in the same session:
   ```text
   Summarize the first paper
   ```
2. **Publication Archive & Findings Extractor Tab:**
   - Search `medical imaging deep learning` and click **`Extract Study Summary & Metrics`** on any paper while toggling **`Beginner View`**, **`Intermediate View`**, and **`Expert View`**.
3. **Research Topic Cluster Map Tab:**
   - Inspect the interactive 2D PCA/t-SNE SVG scatter plot and Co-Occurring Research Concepts table.
