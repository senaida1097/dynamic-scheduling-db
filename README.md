# Multi-User Appointment Scheduling & Notification System
A full-stack appointment scheduling system built with **FastAPI**, **SQLite**, **Jinja2**, and a background reminder worker. With a secured architecture featuring salted **bcrypt** password hashing, stateless signed session cookies with token_version revocation, strict user isolation, and masked audit logging.

## Security & Identity Architecture 
* **Multi-User Isolation:**
  Every schedule query, slot availability lookup, administrative booking, and cancellation is strictly scoped to the authenticated business owner's verified session, preventing Insecure Object Reference across users calendars.
* **Credential Security:**
  Passwords are salted and hashed with **bcrypt** before validated server-side via regex complexity rules, and verified using generic error responses on login to prevent account enumeration.
* **Hardened Stateless Session & Instant Revocation:**
  Uses **itsdangerous** signed cookies configured with HttpOnly, same-site=lax, and environment secure flags to defend against cookie theft. Includes a database-backed token_version counter to invalidate active cookies across all devices immediately.
* **Security Audit Trail:**
  Records registration, login success, and failed authentication events in UTC using email masking to support incident visibility while minimizing sensitive data exposure.
* **Injection & Mitigation:**
  Enforces parameterized SQLite queries across all API routes and background worker jobs.
* **Secret Management:**
  Reads cryptographic keys and deployment modes from environment variables rather than hardcoded credentials.

**Core Features**
* Business Owner Portal (/login, /): Self-service business registration, authentication, global session revocation (/logout-all), and an interactive daily schedule grid to book appointments or cancel existing slots.
* Shareable Client Booking Portal (/book/{owner_id}): Public booking interface for customers with real-time 2hr slot availability (/available-slots), unique appointment confirmation numbers, and phone verification self-service cancellation (/client/cancel).
* Reminder Worker (worker.py): Background polling service that joins appointments and owners every 60 seconds to trigger business-specific SMS reminders 20 minutes prior to their scheduled appointments.
* WCAG 2.1 AA Compliant UI: Semantic HTML landmarks, explicit form label associations, aria-live status regions, keyboard :focus-visible indicators, and greater than or equal to 4.5:1 color contrast ratios.


## Tech Stack
* **Backend:** Python, FastAPI, Starlette (SessionMiddleware), Uvicorn, Pydantic
* **Security & Auth:** bcrypt, itsdangerous, Python re & secrets
* **Database:** SQLite3
* **Frontend:** HTML5, CSS3,Vanilla Javascript, Jinja2 Templates



## Local Setup & Initialization 

### 1. Clone Repository
```bash
git clone https://github.com
cd dynamic-scheduling-db
```
### 2. Create & Activate a Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Start the Web Server
```bash
uvicorn main:app --reload
```
In a separate terminal tab (with vent activated) start the reminder worker:
```bash
python3 worker.py
```

## 4. Access the Application
* **Owner Dashboard/Registration:** `http://127.0.0.1:8000/login`
*  **Owner Dashboard:** `http://127.0.0.1:8000`
*  **Client Booking Page:** `http://127.0.0.1:8000/book`
* **Interactive API Docs (Swagger UI):** `http://127.0.0.1:8000/docs`
