import sqlite3
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates 
from pydantic import BaseModel
import os
import bcrypt
from starlette.middleware.sessions import SessionMiddleware
from datetime import datetime, timezone
import re



#==============
# Blueprints 
#==============

# Blueprint for an appointment request
class OwnerAppointmentCreate(BaseModel):
    client_name: str
    client_phone: str
    appointment_date: str

class ClientAppointmentCreate(BaseModel):
    owner_id: int
    client_name: str
    client_phone: str
    appointment_date: str



# Blueprint for a cancel request
class OwnerCancelBooking(BaseModel):
    appointment_id: int

class ClientCancelBooking(BaseModel):
    appointment_id: int
    client_phone: str 


#============
#============
app = FastAPI()
SECRET_KEY = os.getenv("SECRET_KEY", "local-dev-secret-key-production")
IS_PRODUCTION = os.getenv("ENVIRONMENT", "development") == "production"

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="strict",
    https_only=IS_PRODUCTION
)

templates = Jinja2Templates(directory="templates")

DB_FILE = "accounts-and-bookings.db"

#==================
# Helper functions
#==================
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS owners (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        business_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        token_version INTEGER NOT NULL DEFAULT 1
        ) 
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER NOT NULL,
        client_name TEXT NOT NULL,
        client_phone TEXT NOT NULL,
        appointment_date TEXT NOT NULL,
        notified BOOLEAN DEFAULT 0,
        FOREIGN KEY (owner_id) REFERENCES owners(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logged_logins(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER,
        email TEXT NOT NULL,
        status TEXT NOT NULL,
        timestamp TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def get_owner_schedule(owner_id: int, date: str):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, client_name, client_phone, appointment_date FROM appointments " \
        "WHERE owner_id = ? AND appointment_date LIKE ?" \
        "ORDER BY appointment_date ASC", (owner_id, f"{date}%",)
    )
    owner_schedule = cursor.fetchall()
    conn.close()
    return owner_schedule


def get_booked_hours_by_date(owner_id: int, date: str):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT appointment_date FROM appointments WHERE owner_id = ? AND appointment_date LIKE ?",
        (owner_id, f"{date}%",))
    booked_rows = cursor.fetchall()
    conn.close()
    taken_hours = []
    for row in booked_rows:
        date_string = row[0]
        date_date, date_time = date_string.split(" ")
        taken_hours.append(date_time)

    return taken_hours


def save_appointment(owner_id: int, client_name: str, client_phone: str, appointment_date: str):
    date_date, date_time = appointment_date.split(" ")
    booked_hours = get_booked_hours_by_date(owner_id, date_date)
    if date_time in booked_hours:
        raise HTTPException(status_code = 400, detail= "This time slot is already booked.")

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Verify owner exists
    cursor.execute(
        "SELECT id FROM owners WHERE id = ?",
        (owner_id,)
    )
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code = 404, detail = "Business owner not found.")

    cursor.execute(
        "INSERT INTO appointments (owner_id, client_name, client_phone, appointment_date) VALUES (?, ?, ?, ?)",
        (owner_id, client_name, client_phone, appointment_date)
    )
    appointment_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return appointment_id



def get_bookings_by_id(user_id: int):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM appointments WHERE id = ?", (user_id,)
    )
    found = cursor.fetchone()
    conn.commit()
    conn.close()

    return found


def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"



def log_login_attempt(owner_id: int | None, email: str, status: str):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    masked = mask_email(email)
    utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cursor.execute(
        "INSERT INTO logged_logins (owner_id, email, status, timestamp) VALUES (?,?,?,?)",
        (owner_id, masked, status, utc_now)
    )
    conn.commit()
    conn.close()


def get_current_owner(request: Request):
    owner_id = request.session.get("owner_id")
    session_version = request.session.get("token_version")

    if not owner_id or session_version is None:
        return None

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, business_name, token_version FROM owners Where id = ?",
        (owner_id,)
    )
    owner = cursor.fetchone()
    conn.close()

    # Rejects if account was deleted or token_version incremented 
    if not owner or owner[2] != session_version:
        request.session.clear()
        return None
    
    return {"id": owner[0], "business_name": owner[1]}



def valid_password_requirements(password: str) -> bool:
    if len(password) < 6:
        return False;
    has_upper = bool(re.search(r"[A-Z]", password))
    has_digit = bool(re.search(r"\d", password))
    has_symbol = bool(re.search(r"[!#*.@$%^&+=_-]", password))
    return has_upper and has_digit and has_symbol



#================
#================

init_db()


#=============
# Web routes 
#=============

@app.get("/", response_class = HTMLResponse)
def read_owner_dashboard(request: Request):
    owner = get_current_owner(request)
    if not owner:
        return RedirectResponse(url = "/login", status_code = 303)
    
    owner_id = owner["id"]
    return templates.TemplateResponse(
        request = request,
        name = "owner-dashboard.html",
        context = {
            "request": request,
            "business_name": request.session.get("business_name"),
            "owner_id": owner_id
        }
    )


@app.get("/owner/dashboard")
def owner_schedule_for_the_day(request: Request, date: str):
    owner = get_current_owner(request)
    if not owner:
        raise HTTPException(status_code = 401, detail = "Attempt failed, please login.")

    owner_id = owner["id"]
    owner_schedule_today = get_owner_schedule(owner_id, date)
    if owner_schedule_today is None:
        raise HTTPException(status_code=400, detail="No bookings found for the day")

    return {"date": date, "schedule": owner_schedule_today}




@app.get("/login", response_class = HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name = "login.html", context = {"request": request})



@app.get("/available-slots")
def get_slots(owner_id: int, date: str):
    # The master list of possible 2-hr slots for the owner
    possible_slots = ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00", "20:00"]
    booked_hours = get_booked_hours_by_date(owner_id, date)
    free_slots = []
    for slot in possible_slots:
        if slot not in booked_hours:
            free_slots.append(slot)

    return {"owner_id": owner_id, "date": date, "available_slots": free_slots}


@app.get("/logout")
def logout_owner(request: Request):
    request.session.clear()
    return RedirectResponse(url = "/login", status_code = 303)

@app.post("/register")
def register_owner(
    request: Request,
    business_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...)
):
    clean_lowercase_email = email.lower().strip() #prevents duplicate emails with different capitalization
    uppercase_business_name = " ".join(business_name.strip().split()).title()

    if not valid_password_requirements(password):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "request": request,
                "error": "Password requirements not met."
            }
        )
    hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO owners (business_name, email, password_hash) Values (?, ?, ?)",
            (uppercase_business_name, clean_lowercase_email, hashed_pw)
        )
        conn.commit()
        owner_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        return templates.TemplateResponse(
            request = request,
            name = "login.html",
            context = {"request": request, "error": "Unnable to create an account or use a different email." }
        )
    conn.close()

    log_login_attempt(owner_id, clean_lowercase_email, "REGISTERED_AND_LOGGED_IN")
    request.session["owner_id"] = owner_id
    request.session["business_name"] = uppercase_business_name
    request.session["token_version"] = 1
    return RedirectResponse(url="/", status_code = 303)



@app.get("/book/{owner_id}", response_class = HTMLResponse)
def client_booking_page(request: Request, owner_id: int):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, business_name FROM owners WHERE id = ?", (owner_id,)
    )
    owner = cursor.fetchone()
    conn.close()

    if not owner: 
        raise HTTPException(status_code = 404, detail = "Business not found.")

    return templates.TemplateResponse(
        request = request,
        name = "book.html",
        context = {
            "request": request,
            "owner_id": owner[0],
            "business_name": owner[1]
        }
    )

@app.post("/login")
def login_owner(
    request: Request,
    email: str = Form(...),
    password: str = Form(...)
):
    clean_lowercase_email = email.lower().strip()
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, business_name, password_hash, token_version FROM owners WHERE email = ?", (clean_lowercase_email,)
    )
    owner = cursor.fetchone()
    conn.close()

    if not owner or not bcrypt.checkpw(password.encode("utf-8"), owner[2].encode("utf-8")):
        log_login_attempt(owner[0] if owner else None, clean_lowercase_email, "FAILED")
        return templates.TemplateResponse(
            request = request,
            name = "login.html",
            context = {"request": request, "error": "Invalid email or password."}
        )

    log_login_attempt(owner[0], clean_lowercase_email, "SUCCESS")
    request.session["owner_id"] = owner[0]
    request.session["business_name"] = owner[1]
    request.session["token_version"] = owner[3]
    return RedirectResponse(url = "/", status_code = 303)




@app.post("/owner/book")
def owner_books_appointment(request: Request, appointment: OwnerAppointmentCreate):
    owner = get_current_owner(request)
    if not owner:
        raise HTTPException(status_code=401, detail = "Attempt failed. Please login.")

    confirmation_id = save_appointment(
        owner["id"],
        appointment.client_name,
        appointment.client_phone,
        appointment.appointment_date
    )
    return {
        "status": "success", 
        "appointment_id": confirmation_id,
        "message": f"Appointment booked for {appointment.client_name}\nConfirmation Number: {confirmation_id}"
        }



@app.post("/owner/cancel-appointment")
def owner_cancel_appointment(request: Request, booking_to_cancel: OwnerCancelBooking):
    owner = get_current_owner(request)
    if not owner:
        raise HTTPException(status_code = 401, detail="Appointment not found or unauthorized.")

    owner_id = owner["id"]
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM appointments WHERE id = ? AND owner_id = ?", 
        (booking_to_cancel.appointment_id, owner_id)
    )
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()

    if deleted_count == 0:
        raise HTTPException(status_code = 404, detail= "")
    return {"status": "success", "message": "Cancellation complete"}


@app.post("/client/book")
def client_books_appointment(appointment: ClientAppointmentCreate):
    confirmation_id = save_appointment(
        appointment.owner_id, 
        appointment.client_name, 
        appointment.client_phone, 
        appointment.appointment_date
    )
    return {"status": "success",
            "appointment_id": confirmation_id, 
            "message": f"Appointment booked for {appointment.client_name}!\nCOMFIRMATION NUMBER: {confirmation_id} \n **save this number to manage appointment**"
        }


@app.post("/client/cancel")
def client_cancels_appointment(cancel_data: ClientCancelBooking):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Verify both appointment ID and clients phone number 
    cursor.execute(
        "DELETE FROM appointments WHERE id = ? AND client_phone = ?",
        (cancel_data.appointment_id, cancel_data.client_phone.strip())
    )
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()

    if deleted_count == 0:
        raise HTTPException(status_code = 404, detail = "No bookings found under the phone number provided.")

    return{"status": "success", "message": "Your appointment has been successfully canceled."}
