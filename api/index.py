import os
import sys
import datetime
import smtplib
import requests
from email.mime.text import MIMEText
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

# --------------------------------------------------
# CONFIGURATION & CONSTANTS
# --------------------------------------------------
# SMTP Settings (Configure with your credentials)
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "your_email@gmail.com")
SENDER_PASSWORD = os.getenv("SENDER_PASSWORD", "your_app_password")

# Fast2SMS API Configuration (For Indian SMS delivery)
FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "YOUR_FAST2SMS_API_KEY_HERE")

# Log File Path (Configured for Vercel temporary storage)
LOG_FILE_PATH = os.path.join("/tmp", "user_activity.log")

# --------------------------------------------------
# DATABASE SETUP
# --------------------------------------------------
# Database SQLite path set to Vercel's writable /tmp directory
SQLALCHEMY_DATABASE_URL = "sqlite:////tmp/foodbridge.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    phone = Column(String, nullable=True)
    role = Column(String, default="donor")  # donor or receiver
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Donation(Base):
    __tablename__ = "donations"
    id = Column(Integer, primary_key=True, index=True)
    donor_name = Column(String, nullable=False)
    donor_email = Column(String, nullable=False)
    donor_phone = Column(String, nullable=True)
    receiver_email = Column(String, nullable=True)
    receiver_phone = Column(String, nullable=True)
    food_name = Column(String, nullable=False)
    quantity = Column(String, nullable=False)
    location = Column(String, nullable=False)
    pickup_time = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    status = Column(String, default="Available")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Suggestion(Base):
    __tablename__ = "suggestions"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    user_email = Column(String, nullable=True)
    action = Column(String, nullable=False)
    details = Column(Text, nullable=True)

Base.metadata.create_all(bind=engine)

# --------------------------------------------------
# HELPER UTILITIES: LOGGING & NOTIFICATIONS
# --------------------------------------------------
def write_log(db: Session, action: str, user_email: Optional[str] = "Anonymous", details: Optional[str] = ""):
    timestamp_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp_str}] USER: {user_email} | ACTION: {action} | DETAILS: {details}\n"
    
    # 1. Write to human-readable text log file
    try:
        with open(LOG_FILE_PATH, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"Error writing to log file: {e}")

    # 2. Store in Database
    try:
        db_log = AuditLog(user_email=user_email, action=action, details=details)
        db.add(db_log)
        db.commit()
    except Exception as e:
        print(f"Error writing to log table: {e}")

def send_email_notification(recipient_email: str, subject: str, message_body: str):
    if SENDER_EMAIL == "your_email@gmail.com":
        print(f"[MOCK EMAIL] To: {recipient_email} | Subject: {subject} | Body: {message_body}")
        return
    try:
        msg = MIMEText(message_body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = recipient_email

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        print(f"[EMAIL SENT] Successfully sent to {recipient_email}")
    except Exception as e:
        print(f"[EMAIL ERROR] Failed to send email to {recipient_email}: {e}")

def send_sms_notification(phone_number: str, message: str):
    if not phone_number or FAST2SMS_API_KEY == "YOUR_FAST2SMS_API_KEY_HERE":
        print(f"[MOCK SMS] To: {phone_number} | Message: {message}")
        return
    try:
        url = "https://www.fast2sms.com/dev/bulkV2"
        payload = f"message={message}&language=english&route=q&numbers={phone_number}"
        headers = {
            'authorization': FAST2SMS_API_KEY,
            'Content-Type': "application/x-www-form-urlencoded",
            'Cache-Control': "no-cache"
        }
        response = requests.post(url, data=payload, headers=headers)
        print(f"[SMS RESPONSE] {response.text}")
    except Exception as e:
        print(f"[SMS ERROR] Failed to send SMS: {e}")

# --------------------------------------------------
# FASTAPI APP INITIATION
# --------------------------------------------------
app = FastAPI(title="FoodBridge API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --------------------------------------------------
# SCHEMAS
# --------------------------------------------------
class UserRegisterSchema(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    phone: str
    role: Optional[str] = "donor"

class UserLoginSchema(BaseModel):
    email: EmailStr
    password: str

class DonationCreateSchema(BaseModel):
    donor_name: str
    donor_email: EmailStr
    donor_phone: Optional[str] = None
    food_name: str
    quantity: str
    location: str
    pickup_time: str
    notes: Optional[str] = None

class RadarStatusUpdateSchema(BaseModel):
    donation_id: int
    role: str # "sender" or "receiver"
    receiver_email: Optional[EmailStr] = None
    receiver_phone: Optional[str] = None

class SuggestionSchema(BaseModel):
    email: EmailStr
    message: str

# --------------------------------------------------
# ENDPOINTS
# --------------------------------------------------

@app.get("/")
def root():
    return {"message": "FoodBridge API Engine v2.0 Active"}

@app.post("/api/auth/register")
def register_user(payload: UserRegisterSchema, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Account with this email already exists.")
    
    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password, # Plaintext for simplicity; hash with bcrypt in production
        phone=payload.phone,
        role=payload.role
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    write_log(db, "REGISTER", user.email, f"User created with role {user.role}")
    
    # Notify User
    send_email_notification(user.email, "Welcome to FoodBridge!", f"Hi {user.full_name},\nYour account has been created successfully!")
    send_sms_notification(user.phone, f"Welcome to FoodBridge {user.full_name}! Your account is now active.")

    return {"message": "Registration successful!", "user": {"id": user.id, "email": user.email, "full_name": user.full_name}}

@app.post("/api/auth/login")
def login_user(payload: UserLoginSchema, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email, User.password == payload.password).first()
    if not user:
        write_log(db, "FAILED_LOGIN", payload.email, "Invalid email or password")
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    
    write_log(db, "LOGIN", user.email, "User logged in successfully")
    return {
        "message": "Login successful",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role
        }
    }

@app.get("/api/donations")
def get_donations(db: Session = Depends(get_db)):
    return db.query(Donation).order_by(Donation.created_at.desc()).all()

@app.post("/api/donations")
def create_donation(payload: DonationCreateSchema, db: Session = Depends(get_db)):
    donation = Donation(
        donor_name=payload.donor_name,
        donor_email=payload.donor_email,
        donor_phone=payload.donor_phone,
        food_name=payload.food_name,
        quantity=payload.quantity,
        location=payload.location,
        pickup_time=payload.pickup_time,
        notes=payload.notes
    )
    db.add(donation)
    db.commit()
    db.refresh(donation)

    write_log(db, "DONATION_CREATED", payload.donor_email, f"Food: {payload.food_name}, Qty: {payload.quantity}, Location: {payload.location}")

    # Notify Donor
    msg_body = f"Hello {payload.donor_name},\nYour donation of '{payload.food_name}' ({payload.quantity}) has been broadcasted on FoodBridge!"
    send_email_notification(payload.donor_email, "Donation Broadcasted - FoodBridge", msg_body)
    if payload.donor_phone:
        send_sms_notification(payload.donor_phone, f"FoodBridge: Your donation '{payload.food_name}' is live on our radar!")

    return {"message": "Donation broadcasted successfully!", "donation_id": donation.id}

@app.post("/api/status-update")
def status_update(payload: RadarStatusUpdateSchema, db: Session = Depends(get_db)):
    donation = db.query(Donation).filter(Donation.id == payload.donation_id).first()
    if not donation:
        raise HTTPException(status_code=404, detail="Donation record not found")

    if payload.role == "sender":
        donation.status = "Ready for Handover"
        db.commit()
        write_log(db, "STATUS_UPDATE", donation.donor_email, f"Sender marked donation #{donation.id} ready.")
        
        # Notify Both Parties
        send_email_notification(donation.donor_email, "Status Update: Food Ready", f"Donation '{donation.food_name}' is packed and ready for handover.")
        if donation.receiver_email:
            send_email_notification(donation.receiver_email, "Food Ready for Pick Up", f"The donor is ready for pickup of '{donation.food_name}' at {donation.location}.")
            if donation.receiver_phone:
                send_sms_notification(donation.receiver_phone, f"FoodBridge Alert: Food '{donation.food_name}' is ready at {donation.location}!")

    else:
        donation.status = "En Route"
        if payload.receiver_email:
            donation.receiver_email = payload.receiver_email
        if payload.receiver_phone:
            donation.receiver_phone = payload.receiver_phone
        db.commit()

        write_log(db, "STATUS_UPDATE", payload.receiver_email or "Receiver", f"Receiver en route for donation #{donation.id}")
        
        # Notify Donor that receiver/volunteer is landing
        send_email_notification(donation.donor_email, "Volunteer En Route!", f"A volunteer is en route to collect your donation '{donation.food_name}'.")
        if donation.donor_phone:
            send_sms_notification(donation.donor_phone, f"FoodBridge: A volunteer is en route for '{donation.food_name}'.")

    return {"message": f"Status updated to '{donation.status}' and notifications sent."}

@app.post("/api/suggestions")
def post_suggestion(payload: SuggestionSchema, db: Session = Depends(get_db)):
    sug = Suggestion(email=payload.email, message=payload.message)
    db.add(sug)
    db.commit()
    
    write_log(db, "SUGGESTION_RECEIVED", payload.email, f"Feedback: {payload.message}")
    send_email_notification(payload.email, "Thank you for your feedback!", "We have received your suggestion for FoodBridge.")

    return {"message": "Thank you! Your suggestion has been saved."}

@app.get("/api/logs")
def get_logs(db: Session = Depends(get_db)):
    # Reading readable text file
    if os.path.exists(LOG_FILE_PATH):
        with open(LOG_FILE_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
        return {"file_logs": lines[-100:]} # Return last 100 entries
    return {"file_logs": []}