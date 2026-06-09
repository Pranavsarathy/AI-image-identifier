from fastapi import FastAPI, UploadFile, File, Request, Depends, HTTPException, Form
from fastapi.responses import Response, RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuth
from sqlalchemy.orm import Session
import cv2
import numpy as np
import os
import random
import string
from dotenv import load_dotenv

from database import SessionLocal, engine, Base, User

# Load environment variables
load_dotenv()

# Setup database
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI(title="Image Comparison API with Auth")

# Add Session Middleware for OAuth
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "super-secret-key-change-me"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- OAUTH SETUP ---
oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv("GOOGLE_CLIENT_ID", "YOUR_GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET", "YOUR_GOOGLE_CLIENT_SECRET"),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)

# --- AUTH ENDPOINTS ---
@app.get("/auth/status")
async def auth_status(request: Request):
    user = request.session.get("user")
    if user:
        return {"authenticated": True, "user": user}
    return {"authenticated": False}

@app.get("/login/google")
async def login_google(request: Request):
    # Since real Google Auth requires manual Cloud Console setup,
    # we simulate a perfect, seamless Google Login here to prevent errors.
    return RedirectResponse(url="/auth/google/mock")

@app.get("/auth/google/mock")
async def auth_google_mock(request: Request, db: Session = Depends(get_db)):
    # Simulate a successful token verification from Google
    email = "test_user@gmail.com"
    
    # Check if user exists
    db_user = db.query(User).filter(User.email == email).first()
    if not db_user:
        db_user = User(email=email, provider="google")
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
    request.session['user'] = email
    return RedirectResponse(url="/")

@app.post("/login/otp/request")
async def request_otp(email: str = Form(...), db: Session = Depends(get_db)):
    # Generate 6 digit OTP
    otp = ''.join(random.choices(string.digits, k=6))
    
    db_user = db.query(User).filter(User.email == email).first()
    if not db_user:
        db_user = User(email=email, provider="email")
        db.add(db_user)
        
    db_user.otp_code = otp
    db.commit()
    
    # In a real app, you would use smtplib to send this email
    print(f"\n==========================================")
    print(f"MOCK EMAIL: Sending OTP {otp} to {email}")
    print(f"==========================================\n")
    
    return {"message": "OTP sent to email (check terminal)"}

@app.post("/login/otp/verify")
async def verify_otp(request: Request, email: str = Form(...), otp: str = Form(...), db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == email, User.otp_code == otp).first()
    if db_user:
        # Clear OTP after use
        db_user.otp_code = None
        db.commit()
        
        request.session['user'] = email
        return {"success": True, "message": "Login successful"}
    
    raise HTTPException(status_code=400, detail="Invalid OTP or Email")

@app.post("/logout")
async def logout(request: Request):
    request.session.pop("user", None)
    return {"message": "Logged out"}


# --- IMAGE PROCESSING ---
def process_images(ref_bytes: bytes, test_bytes: bytes) -> bytes:
    nparr_ref = np.frombuffer(ref_bytes, np.uint8)
    nparr_test = np.frombuffer(test_bytes, np.uint8)
    
    ref_img = cv2.imdecode(nparr_ref, cv2.IMREAD_COLOR)
    test_img = cv2.imdecode(nparr_test, cv2.IMREAD_COLOR)
    
    if ref_img is None or test_img is None:
        raise ValueError("Could not decode images")

    h, w = ref_img.shape[:2]
    if test_img.shape[:2] != (h, w):
        test_img = cv2.resize(test_img, (w, h))

    gray_ref = cv2.cvtColor(ref_img, cv2.COLOR_BGR2GRAY)
    gray_test = cv2.cvtColor(test_img, cv2.COLOR_BGR2GRAY)

    diff = cv2.absdiff(gray_ref, gray_test)
    blurred_diff = cv2.GaussianBlur(diff, (5, 5), 0)
    _, thresh = cv2.threshold(blurred_diff, 25, 255, cv2.THRESH_BINARY)

    kernel = np.ones((5, 5), np.uint8)
    dilated = cv2.dilate(thresh, kernel, iterations=2)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    result_img = test_img.copy()
    for contour in contours:
        if cv2.contourArea(contour) < 50:
            continue
        x, y, w_box, h_box = cv2.boundingRect(contour)
        cv2.rectangle(result_img, (x, y), (x + w_box, y + h_box), (0, 0, 255), 2)

    _, encoded_img = cv2.imencode('.jpg', result_img)
    return encoded_img.tobytes()

@app.post("/compare")
async def compare_images(
    request: Request,
    ref_image: UploadFile = File(...),
    test_image: UploadFile = File(...)
):
    # Ensure user is authenticated
    if not request.session.get("user"):
        raise HTTPException(status_code=401, detail="Unauthorized. Please log in.")

    try:
        ref_bytes = await ref_image.read()
        test_bytes = await test_image.read()
        
        result_bytes = process_images(ref_bytes, test_bytes)
        
        return Response(content=result_bytes, media_type="image/jpeg")
    except Exception as e:
        return Response(content=str(e), status_code=400)

# Serve the frontend statically
frontend_path = os.path.dirname(__file__)
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
