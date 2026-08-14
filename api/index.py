from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List

app = FastAPI()

# Enable CORS for frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-Memory Storage (for demo/prototype purposes)
users_db = []
donations_db = []
suggestions_db = []

# Data Models
class UserRegister(BaseModel):
    full_name: str
    email: str
    phone: str
    password: str
    role: str

class UserLogin(BaseModel):
    email: str
    password: str

class DonationCreate(BaseModel):
    donor_name: str
    donor_email: str
    donor_phone: Optional[str] = ""
    food_name: str
    quantity: str
    location: str
    pickup_time: str
    notes: Optional[str] = ""

class StatusUpdate(BaseModel):
    donation_id: int
    role: str
    receiver_email: Optional[str] = None
    receiver_phone: Optional[str] = None

class SuggestionCreate(BaseModel):
    email: str
    message: str


# API Routes

@app.get("/api")
def root():
    return {"status": "ok", "message": "PassThePlate API is running!"}

@app.post("/api/register")
def register(user: UserRegister):
    for u in users_db:
        if u["email"] == user.email:
            raise HTTPException(status_code=400, detail="Email already registered!")
    
    user_dict = user.dict()
    users_db.append(user_dict)
    return {"message": "User registered successfully!", "user": user_dict}

@app.post("/api/login")
def login(user: UserLogin):
    for u in users_db:
        if u["email"] == user.email and u["password"] == user.password:
            return {"message": "Login successful!", "user": u}
    raise HTTPException(status_code=401, detail="Invalid email or password.")

@app.get("/api/donations")
def get_donations():
    return donations_db

@app.post("/api/donations")
def create_donation(donation: DonationCreate):
    donation_dict = donation.dict()
    donation_dict["id"] = len(donations_db) + 1
    donation_dict["status"] = "Active"
    donations_db.append(donation_dict)
    return {"message": "Donation created successfully!", "donation": donation_dict}

@app.post("/api/status-update")
def update_status(status: StatusUpdate):
    for d in donations_db:
        if d["id"] == status.donation_id:
            d["status"] = f"Updated by {status.role}"
            return {"message": f"Notification sent to {status.role} successfully!"}
    raise HTTPException(status_code=404, detail="Donation not found.")

@app.post("/api/suggestions")
def add_suggestion(sug: SuggestionCreate):
    suggestions_db.append(sug.dict())
    return {"message": "Thank you! Your suggestion has been received."}