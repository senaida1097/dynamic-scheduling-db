import sqlite3
import time
from datetime import  datetime, timedelta

DB_FILE = "accounts-and-bookings.db"

print("Watchman Worker is alive and tracking the clock...")

# Every 60 seconds checks our database to calculate and check 
# every client whos appointment is 20 minutes from current time to notify/remind about appmnt
while True:
    # Target time (Current time + 20 min)
    target_time = (datetime.now() + timedelta(minutes = 20)).strftime("%Y-%m-%d %H:%M")
    # Open database file
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT appointments.id, appointments.client_name, appointments.client_phone, appointments.appointment_date, owners.business_name " 
        "FROM appointments " 
        "JOIN owners ON appointments.owner_id = owners.id "
        "WHERE appointments.appointment_date = ? AND appointments.notified = 0", (target_time,)
    )
    matching_appointments = cursor.fetchall()

    for appt in matching_appointments:
        appt_id, name, phone, appt_date, business_name = appt
        # Simulation for sending the text message over through an API
        print(
            f"[REMINDER SENT] Texting {name} at {phone}: 'Your appointment with {business_name} is in 20 min at : ({appt_date})!")
        # Update notified value
        cursor.execute(
            "UPDATE appointments SET notified = 1 WHERE id = ?", (appt_id,)
        )
    conn.commit()
    conn.close()

    time.sleep(60)
