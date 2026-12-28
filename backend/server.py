from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import os
import logging
import bcrypt
import jwt
import secrets
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
from datetime import datetime, timezone, timedelta
import hashlib
import io
import csv
import uuid
import re
import base64
import asyncio
import zipfile
import json
import defusedxml.ElementTree as ET
import smtplib
from fastapi.responses import JSONResponse, RedirectResponse, HTMLResponse
import news_seo
import httpx
from security import (hash_password, verify_password, verify_dummy, needs_rehash, validate_new_password, hash_token,
                      client_ip, rl_check, rl_hit, rl_reset, ensure_rate_limit_indexes, sanitize_html,
                      IS_PRODUCTION, ENVIRONMENT)
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Frontend URL for links
FRONTEND_URL = os.environ.get("FRONTEND_URL", "https://filament-profit.preview.emergentagent.com")

# SMTP Config
SMTP_HOST = os.environ.get("SMTP_HOST", "smtps.aruba.it")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
SMTP_EMAIL = os.environ.get("SMTP_EMAIL", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")

def send_email(to_email: str, subject: str, body: str, link: str = ""):
    """Send email via SMTP. Falls back to logging if SMTP not configured."""
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        logger.info("=== EMAIL SIMULATA (SMTP non configurato) ===")
        logger.info(f"Oggetto: {subject} (link {'presente' if link else 'assente'}, non registrato nei log)")
        return

    try:
        html_body = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <h2 style="color: #333;">Artes&Tramas - Calcolatore</h2>
            <p style="color: #555; font-size: 15px; line-height: 1.6;">{body}</p>
            {f'<p style="margin: 20px 0;"><a href="{link}" style="background-color: #2563eb; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; display: inline-block;">Clicca qui</a></p>' if link else ''}
            {f'<p style="color: #999; font-size: 12px;">Oppure copia questo link: {link}</p>' if link else ''}
            <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
            <p style="color: #999; font-size: 11px;">Artes&Tramas 3D - Email automatica, non rispondere.</p>
        </div>
        """
        msg = MIMEMultipart("alternative")
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.sendmail(SMTP_EMAIL, to_email, msg.as_string())
        logger.info(f"Email inviata a {to_email}: {subject}")
    except Exception as e:
        logger.error(f"Errore invio email a {to_email}: {e}")

def send_html_email(to_email: str, subject: str, html_content: str):
    """Send email with custom HTML body via SMTP."""
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        logger.info("=== EMAIL SIMULATA (SMTP non configurato) ===")
        logger.info(f"Oggetto: {subject}")
        return
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(subject, "plain"))
        msg.attach(MIMEText(html_content, "html"))
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.sendmail(SMTP_EMAIL, to_email, msg.as_string())
        logger.info(f"Email HTML inviata a {to_email}: {subject}")
    except Exception as e:
        logger.error(f"Errore invio email HTML a {to_email}: {e}")

def send_welcome_email(to_email: str, user_name: str):
    """Send welcome email explaining all app features with guide link."""
    name = user_name or "Utente"
    guide_url = f"{FRONTEND_URL}/guide"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 0; background: #f9f9f9;">
      <div style="background: linear-gradient(135deg, #f97316, #ea580c); padding: 30px 24px; text-align: center;">
        <h1 style="color: white; margin: 0; font-size: 28px;">Benvenuto in Artes&Tramas!</h1>
        <p style="color: rgba(255,255,255,0.9); margin: 8px 0 0; font-size: 15px;">Il tuo calcolatore costi stampa 3D</p>
      </div>
      <div style="padding: 24px; background: white;">
        <p style="color: #333; font-size: 16px; line-height: 1.6;">Ciao <strong>{name}</strong>,</p>
        <p style="color: #555; font-size: 15px; line-height: 1.6;">
          La tua email è stata verificata con successo! Ecco tutto quello che puoi fare con il calcolatore:
        </p>

        <div style="margin: 20px 0; padding: 16px; background: #fff7ed; border-left: 4px solid #f97316; border-radius: 4px;">
          <h3 style="color: #ea580c; margin: 0 0 12px; font-size: 16px;">Le Funzionalità</h3>

          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Dashboard</strong> — Panoramica completa: fatturato, profitti, trend mensili, scorte basse e prodotti più venduti.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Gestione Filamenti</strong> — Registra tutte le tue bobine con materiale, colore, brand, peso e prezzo. Avviso automatico quando le scorte scendono sotto i 200g.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Gestione Accessori</strong> — Tieni traccia di gancetti, magneti, packaging e altri materiali con costi unitari e quantità in stock.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Calcolatore Costi</strong> — Il cuore dell'app! Calcola il costo esatto di ogni stampa considerando: filamento (anche multicolore), elettricità, ammortamento stampante, accessori, tempo di design e margine di profitto. Imposta un prezzo manuale o lascia calcolare al sistema.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Importa .3mf</strong> — Importa direttamente i file .3mf da Bambu Studio, OrcaSlicer o Creality Print per compilare automaticamente tempo e grammi di filamento.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Registro Vendite</strong> — Salva ogni vendita con tutti i dettagli. Segna se è stata pagata o meno. Esporta tutto in CSV.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Acquisti</strong> — Registra gli acquisti di materiale. I filamenti vengono aggiornati automaticamente in magazzino.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Impostazioni</strong> — Gestisci le tue stampanti con costo, vita stimata, potenza e costo elettricità per calcoli precisi.
          </p>
          <p style="color: #555; font-size: 14px; margin: 8px 0; line-height: 1.5;">
            <strong style="color: #333;">Profilo</strong> — Cambia nome, lingua (IT/EN/ES/FR) e password.
          </p>
        </div>

        <!-- Guide section -->
        <div style="margin: 20px 0; padding: 16px; background: #f0fdf4; border-left: 4px solid #22c55e; border-radius: 4px;">
          <h3 style="color: #16a34a; margin: 0 0 8px; font-size: 16px;">Guida Completa</h3>
          <p style="color: #555; font-size: 14px; line-height: 1.5; margin: 0 0 12px;">
            Abbiamo preparato una guida dettagliata con istruzioni passo-passo per ogni funzionalità. Puoi anche stamparla!
          </p>
          <a href="{guide_url}" style="background-color: #22c55e; color: white; padding: 10px 20px; text-decoration: none; border-radius: 6px; display: inline-block; font-size: 14px; font-weight: bold;">Leggi la Guida</a>
        </div>

        <div style="text-align: center; margin: 24px 0;">
          <a href="{FRONTEND_URL}" style="background-color: #f97316; color: white; padding: 14px 32px; text-decoration: none; border-radius: 8px; display: inline-block; font-size: 16px; font-weight: bold;">Inizia ad usare il Calcolatore</a>
        </div>

        <div style="margin: 20px 0; padding: 12px 16px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 4px;">
          <p style="color: #555; font-size: 13px; line-height: 1.5; margin: 0;">
            <strong>Consiglio per iniziare:</strong> Aggiungi prima le tue stampanti nelle Impostazioni, poi i filamenti che hai in magazzino. Dopo potrai usare il Calcolatore per avere il costo preciso di ogni stampa!
          </p>
        </div>
      </div>
      <div style="padding: 16px 24px; background: #f3f4f6; text-align: center;">
        <p style="color: #999; font-size: 11px; margin: 0;">Artes&Tramas 3D — Email automatica, non rispondere.</p>
      </div>
    </div>
    """
    send_html_email(to_email, "Benvenuto in Artes&Tramas! - Guida alle Funzionalità", html)



# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET mancante o troppo corta (minimo 32 caratteri): impostala nel file .env")
JWT_ALGORITHM = "HS256"
ACCESS_TTL = timedelta(minutes=15)
SESSION_TTL = timedelta(days=7)
SESSION_MAX_AGE = timedelta(days=30)
PASSWORD_REHASH_ON_LOGIN = os.environ.get("PASSWORD_REHASH_ON_LOGIN", "true").lower() == "true"

# Cookie domain (opzionale). Se impostato a ".artestramas3d.it" i cookie di sessione
# sono condivisi tra `calcolatore.artestramas3d.it` e `shop.artestramas3d.it`.
COOKIE_DOMAIN = os.environ.get("COOKIE_DOMAIN") or None
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "true" if IS_PRODUCTION else "false").lower() == "true"

def _cookie_kwargs():
    kw = {"httponly": True, "secure": COOKIE_SECURE, "samesite": "lax", "path": "/"}
    if COOKIE_DOMAIN:
        kw["domain"] = COOKIE_DOMAIN
    return kw

app = FastAPI(docs_url=None if IS_PRODUCTION else "/docs", redoc_url=None, openapi_url=None if IS_PRODUCTION else "/openapi.json")
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Sessions: access token (15 min) + rotating refresh token (7 days sliding, 30 days max), revocable server-side
def create_access_token(user_id: str, sid: str) -> str:
    payload = {"sub": user_id, "sid": sid, "exp": datetime.now(timezone.utc) + ACCESS_TTL, "type": "access"}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str, sid: str, rt: str) -> str:
    payload = {"sub": user_id, "sid": sid, "rt": rt, "exp": datetime.now(timezone.utc) + SESSION_TTL, "type": "refresh"}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def _set_auth_cookies(response: Response, user_id: str, sid: str, rt: str):
    response.set_cookie(key="access_token", value=create_access_token(user_id, sid), max_age=int(ACCESS_TTL.total_seconds()), **_cookie_kwargs())
    response.set_cookie(key="refresh_token", value=create_refresh_token(user_id, sid, rt), max_age=int(SESSION_TTL.total_seconds()), **_cookie_kwargs())
    flag = {**_cookie_kwargs(), "httponly": False}
    response.set_cookie(key="has_session", value="1", max_age=int(SESSION_TTL.total_seconds()), **flag)

async def start_session(response: Response, user_id: str, request: Request):
    # Punto di estensione per un futuro secondo fattore (2FA/passkey): verificarlo prima di chiamare start_session
    now = datetime.now(timezone.utc)
    sid, rt = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
    await db.sessions.insert_one({
        "sid": sid, "user_id": user_id, "refresh_hash": hash_token(rt), "revoked": False,
        "created_at": now, "expires_at": now + SESSION_TTL, "max_expires_at": now + SESSION_MAX_AGE,
        "ip": client_ip(request), "user_agent": request.headers.get("user-agent", "")[:200],
    })
    _set_auth_cookies(response, user_id, sid, rt)

async def revoke_user_sessions(user_id: str, except_sid: str = None):
    q = {"user_id": user_id, "revoked": False}
    if except_sid:
        q["sid"] = {"$ne": except_sid}
    await db.sessions.update_many(q, {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc)}})

def _clear_auth_cookies(response: Response):
    _dom = {"domain": COOKIE_DOMAIN} if COOKIE_DOMAIN else {}
    response.delete_cookie("access_token", path="/", **_dom)
    response.delete_cookie("refresh_token", path="/", **_dom)
    response.delete_cookie("has_session", path="/", **_dom)

async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Non autenticato")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access" or not payload.get("sid"):
            raise HTTPException(status_code=401, detail="Tipo token non valido")
        session = await db.sessions.find_one({"sid": payload["sid"], "user_id": payload["sub"], "revoked": False})
        if not session or session["expires_at"].replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Sessione scaduta")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="Utente non trovato")
        return {"sid": payload["sid"], "id": str(user["_id"]), "email": user["email"], "name": user.get("name", ""), "is_admin": user.get("is_admin", False), "is_shop_owner": user.get("is_shop_owner", False), "email_verified": user.get("email_verified", True)}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token scaduto")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token non valido")

# Pydantic Models
class UserRegister(BaseModel):
    email: str
    password: str
    name: str = ""

class UserLogin(BaseModel):
    email: str
    password: str

class FilamentCreate(BaseModel):
    material_type: str
    color: str
    brand: str
    spool_weight_g: float
    spool_price: float
    color_hex: str = "#FFFFFF"
    color_hex2: str = ""
    finish: str = "normale"  # normale|silk|metallic|marble|sparkle|galaxy|rainbow
    variant: str = ""
    code: str = ""
    notes: str = ""
    remaining_grams: Optional[float] = None  # If not provided, defaults to spool_weight_g

class FilamentUpdate(BaseModel):
    material_type: Optional[str] = None
    color: Optional[str] = None
    brand: Optional[str] = None
    spool_weight_g: Optional[float] = None
    spool_price: Optional[float] = None
    color_hex: Optional[str] = None
    color_hex2: Optional[str] = None
    finish: Optional[str] = None
    variant: Optional[str] = None
    code: Optional[str] = None
    notes: Optional[str] = None
    remaining_grams: Optional[float] = None

class FixedCostsCreate(BaseModel):
    printer_name: str
    printer_cost: float
    estimated_life_hours: float
    electricity_cost_kwh: float
    average_power_watts: float
    maintenance_cost_per_hour: float = 0  # Costo orario manutenzione/riparazioni

class FixedCostsUpdate(BaseModel):
    printer_name: Optional[str] = None
    printer_cost: Optional[float] = None
    estimated_life_hours: Optional[float] = None
    electricity_cost_kwh: Optional[float] = None
    average_power_watts: Optional[float] = None
    maintenance_cost_per_hour: Optional[float] = None

class PurchaseCreate(BaseModel):
    date: str
    material_type: str
    brand: str
    color: str
    color_hex: str = "#FFFFFF"
    color_hex2: str = ""
    quantity_spools: int
    price_total: float
    grams_total: float
    notes: str = ""
    variant: str = ""
    finish: str = "normale"
    code: str = ""
    # Filament integration
    filament_id: Optional[str] = None  # Link to existing filament
    create_filament: bool = True  # Auto-create or update filament

class AccessoryCreate(BaseModel):
    name: str
    category: str  # gancetto, magnete, packaging, altro
    unit_cost: float
    stock_quantity: int = 0
    notes: str = ""

class AccessoryUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    unit_cost: Optional[float] = None
    stock_quantity: Optional[int] = None
    notes: Optional[str] = None

class AccessoryUsage(BaseModel):
    accessory_id: str
    quantity: int

class EquipmentUsage(BaseModel):
    equipment_id: str
    hours: float = 0.0

class FilamentUsage(BaseModel):
    filament_id: str
    grams_used: float

class PrintCalculationCreate(BaseModel):
    filaments: List[FilamentUsage] = []  # For multicolor
    filament_id: Optional[str] = None  # Legacy single filament
    grams_used: Optional[float] = None  # Legacy
    print_time_hours: float
    printer_id: str
    labor_hours: float = 0
    design_hours: float = 0
    margin_percent: float = 30
    manual_price: Optional[float] = None  # Manual sale price override
    quantity: int = 1  # Number of products in this print
    product_name: str = ""
    accessories: List[AccessoryUsage] = []
    equipment: List[EquipmentUsage] = []  # Attrezzature/accessori amortizzati (AMS, ecc.)
    # ===== Feature Pro (solo utenti registrati) =====
    yield_rate: float = 100  # % stampe riuscite (es. 85 = 15% fallimento). Default 100
    maintenance_cost_per_hour: Optional[float] = None  # Costo orario manutenzione/riparazioni (€/h). Se None usa quello della stampante
    vat_rate: float = 0  # IVA da applicare al prezzo finale (es. 22). Default 0 = no IVA
    # ===== Extra costs (lavorazioni Cricut, ecc.) =====
    extra_costs: float = 0  # costi aggiuntivi (es. preventivi Cricut) in euro
    apply_margin_to_extras: bool = True  # se True moltiplica extra per il margin, se False li aggiunge dopo

class SaleCreate(BaseModel):
    date: str
    product_name: str
    filaments: List[FilamentUsage] = []  # For multicolor
    filament_id: Optional[str] = None  # Legacy
    grams_used: Optional[float] = None  # Legacy
    print_time_hours: float = 0  # 0 se vendita non 3D (Cricut, altro)
    printer_id: str = ""  # vuoto se vendita non 3D
    sale_price: float
    labor_hours: float = 0
    design_hours: float = 0
    quantity: int = 1
    accessories: List[AccessoryUsage] = []
    client_id: Optional[str] = None
    shipping_cost: float = 0
    source_module: str = "3d"  # "3d" | "cricut" | "manuale"
    cricut_project_id: Optional[str] = None  # link a preventivo Cricut se applicabile
    total_cost_override: Optional[float] = None  # costo totale lotto dal calcolatore (include attrezzature, extra, scarti)
    category_id: str = ""

# Template for saving print configurations
class PrintTemplateCreate(BaseModel):
    name: str
    filaments: List[FilamentUsage]
    printer_id: str
    print_time_hours: float
    labor_hours: float = 0
    design_hours: float = 0
    margin_percent: float = 30
    accessories: List[AccessoryUsage] = []

# Auth Endpoints
@api_router.post("/auth/register")
async def register(user: UserRegister, response: Response, request: Request):
    email = user.email.lower().strip()
    rl_key = f"register:{client_ip(request)}"
    await rl_check(db, rl_key)
    try:
        if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[a-z]{2,24}", email):
            raise HTTPException(status_code=400, detail="Email non valida")
        if len(user.name or "") > 100:
            raise HTTPException(status_code=400, detail="Nome troppo lungo")
        if await db.users.find_one({"email": email}):
            raise HTTPException(status_code=400, detail="Email già registrata")
        await validate_new_password(user.password, email, user.name or "")
    except HTTPException:
        await rl_hit(db, rl_key)
        raise
    hashed = hash_password(user.password)
    verification_token = secrets.token_urlsafe(32)
    result = await db.users.insert_one({
        "email": email,
        "password_hash": hashed,
        "name": user.name,
        "is_admin": False,
        "email_verified": False,
        "verification_token": verification_token,
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    user_id = str(result.inserted_id)
    
    # Send verification email (simulated)
    verify_link = f"{FRONTEND_URL}/verify-email?token={verification_token}"
    send_email(
        to_email=email,
        subject="Conferma la tua email - FilamentProfit",
        body=f"Ciao {user.name}, clicca sul link per verificare la tua email.",
        link=verify_link
    )
    
    # Store email log for admin visibility
    await db.email_logs.insert_one({
        "to": email,
        "subject": "Conferma email",
        "link": "[link riservato, non memorizzato]",
        "type": "verification",
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    await start_session(response, user_id, request)
    return {"id": user_id, "email": email, "name": user.name, "is_admin": False, "email_verified": False}

@api_router.post("/auth/login")
async def login(user: UserLogin, response: Response, request: Request):
    email = user.email.lower().strip()
    rl_key, rl_email = f"login:{client_ip(request)}:{email}", f"login-email:{email}"
    await rl_check(db, rl_key)
    await rl_check(db, rl_email, limit=20)
    db_user = await db.users.find_one({"email": email})
    if not db_user:
        verify_dummy(user.password[:256])
    if not db_user or not verify_password(user.password[:256], db_user.get("password_hash", "")):
        await rl_hit(db, rl_key)
        await rl_hit(db, rl_email)
        raise HTTPException(status_code=401, detail="Credenziali non valide")
    await rl_reset(db, rl_key)
    user_id = str(db_user["_id"])
    # Riattiva l'account se disattivato per inattività (login = intento di riutilizzo)
    update_fields = {"last_login": datetime.now(timezone.utc).isoformat()}
    if db_user.get("is_active") is False:
        update_fields["is_active"] = True
        update_fields["deactivated_at"] = None
        update_fields["reactivated_at"] = datetime.now(timezone.utc).isoformat()
    if PASSWORD_REHASH_ON_LOGIN and needs_rehash(db_user.get("password_hash", "")):
        update_fields["password_hash"] = hash_password(user.password)
    await db.users.update_one({"_id": db_user["_id"]}, {"$set": update_fields})
    await start_session(response, user_id, request)
    return {"id": user_id, "email": email, "name": db_user.get("name", ""), "is_admin": db_user.get("is_admin", False), "is_shop_owner": db_user.get("is_shop_owner", False), "email_verified": db_user.get("email_verified", True)}

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    for name in ("access_token", "refresh_token"):
        tok = request.cookies.get(name)
        if not tok:
            continue
        try:
            payload = jwt.decode(tok, JWT_SECRET, algorithms=[JWT_ALGORITHM], options={"verify_exp": False})
            if payload.get("sid"):
                await db.sessions.update_one({"sid": payload["sid"]}, {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc)}})
        except jwt.InvalidTokenError:
            pass
    _clear_auth_cookies(response)
    return {"message": "Disconnesso"}

@api_router.post("/auth/refresh")
async def refresh_session(request: Request, response: Response):
    tok = request.cookies.get("refresh_token")
    if not tok:
        raise HTTPException(status_code=401, detail="Non autenticato")
    try:
        payload = jwt.decode(tok, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Sessione scaduta")
    if payload.get("type") != "refresh" or not payload.get("sid"):
        raise HTTPException(status_code=401, detail="Sessione non valida")
    now = datetime.now(timezone.utc)
    session = await db.sessions.find_one({"sid": payload["sid"], "user_id": payload["sub"], "revoked": False})
    if not session or session["max_expires_at"].replace(tzinfo=timezone.utc) < now:
        raise HTTPException(status_code=401, detail="Sessione scaduta")
    if session["refresh_hash"] != hash_token(payload.get("rt", "")):
        # Refresh token gia' usato: possibile furto, revoca la sessione
        await db.sessions.update_one({"_id": session["_id"]}, {"$set": {"revoked": True, "revoked_at": now, "revoked_reason": "refresh_reuse"}})
        raise HTTPException(status_code=401, detail="Sessione revocata")
    rt = secrets.token_urlsafe(32)
    new_exp = min(now + SESSION_TTL, session["max_expires_at"].replace(tzinfo=timezone.utc))
    await db.sessions.update_one({"_id": session["_id"]}, {"$set": {"refresh_hash": hash_token(rt), "expires_at": new_exp, "last_refresh_at": now}})
    _set_auth_cookies(response, payload["sub"], payload["sid"], rt)
    return {"message": "Sessione rinnovata"}

@api_router.get("/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return {k: v for k, v in current_user.items() if k != "sid"}

# Filaments CRUD
@api_router.get("/filaments")
async def get_filaments(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.filaments.find({"user_id": current_user["id"]}):
        remaining = doc.get("remaining_grams")
        if remaining is None:
            remaining = doc.get("spool_weight_g", 0)
        result.append({
            "id": str(doc["_id"]),
            "material_type": doc.get("material_type", ""),
            "color": doc.get("color", ""),
            "brand": doc.get("brand", ""),
            "spool_weight_g": doc.get("spool_weight_g", 0),
            "spool_price": doc.get("spool_price", 0),
            "cost_per_gram": doc.get("cost_per_gram", 0),
            "color_hex": doc.get("color_hex", "#FFFFFF"),
            "color_hex2": doc.get("color_hex2", ""),
            "finish": doc.get("finish", "normale"),
            "variant": doc.get("variant", ""),
            "code": doc.get("code", ""),
            "last_spool_price": doc.get("last_spool_price", doc.get("spool_price", 0)),
            "notes": doc.get("notes", ""),
            "remaining_grams": remaining,
            "low_stock": remaining < 200,
            "low_stock_muted": bool(doc.get("low_stock_muted", False))
        })
    return result

class FilamentMute(BaseModel):
    muted: bool
    ids: List[str] = []

@api_router.post("/filaments/mute-low-stock")
async def mute_low_stock(body: FilamentMute, current_user: dict = Depends(get_current_user)):
    q = {"user_id": current_user["id"]}
    if body.ids:
        q["_id"] = {"$in": [ObjectId(i) for i in body.ids if ObjectId.is_valid(i)]}
    res = await db.filaments.update_many(q, {"$set": {"low_stock_muted": body.muted}})
    return {"updated": res.modified_count}

class FilamentCodeItem(BaseModel):
    id: str
    code: str = ""

class FilamentCodesBulk(BaseModel):
    items: List[FilamentCodeItem]

@api_router.put("/filaments/codes")
async def bulk_set_codes(body: FilamentCodesBulk, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    final = {}
    async for d in db.filaments.find({"user_id": uid}, {"code": 1, "material_type": 1, "color": 1}):
        final[str(d["_id"])] = d
    changes = {}
    for it in body.items:
        if it.id not in final:
            raise HTTPException(status_code=404, detail="Filamento non trovato")
        changes[it.id] = _norm_code(it.code)
    owners = {}
    for fid, d in final.items():
        c = changes.get(fid, d.get("code") or "")
        if not c:
            continue
        if c in owners:
            o = final[owners[c]]
            raise HTTPException(status_code=400, detail=f"Codice {c} assegnato due volte ({o.get('material_type', '')} {o.get('color', '')} e {d.get('material_type', '')} {d.get('color', '')})")
        owners[c] = fid
    for fid, c in changes.items():
        await db.filaments.update_one({"_id": ObjectId(fid), "user_id": uid}, {"$set": {"code": c}})
    return {"updated": len(changes)}

def _norm_code(code: Optional[str]) -> str:
    code = (code or "").strip().upper()
    if len(code) > 40 or not re.fullmatch(r"[A-Z0-9._\-/ ]*", code):
        raise HTTPException(status_code=400, detail="Codice non valido (max 40 caratteri: lettere, numeri, - _ . /)")
    return code

async def _check_code_free(uid: str, code: str, exclude_id=None):
    if not code:
        return
    q = {"user_id": uid, "code": code}
    if exclude_id:
        q["_id"] = {"$ne": exclude_id}
    other = await db.filaments.find_one(q)
    if other:
        raise HTTPException(status_code=400, detail=f"Codice {code} gia' usato da {other.get('material_type', '')} {other.get('variant', '')} {other.get('color', '')}".replace("  ", " "))

async def _find_by_code(uid: str, code: str):
    return await db.filaments.find_one({"user_id": uid, "code": code}) if code else None

async def _resolve_filament(uid: str, code: str, material: str, color: str, brand: str, variant: str):
    # Codice prima, poi attributi (case-insensitive). Errore se il filamento trovato ha un codice diverso.
    existing = await _find_by_code(uid, code) or await db.filaments.find_one({
        "user_id": uid, "material_type": _ci(material), "color": _ci(color),
        "$and": [_ci_or_empty("brand", brand), _ci_or_empty("variant", variant)],
    })
    if existing and code and existing.get("code") and existing["code"] != code:
        raise HTTPException(status_code=400, detail=f"{material} {color} ha gia' il codice {existing['code']}, non {code}")
    if code and (not existing or not existing.get("code")):
        await _check_code_free(uid, code, existing["_id"] if existing else None)
    return existing

async def _merge_purchase_into(existing: dict, grams: float, spool_price: float, spool_weight: float, code: str):
    old_rem = existing.get("remaining_grams")
    if old_rem is None:
        old_rem = existing.get("spool_weight_g", 0)
    old_rem = max(old_rem, 0)
    new_cpg = spool_price / spool_weight if spool_weight > 0 else 0
    avg_cpg = (old_rem * existing.get("cost_per_gram", 0) + grams * new_cpg) / (old_rem + grams) if (old_rem + grams) > 0 else new_cpg
    spool_w = existing.get("spool_weight_g") or spool_weight
    upd = {"remaining_grams": old_rem + grams, "cost_per_gram": avg_cpg,
           "spool_price": round(avg_cpg * spool_w, 2), "last_spool_price": round(spool_price, 2),
           "low_stock_muted": False}
    if code and not existing.get("code"):
        upd["code"] = code
    await db.filaments.update_one({"_id": existing["_id"]}, {"$set": upd})
    return {k: existing.get(k) or "" for k in ("material_type", "variant", "brand", "color")}

@api_router.post("/filaments")
async def create_filament(filament: FilamentCreate, current_user: dict = Depends(get_current_user)):
    code = _norm_code(filament.code)
    await _check_code_free(current_user["id"], code)
    cost_per_gram = filament.spool_price / filament.spool_weight_g if filament.spool_weight_g > 0 else 0
    remaining = filament.remaining_grams if filament.remaining_grams is not None else filament.spool_weight_g
    doc = {
        "user_id": current_user["id"],
        "material_type": filament.material_type,
        "color": filament.color,
        "brand": filament.brand,
        "spool_weight_g": filament.spool_weight_g,
        "spool_price": filament.spool_price,
        "cost_per_gram": cost_per_gram,
        "color_hex": filament.color_hex,
        "color_hex2": filament.color_hex2,
        "finish": filament.finish,
        "variant": filament.variant.strip(),
        "code": code,
        "last_spool_price": filament.spool_price,
        "notes": filament.notes,
        "remaining_grams": remaining,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.filaments.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc["low_stock"] = remaining < 200
    doc.pop("_id", None)
    return doc

@api_router.put("/filaments/{filament_id}")
async def update_filament(filament_id: str, filament: FilamentUpdate, current_user: dict = Depends(get_current_user)):
    update_data = {k: (v.strip() if k == "variant" else v) for k, v in filament.model_dump().items() if v is not None}
    if "code" in update_data:
        update_data["code"] = _norm_code(update_data["code"])
        if ObjectId.is_valid(filament_id):
            await _check_code_free(current_user["id"], update_data["code"], ObjectId(filament_id))
    if "spool_price" in update_data or "spool_weight_g" in update_data:
        existing = await db.filaments.find_one({"_id": ObjectId(filament_id), "user_id": current_user["id"]})
        if existing:
            weight = update_data.get("spool_weight_g", existing.get("spool_weight_g", 1))
            price = update_data.get("spool_price", existing.get("spool_price", 0))
            update_data["cost_per_gram"] = price / weight if weight > 0 else 0
    if not ObjectId.is_valid(filament_id):
        raise HTTPException(status_code=404, detail="Filamento non trovato")
    res = await db.filaments.update_one({"_id": ObjectId(filament_id), "user_id": current_user["id"]}, {"$set": update_data})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Filamento non trovato")
    return {"message": "Filamento aggiornato"}

@api_router.delete("/filaments/{filament_id}")
async def delete_filament(filament_id: str, current_user: dict = Depends(get_current_user)):
    if not ObjectId.is_valid(filament_id):
        raise HTTPException(status_code=404, detail="Filamento non trovato")
    res = await db.filaments.delete_one({"_id": ObjectId(filament_id), "user_id": current_user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Filamento non trovato")
    return {"message": "Filamento eliminato"}

# Filament Presets (per user) + Bulk purchase
class FilamentPresetCreate(BaseModel):
    name: str
    material_type: str
    brand: str = ""
    spool_weight_g: float = 1000
    spool_price: float = 0
    finish: str = "normale"
    variant: str = ""

class BulkFilamentRow(BaseModel):
    material_type: str
    brand: str = ""
    color: str
    color_hex: str = "#FFFFFF"
    color_hex2: str = ""
    finish: str = "normale"
    variant: str = ""
    code: str = ""
    quantity_spools: int = 1
    spool_weight_g: float = 1000
    spool_price: float = 0

class BulkFilamentPurchase(BaseModel):
    date: str
    notes: str = ""
    rows: List[BulkFilamentRow]

def _preset_out(doc):
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "material_type": doc.get("material_type", ""),
        "brand": doc.get("brand", ""),
        "spool_weight_g": doc.get("spool_weight_g", 1000),
        "spool_price": doc.get("spool_price", 0),
        "finish": doc.get("finish", "normale"),
        "variant": doc.get("variant", ""),
    }

@api_router.get("/filament-presets")
async def get_filament_presets(current_user: dict = Depends(get_current_user)):
    return [_preset_out(d) async for d in db.filament_presets.find({"user_id": current_user["id"]}).sort("name", 1)]

@api_router.post("/filament-presets")
async def create_filament_preset(preset: FilamentPresetCreate, current_user: dict = Depends(get_current_user)):
    name = preset.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome preset obbligatorio")
    data = {**preset.model_dump(), "name": name}
    existing = await db.filament_presets.find_one({"user_id": current_user["id"], "name": _ci(name)})
    if existing:
        await db.filament_presets.update_one({"_id": existing["_id"]}, {"$set": data})
        return _preset_out({**existing, **data})
    doc = {**data, "user_id": current_user["id"], "created_at": datetime.now(timezone.utc).isoformat()}
    result = await db.filament_presets.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _preset_out(doc)

@api_router.delete("/filament-presets/{preset_id}")
async def delete_filament_preset(preset_id: str, current_user: dict = Depends(get_current_user)):
    if not ObjectId.is_valid(preset_id):
        raise HTTPException(status_code=400, detail="ID preset non valido")
    res = await db.filament_presets.delete_one({"_id": ObjectId(preset_id), "user_id": current_user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Preset non trovato")
    return {"message": "Preset eliminato"}

def _ci(value: str):
    return {"$regex": f"^{re.escape(value.strip())}$", "$options": "i"}

def _ci_or_empty(field: str, value: str):
    return {field: _ci(value)} if value.strip() else {field: {"$in": ["", None]}}

@api_router.post("/filaments/bulk")
async def bulk_purchase_filaments(payload: BulkFilamentPurchase, current_user: dict = Depends(get_current_user)):
    rows = [r for r in payload.rows if r.color.strip() and r.material_type.strip()]
    if not rows:
        raise HTTPException(status_code=400, detail="Nessuna riga valida (servono almeno materiale e colore)")
    for r in rows:
        if r.quantity_spools < 1 or r.spool_weight_g <= 0 or r.spool_price < 0:
            raise HTTPException(status_code=400, detail=f"Valori non validi per {r.material_type} {r.color}")
    uid = current_user["id"]
    created, updated, total_spent = 0, 0, 0.0
    now = datetime.now(timezone.utc).isoformat()
    # Validazione completa prima di scrivere: un errore non lascia righe salvate a meta'
    new_codes = {}
    for r in rows:
        code = _norm_code(r.code)
        existing = await _resolve_filament(uid, code, r.material_type, r.color, r.brand, r.variant)
        target = str(existing["_id"]) if existing else "|".join(x.strip().lower() for x in (r.material_type, r.variant, r.brand, r.color))
        if code and new_codes.setdefault(code, target) != target:
            raise HTTPException(status_code=400, detail=f"Il codice {code} e' usato in righe con filamenti diversi")
    for r in rows:
        grams = r.spool_weight_g * r.quantity_spools
        price_total = r.spool_price * r.quantity_spools
        new_cpg = r.spool_price / r.spool_weight_g
        code = _norm_code(r.code)
        existing = await _resolve_filament(uid, code, r.material_type, r.color, r.brand, r.variant)
        if existing:
            canon = await _merge_purchase_into(existing, grams, r.spool_price, r.spool_weight_g, code)
            filament_id = str(existing["_id"])
            updated += 1
        else:
            res = await db.filaments.insert_one({
                "user_id": uid,
                "code": code,
                "last_spool_price": r.spool_price,
                "material_type": r.material_type.strip(),
                "color": r.color.strip(),
                "brand": r.brand.strip(),
                "spool_weight_g": r.spool_weight_g,
                "spool_price": r.spool_price,
                "cost_per_gram": new_cpg,
                "color_hex": r.color_hex,
                "color_hex2": r.color_hex2,
                "finish": r.finish,
                "variant": r.variant.strip(),
                "notes": f"Creato da acquisto multiplo del {payload.date}",
                "remaining_grams": grams,
                "created_at": now,
            })
            filament_id = str(res.inserted_id)
            canon = {k: getattr(r, k).strip() for k in ("material_type", "variant", "brand", "color")}
            created += 1
        await db.purchases.insert_one({
            "user_id": uid,
            "date": payload.date,
            **canon,
            "quantity_spools": r.quantity_spools,
            "price_total": price_total,
            "grams_total": grams,
            "cost_per_gram": new_cpg,
            "notes": payload.notes,
            "filament_id": filament_id,
            "created_at": now,
        })
        total_spent += price_total
    return {"created": created, "updated": updated, "purchases": len(rows), "total_spent": round(total_spent, 2)}


# Fixed Costs (Printers) CRUD
@api_router.get("/printers")
async def get_printers(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.printers.find({"user_id": current_user["id"]}):
        depreciation = doc.get("printer_cost", 0) / doc.get("estimated_life_hours", 1) if doc.get("estimated_life_hours", 0) > 0 else 0
        electricity_per_hour = (doc.get("average_power_watts", 0) / 1000) * doc.get("electricity_cost_kwh", 0)
        result.append({
            "id": str(doc["_id"]),
            "printer_name": doc.get("printer_name", ""),
            "printer_cost": doc.get("printer_cost", 0),
            "estimated_life_hours": doc.get("estimated_life_hours", 0),
            "electricity_cost_kwh": doc.get("electricity_cost_kwh", 0),
            "average_power_watts": doc.get("average_power_watts", 0),
            "maintenance_cost_per_hour": doc.get("maintenance_cost_per_hour", 0),
            "depreciation_per_hour": depreciation,
            "electricity_cost_per_hour": electricity_per_hour
        })
    return result

@api_router.post("/printers")
async def create_printer(printer: FixedCostsCreate, current_user: dict = Depends(get_current_user)):
    depreciation = printer.printer_cost / printer.estimated_life_hours if printer.estimated_life_hours > 0 else 0
    electricity_per_hour = (printer.average_power_watts / 1000) * printer.electricity_cost_kwh
    doc = {
        "user_id": current_user["id"],
        "printer_name": printer.printer_name,
        "printer_cost": printer.printer_cost,
        "estimated_life_hours": printer.estimated_life_hours,
        "electricity_cost_kwh": printer.electricity_cost_kwh,
        "average_power_watts": printer.average_power_watts,
        "maintenance_cost_per_hour": printer.maintenance_cost_per_hour or 0,
        "depreciation_per_hour": depreciation,
        "electricity_cost_per_hour": electricity_per_hour,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.printers.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc

@api_router.put("/printers/{printer_id}")
async def update_printer(printer_id: str, printer: FixedCostsUpdate, current_user: dict = Depends(get_current_user)):
    update_data = {k: v for k, v in printer.model_dump().items() if v is not None}
    existing = await db.printers.find_one({"_id": ObjectId(printer_id), "user_id": current_user["id"]})
    if existing:
        cost = update_data.get("printer_cost", existing.get("printer_cost", 0))
        hours = update_data.get("estimated_life_hours", existing.get("estimated_life_hours", 1))
        watts = update_data.get("average_power_watts", existing.get("average_power_watts", 0))
        kwh = update_data.get("electricity_cost_kwh", existing.get("electricity_cost_kwh", 0))
        update_data["depreciation_per_hour"] = cost / hours if hours > 0 else 0
        update_data["electricity_cost_per_hour"] = (watts / 1000) * kwh
    await db.printers.update_one({"_id": ObjectId(printer_id), "user_id": current_user["id"]}, {"$set": update_data})
    return {"message": "Stampante aggiornata"}

@api_router.delete("/printers/{printer_id}")
async def delete_printer(printer_id: str, current_user: dict = Depends(get_current_user)):
    await db.printers.delete_one({"_id": ObjectId(printer_id), "user_id": current_user["id"]})
    return {"message": "Stampante eliminata"}

# Purchases CRUD
@api_router.get("/purchases")
async def get_purchases(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.purchases.find({"user_id": current_user["id"]}).sort("date", -1):
        result.append({
            "id": str(doc["_id"]),
            "date": doc.get("date", ""),
            "material_type": doc.get("material_type", ""),
            "variant": doc.get("variant", ""),
            "brand": doc.get("brand", ""),
            "color": doc.get("color", ""),
            "quantity_spools": doc.get("quantity_spools", 0),
            "price_total": doc.get("price_total", 0),
            "grams_total": doc.get("grams_total", 0),
            "cost_per_gram": doc.get("cost_per_gram", 0),
            "notes": doc.get("notes", "")
        })
    return result

@api_router.post("/purchases")
async def create_purchase(purchase: PurchaseCreate, current_user: dict = Depends(get_current_user)):
    cost_per_gram = purchase.price_total / purchase.grams_total if purchase.grams_total > 0 else 0
    
    filament_id = None
    
    # Handle filament creation/update
    if purchase.create_filament:
        if purchase.filament_id:
            # Update existing filament - add grams
            await db.filaments.update_one(
                {"_id": ObjectId(purchase.filament_id), "user_id": current_user["id"]},
                {"$inc": {"remaining_grams": purchase.grams_total}, "$set": {"low_stock_muted": False}}
            )
            filament_id = purchase.filament_id
        else:
            # Check if filament with same material/brand/color exists
            p_code = _norm_code(purchase.code)
            existing = await _resolve_filament(current_user["id"], p_code, purchase.material_type, purchase.color, purchase.brand, purchase.variant)
            
            if existing:
                # Aggiunge i grammi e aggiorna il costo medio ponderato (come l'acquisto multiplo)
                qty = purchase.quantity_spools if purchase.quantity_spools > 0 else 1
                canon = await _merge_purchase_into(existing, purchase.grams_total, purchase.price_total / qty, purchase.grams_total / qty, p_code)
                purchase.material_type, purchase.variant, purchase.brand, purchase.color = canon["material_type"], canon["variant"], canon["brand"], canon["color"]
                filament_id = str(existing["_id"])
            else:
                # Create new filament
                spool_weight = purchase.grams_total / purchase.quantity_spools if purchase.quantity_spools > 0 else purchase.grams_total
                spool_price = purchase.price_total / purchase.quantity_spools if purchase.quantity_spools > 0 else purchase.price_total
                
                filament_doc = {
                    "user_id": current_user["id"],
                    "code": p_code,
                    "last_spool_price": spool_price,
                    "material_type": purchase.material_type,
                    "color": purchase.color,
                    "brand": purchase.brand,
                    "spool_weight_g": spool_weight,
                    "spool_price": spool_price,
                    "cost_per_gram": cost_per_gram,
                    "color_hex": purchase.color_hex,
                    "color_hex2": purchase.color_hex2,
                    "variant": purchase.variant.strip(),
                    "finish": purchase.finish,
                    "notes": f"Creato da acquisto del {purchase.date}",
                    "remaining_grams": purchase.grams_total,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
                filament_result = await db.filaments.insert_one(filament_doc)
                filament_id = str(filament_result.inserted_id)
    
    doc = {
        "user_id": current_user["id"],
        "date": purchase.date,
        "material_type": purchase.material_type,
        "variant": purchase.variant.strip(),
        "brand": purchase.brand,
        "color": purchase.color,
        "quantity_spools": purchase.quantity_spools,
        "price_total": purchase.price_total,
        "grams_total": purchase.grams_total,
        "cost_per_gram": cost_per_gram,
        "notes": purchase.notes,
        "filament_id": filament_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.purchases.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc

@api_router.delete("/purchases/{purchase_id}")
async def delete_purchase(purchase_id: str, current_user: dict = Depends(get_current_user)):
    await db.purchases.delete_one({"_id": ObjectId(purchase_id), "user_id": current_user["id"]})
    return {"message": "Acquisto eliminato"}

# Accessories CRUD
@api_router.get("/accessories")
async def get_accessories(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.accessories.find({"user_id": current_user["id"]}):
        result.append({
            "id": str(doc["_id"]),
            "name": doc.get("name", ""),
            "category": doc.get("category", ""),
            "unit_cost": doc.get("unit_cost", 0),
            "stock_quantity": doc.get("stock_quantity", 0),
            "notes": doc.get("notes", "")
        })
    return result

@api_router.post("/accessories")
async def create_accessory(accessory: AccessoryCreate, current_user: dict = Depends(get_current_user)):
    doc = {
        "user_id": current_user["id"],
        "name": accessory.name,
        "category": accessory.category,
        "unit_cost": accessory.unit_cost,
        "stock_quantity": accessory.stock_quantity,
        "notes": accessory.notes,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.accessories.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc

@api_router.put("/accessories/{accessory_id}")
async def update_accessory(accessory_id: str, accessory: AccessoryUpdate, current_user: dict = Depends(get_current_user)):
    update_data = {k: v for k, v in accessory.model_dump().items() if v is not None}
    await db.accessories.update_one({"_id": ObjectId(accessory_id), "user_id": current_user["id"]}, {"$set": update_data})
    return {"message": "Accessorio aggiornato"}

@api_router.delete("/accessories/{accessory_id}")
async def delete_accessory(accessory_id: str, current_user: dict = Depends(get_current_user)):
    await db.accessories.delete_one({"_id": ObjectId(accessory_id), "user_id": current_user["id"]})
    return {"message": "Accessorio eliminato"}

# ==== Categorie Accessori personalizzabili ====
DEFAULT_ACC_CATEGORIES = ["gancetto", "magnete", "packaging", "altro"]

class AccessoryCategoryCreate(BaseModel):
    name: str

@api_router.get("/accessory-categories")
async def get_accessory_categories(current_user: dict = Depends(get_current_user)):
    """Restituisce le categorie accessori dell'utente. Se vuoto, restituisce i default."""
    cats = []
    async for doc in db.accessory_categories.find({"user_id": current_user["id"]}).sort("name", 1):
        cats.append(doc.get("name", ""))
    return cats or DEFAULT_ACC_CATEGORIES

@api_router.post("/accessory-categories")
async def add_accessory_category(cat: AccessoryCategoryCreate, current_user: dict = Depends(get_current_user)):
    name = cat.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome non valido")
    # Se l'utente non ha ancora alcuna categoria, copia i default + la nuova
    exists = await db.accessory_categories.count_documents({"user_id": current_user["id"]})
    if exists == 0:
        for d in DEFAULT_ACC_CATEGORIES:
            await db.accessory_categories.insert_one({"user_id": current_user["id"], "name": d})
    # Evita duplicati
    dup = await db.accessory_categories.find_one({"user_id": current_user["id"], "name": name})
    if not dup:
        await db.accessory_categories.insert_one({"user_id": current_user["id"], "name": name})
    return {"message": "Categoria aggiunta", "name": name}

@api_router.delete("/accessory-categories/{name}")
async def delete_accessory_category(name: str, current_user: dict = Depends(get_current_user)):
    # Se utente non ha mai personalizzato, materializza i default per poter cancellare
    exists = await db.accessory_categories.count_documents({"user_id": current_user["id"]})
    if exists == 0:
        for d in DEFAULT_ACC_CATEGORIES:
            await db.accessory_categories.insert_one({"user_id": current_user["id"], "name": d})
    await db.accessory_categories.delete_one({"user_id": current_user["id"], "name": name})
    return {"message": "Categoria rimossa"}

# ==================== ATTREZZATURE (Equipment) 3D ====================
# Attrezzature ammortizzate a tempo (es. Bambu Lab AMS, piani texturati, ecc.)
class EquipmentCreate(BaseModel):
    name: str
    brand: str = ""
    price: float = 0
    life_hours: float = 0
    notes: str = ""

class EquipmentUpdate(BaseModel):
    name: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    life_hours: Optional[float] = None
    notes: Optional[str] = None

def _serialize_equipment(doc: dict) -> dict:
    price = float(doc.get("price", 0) or 0)
    life = float(doc.get("life_hours", 0) or 0)
    per_hour = round(price / life, 4) if life > 0 else 0
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "brand": doc.get("brand", ""),
        "price": price,
        "life_hours": life,
        "amortization_per_hour": per_hour,
        "notes": doc.get("notes", ""),
        "created_at": doc.get("created_at", ""),
    }

@api_router.get("/equipment")
async def list_equipment(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.equipment.find({"user_id": current_user["id"]}).sort("name", 1):
        result.append(_serialize_equipment(doc))
    return result

@api_router.post("/equipment")
async def create_equipment(eq: EquipmentCreate, current_user: dict = Depends(get_current_user)):
    doc = eq.model_dump()
    doc["user_id"] = current_user["id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.equipment.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_equipment(doc)

@api_router.put("/equipment/{eq_id}")
async def update_equipment(eq_id: str, eq: EquipmentUpdate, current_user: dict = Depends(get_current_user)):
    upd = {k: v for k, v in eq.model_dump().items() if v is not None}
    if not upd:
        raise HTTPException(status_code=400, detail="Nessun campo da aggiornare")
    await db.equipment.update_one({"_id": ObjectId(eq_id), "user_id": current_user["id"]}, {"$set": upd})
    d = await db.equipment.find_one({"_id": ObjectId(eq_id), "user_id": current_user["id"]})
    if not d:
        raise HTTPException(status_code=404, detail="Attrezzatura non trovata")
    return _serialize_equipment(d)

@api_router.delete("/equipment/{eq_id}")
async def delete_equipment(eq_id: str, current_user: dict = Depends(get_current_user)):
    await db.equipment.delete_one({"_id": ObjectId(eq_id), "user_id": current_user["id"]})
    return {"message": "Attrezzatura eliminata"}

# Print Calculator
@api_router.post("/calculate")
async def calculate_print(calc: PrintCalculationCreate, current_user: dict = Depends(get_current_user)):
    printer = await db.printers.find_one({"_id": ObjectId(calc.printer_id), "user_id": current_user["id"]})
    if not printer:
        raise HTTPException(status_code=404, detail="Stampante non trovata")
    
    # Handle multicolor filaments or legacy single filament
    filament_list = calc.filaments if calc.filaments else []
    if not filament_list and calc.filament_id and calc.grams_used:
        filament_list = [FilamentUsage(filament_id=calc.filament_id, grams_used=calc.grams_used)]
    
    if not filament_list:
        raise HTTPException(status_code=400, detail="Nessun filamento selezionato")
    
    # Calculate material cost for all filaments
    material_cost = 0
    filaments_details = []
    total_grams = 0
    
    for f_usage in filament_list:
        filament = await db.filaments.find_one({"_id": ObjectId(f_usage.filament_id), "user_id": current_user["id"]})
        if filament:
            cost = f_usage.grams_used * filament.get("cost_per_gram", 0)
            material_cost += cost
            total_grams += f_usage.grams_used
            filaments_details.append({
                "filament_id": f_usage.filament_id,
                "material_type": filament.get("material_type", ""),
                "color": filament.get("color", ""),
                "brand": filament.get("brand", ""),
                "color_hex": filament.get("color_hex", "#FFFFFF"),
                "color_hex2": filament.get("color_hex2", ""),
                "finish": filament.get("finish", "normale"),
                "variant": filament.get("variant", ""),
                "grams_used": f_usage.grams_used,
                "cost_per_gram": filament.get("cost_per_gram", 0),
                "total": round(cost, 2)
            })
    
    electricity_cost = calc.print_time_hours * printer.get("electricity_cost_per_hour", 0)
    depreciation_cost = calc.print_time_hours * printer.get("depreciation_per_hour", 0)

    # ===== Manutenzione (costo orario) - Pro feature =====
    maint_per_hour = calc.maintenance_cost_per_hour if calc.maintenance_cost_per_hour is not None else printer.get("maintenance_cost_per_hour", 0)
    maintenance_cost = calc.print_time_hours * max(0.0, float(maint_per_hour or 0))

    # Calculate accessories cost
    accessories_cost = 0
    accessories_details = []
    for acc_usage in calc.accessories:
        acc = await db.accessories.find_one({"_id": ObjectId(acc_usage.accessory_id), "user_id": current_user["id"]})
        if acc:
            cost = acc.get("unit_cost", 0) * acc_usage.quantity
            accessories_cost += cost
            accessories_details.append({
                "name": acc.get("name", ""),
                "quantity": acc_usage.quantity,
                "unit_cost": acc.get("unit_cost", 0),
                "total": cost
            })

    # ===== Attrezzature (Equipment) - Ammortamento orario =====
    equipment_cost = 0
    equipment_details = []
    for eq_usage in (calc.equipment or []):
        eq = await db.equipment.find_one({"_id": ObjectId(eq_usage.equipment_id), "user_id": current_user["id"]})
        if eq:
            price = float(eq.get("price", 0) or 0)
            life = float(eq.get("life_hours", 0) or 0)
            per_hour = (price / life) if life > 0 else float(eq.get("amortization_per_hour", 0) or 0)
            hours = float(eq_usage.hours or 0)
            cost = per_hour * hours
            equipment_cost += cost
            equipment_details.append({
                "equipment_id": str(eq["_id"]),
                "name": eq.get("name", ""),
                "hours": hours,
                "per_hour": round(per_hour, 4),
                "total": round(cost, 2),
            })

    production_cost = material_cost + electricity_cost + depreciation_cost + maintenance_cost + accessories_cost + equipment_cost
    labor_cost = calc.labor_hours * 15  # 15€/hour labor
    design_cost = calc.design_hours * 20  # 20€/hour design
    total_cost_raw = production_cost + labor_cost + design_cost

    # ===== Yield Rate / Tasso fallimento - Pro feature =====
    # Se yield_rate=85%, ogni stampa "buona" assorbe il costo delle stampe fallite.
    # Costo effettivo = costo_teorico / (yield_rate / 100)
    yield_rate = max(1.0, min(100.0, float(calc.yield_rate or 100)))
    yield_factor = yield_rate / 100.0
    yield_extra_cost = round(total_cost_raw / yield_factor - total_cost_raw, 2) if yield_factor < 1.0 else 0
    total_cost = total_cost_raw / yield_factor

    # Calculate per-unit cost if quantity > 1
    quantity = max(1, calc.quantity)

    # ===== Extra costs (Cricut, ecc.) =====
    extra_costs = max(0.0, float(calc.extra_costs or 0))
    apply_margin_to_extras = bool(calc.apply_margin_to_extras)

    # Se apply_margin_to_extras: extra concorre al costo su cui calcolare margine
    # Altrimenti: extra viene aggiunto dopo (pass-through al cliente, no markup)
    cost_for_margin = total_cost + (extra_costs if apply_margin_to_extras else 0)
    cost_per_unit_for_margin = cost_for_margin / quantity

    # Il total_cost mostrato all'utente include SEMPRE gli extra
    total_cost = total_cost + extra_costs
    cost_per_unit = total_cost / quantity

    # Use manual price or calculate from margin
    if calc.manual_price is not None and calc.manual_price > 0:
        sale_price_per_unit = calc.manual_price
        sale_price_total = calc.manual_price * quantity
        # In manual mode: se non applichiamo margin agli extra, li sommiamo al prezzo finale
        if not apply_margin_to_extras and extra_costs > 0:
            sale_price_total += extra_costs
            sale_price_per_unit = sale_price_total / quantity
        margin_percent = ((sale_price_per_unit - cost_per_unit) / cost_per_unit * 100) if cost_per_unit > 0 else 0
    else:
        sale_price_per_unit_prod = cost_per_unit_for_margin * (1 + calc.margin_percent / 100)
        sale_price_total = sale_price_per_unit_prod * quantity
        # Se non si applica il margine agli extra, aggiungili al prezzo totale come pass-through
        if not apply_margin_to_extras and extra_costs > 0:
            sale_price_total += extra_costs
        sale_price_per_unit = sale_price_total / quantity
        margin_percent = calc.margin_percent

    net_profit_per_unit = sale_price_per_unit - cost_per_unit
    net_profit_total = net_profit_per_unit * quantity

    # ===== IVA - Pro feature =====
    vat_rate = max(0.0, float(calc.vat_rate or 0))
    vat_amount_per_unit = round(sale_price_per_unit * vat_rate / 100, 2)
    vat_amount_total = round(sale_price_total * vat_rate / 100, 2)
    price_with_vat_per_unit = round(sale_price_per_unit + vat_amount_per_unit, 2)
    price_with_vat_total = round(sale_price_total + vat_amount_total, 2)

    return {
        "material_cost": round(material_cost, 2),
        "filaments_details": filaments_details,
        "total_grams": round(total_grams, 2),
        "electricity_cost": round(electricity_cost, 2),
        "depreciation_cost": round(depreciation_cost, 2),
        "maintenance_cost": round(maintenance_cost, 2),
        "accessories_cost": round(accessories_cost, 2),
        "accessories_details": accessories_details,
        "equipment_cost": round(equipment_cost, 2),
        "equipment_details": equipment_details,
        "extra_costs": round(extra_costs, 2),
        "apply_margin_to_extras": apply_margin_to_extras,
        "production_cost": round(production_cost, 2),
        "labor_cost": round(labor_cost, 2),
        "design_cost": round(design_cost, 2),
        "yield_rate": yield_rate,
        "yield_extra_cost": yield_extra_cost,
        "total_cost": round(total_cost, 2),
        "quantity": quantity,
        "cost_per_unit": round(cost_per_unit, 2),
        "sale_price_per_unit": round(sale_price_per_unit, 2),
        "sale_price_total": round(sale_price_total, 2),
        "net_profit_per_unit": round(net_profit_per_unit, 2),
        "net_profit_total": round(net_profit_total, 2),
        "margin_percent": round(margin_percent, 1),
        "vat_rate": vat_rate,
        "vat_amount_per_unit": vat_amount_per_unit,
        "vat_amount_total": vat_amount_total,
        "price_with_vat_per_unit": price_with_vat_per_unit,
        "price_with_vat_total": price_with_vat_total,
        # Legacy fields for compatibility
        "sale_price": round(sale_price_total, 2),
        "net_profit": round(net_profit_total, 2)
    }

# ========== CRICUT / PLOTTER DA TAGLIO ==========
CRICUT_UNITS = ["m2", "cm2", "metri_lineari", "fogli", "pezzi"]
CRICUT_MATERIAL_CATEGORIES = [
    "Vinile adesivo", "Vinile removibile", "HTV", "Transfer Tape", "Cartoncino",
    "Carta adesiva", "Infusible Ink", "Acetato", "Magnetico", "EVA", "Feltro", "Personalizzato"
]
CRICUT_CONSUMABLE_TYPES = ["Lama", "Tappetino", "Penna", "Punta", "Rullo", "Foglio protettivo", "Personalizzato"]

class CricutMaterialCreate(BaseModel):
    name: str
    category: str = "Personalizzato"
    brand: str = ""
    color: str = ""
    color_hex: str = "#FFFFFF"
    supplier: str = ""
    purchase_price: float = 0.0
    purchase_qty: float = 1.0
    unit_of_measure: str = "fogli"  # m2, cm2, metri_lineari, fogli, pezzi
    waste_percent: float = 10.0
    notes: str = ""
    remaining_qty: Optional[float] = None
    low_stock_threshold: float = 0.0

class CricutMaterialUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    color_hex: Optional[str] = None
    supplier: Optional[str] = None
    purchase_price: Optional[float] = None
    purchase_qty: Optional[float] = None
    unit_of_measure: Optional[str] = None
    waste_percent: Optional[float] = None
    notes: Optional[str] = None
    remaining_qty: Optional[float] = None
    low_stock_threshold: Optional[float] = None

def _cricut_material_unit_cost(price: float, qty: float) -> float:
    return round(price / qty, 4) if qty and qty > 0 else 0.0

def _serialize_cricut_material(doc):
    price = float(doc.get("purchase_price", 0) or 0)
    qty = float(doc.get("purchase_qty", 1) or 1)
    remaining = doc.get("remaining_qty")
    if remaining is None:
        remaining = qty
    threshold = float(doc.get("low_stock_threshold", 0) or 0)
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "category": doc.get("category", "Personalizzato"),
        "brand": doc.get("brand", ""),
        "color": doc.get("color", ""),
        "color_hex": doc.get("color_hex", "#FFFFFF"),
        "supplier": doc.get("supplier", ""),
        "purchase_price": price,
        "purchase_qty": qty,
        "unit_of_measure": doc.get("unit_of_measure", "fogli"),
        "unit_cost": _cricut_material_unit_cost(price, qty),
        "waste_percent": float(doc.get("waste_percent", 10) or 0),
        "notes": doc.get("notes", ""),
        "remaining_qty": remaining,
        "low_stock_threshold": threshold,
        "low_stock": bool(threshold > 0 and remaining <= threshold),
    }

@api_router.get("/cricut/materials")
async def get_cricut_materials(current_user: dict = Depends(get_current_user)):
    return [_serialize_cricut_material(d) async for d in db.cricut_materials.find({"user_id": current_user["id"]}).sort("name", 1)]

@api_router.post("/cricut/materials")
async def create_cricut_material(m: CricutMaterialCreate, current_user: dict = Depends(get_current_user)):
    doc = m.model_dump()
    doc["user_id"] = current_user["id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    if doc.get("remaining_qty") is None:
        doc["remaining_qty"] = doc.get("purchase_qty", 0)
    res = await db.cricut_materials.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_cricut_material(doc)

@api_router.put("/cricut/materials/{mid}")
async def update_cricut_material(mid: str, m: CricutMaterialUpdate, current_user: dict = Depends(get_current_user)):
    upd = {k: v for k, v in m.model_dump().items() if v is not None}
    await db.cricut_materials.update_one({"_id": ObjectId(mid), "user_id": current_user["id"]}, {"$set": upd})
    return {"message": "Materiale aggiornato"}

@api_router.delete("/cricut/materials/{mid}")
async def delete_cricut_material(mid: str, current_user: dict = Depends(get_current_user)):
    await db.cricut_materials.delete_one({"_id": ObjectId(mid), "user_id": current_user["id"]})
    return {"message": "Materiale eliminato"}

# ----- Macchine -----
class CricutMachineCreate(BaseModel):
    name: str
    brand: str = ""
    model: str = ""
    price: float = 0.0
    purchase_date: str = ""
    life_hours: float = 3000.0  # ore di vita utile (formula semplice)
    power_watts: float = 30.0
    electricity_cost_kwh: float = 0.30
    active: bool = True
    amortization_formula: str = "simple"  # "simple" | "fiscal"
    fiscal_years: float = 5.0
    monthly_hours: float = 20.0

class CricutMachineUpdate(BaseModel):
    name: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    price: Optional[float] = None
    purchase_date: Optional[str] = None
    life_hours: Optional[float] = None
    power_watts: Optional[float] = None
    electricity_cost_kwh: Optional[float] = None
    active: Optional[bool] = None
    amortization_formula: Optional[str] = None
    fiscal_years: Optional[float] = None
    monthly_hours: Optional[float] = None

def _cricut_hourly_amort(doc: dict) -> float:
    price = float(doc.get("price", 0) or 0)
    formula = doc.get("amortization_formula", "simple")
    if formula == "fiscal":
        years = float(doc.get("fiscal_years", 5) or 5)
        mh = float(doc.get("monthly_hours", 20) or 20)
        total = years * 12 * mh
    else:
        total = float(doc.get("life_hours", 3000) or 3000)
    return round(price / total, 4) if total > 0 else 0.0

def _serialize_cricut_machine(doc):
    hourly = _cricut_hourly_amort(doc)
    power_w = float(doc.get("power_watts", 0) or 0)
    elec_cost = float(doc.get("electricity_cost_kwh", 0) or 0)
    hourly_energy = round((power_w / 1000.0) * elec_cost, 4)
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "brand": doc.get("brand", ""),
        "model": doc.get("model", ""),
        "price": float(doc.get("price", 0) or 0),
        "purchase_date": doc.get("purchase_date", ""),
        "life_hours": float(doc.get("life_hours", 3000) or 3000),
        "power_watts": power_w,
        "electricity_cost_kwh": elec_cost,
        "active": bool(doc.get("active", True)),
        "amortization_formula": doc.get("amortization_formula", "simple"),
        "fiscal_years": float(doc.get("fiscal_years", 5) or 5),
        "monthly_hours": float(doc.get("monthly_hours", 20) or 20),
        "hourly_amortization": hourly,
        "hourly_energy_cost": hourly_energy,
    }

@api_router.get("/cricut/machines")
async def get_cricut_machines(current_user: dict = Depends(get_current_user)):
    return [_serialize_cricut_machine(d) async for d in db.cricut_machines.find({"user_id": current_user["id"]}).sort("name", 1)]

@api_router.post("/cricut/machines")
async def create_cricut_machine(m: CricutMachineCreate, current_user: dict = Depends(get_current_user)):
    doc = m.model_dump()
    doc["user_id"] = current_user["id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.cricut_machines.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_cricut_machine(doc)

@api_router.put("/cricut/machines/{mid}")
async def update_cricut_machine(mid: str, m: CricutMachineUpdate, current_user: dict = Depends(get_current_user)):
    upd = {k: v for k, v in m.model_dump().items() if v is not None}
    await db.cricut_machines.update_one({"_id": ObjectId(mid), "user_id": current_user["id"]}, {"$set": upd})
    return {"message": "Macchina aggiornata"}

@api_router.delete("/cricut/machines/{mid}")
async def delete_cricut_machine(mid: str, current_user: dict = Depends(get_current_user)):
    await db.cricut_machines.delete_one({"_id": ObjectId(mid), "user_id": current_user["id"]})
    return {"message": "Macchina eliminata"}

# ----- Consumabili -----
class CricutConsumableCreate(BaseModel):
    name: str
    type: str = "Lama"  # tipo
    price: float = 0.0
    life_uses: float = 100.0  # numero lavorazioni prima di sostituire
    notes: str = ""

class CricutConsumableUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    price: Optional[float] = None
    life_uses: Optional[float] = None
    notes: Optional[str] = None

def _serialize_cricut_consumable(doc):
    price = float(doc.get("price", 0) or 0)
    life = float(doc.get("life_uses", 1) or 1)
    return {
        "id": str(doc["_id"]),
        "name": doc.get("name", ""),
        "type": doc.get("type", "Lama"),
        "price": price,
        "life_uses": life,
        "cost_per_use": round(price / life, 4) if life > 0 else 0.0,
        "notes": doc.get("notes", ""),
    }

@api_router.get("/cricut/consumables")
async def get_cricut_consumables(current_user: dict = Depends(get_current_user)):
    return [_serialize_cricut_consumable(d) async for d in db.cricut_consumables.find({"user_id": current_user["id"]}).sort("type", 1)]

@api_router.post("/cricut/consumables")
async def create_cricut_consumable(c: CricutConsumableCreate, current_user: dict = Depends(get_current_user)):
    doc = c.model_dump()
    doc["user_id"] = current_user["id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.cricut_consumables.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_cricut_consumable(doc)

@api_router.put("/cricut/consumables/{cid}")
async def update_cricut_consumable(cid: str, c: CricutConsumableUpdate, current_user: dict = Depends(get_current_user)):
    upd = {k: v for k, v in c.model_dump().items() if v is not None}
    await db.cricut_consumables.update_one({"_id": ObjectId(cid), "user_id": current_user["id"]}, {"$set": upd})
    return {"message": "Consumabile aggiornato"}

@api_router.delete("/cricut/consumables/{cid}")
async def delete_cricut_consumable(cid: str, current_user: dict = Depends(get_current_user)):
    await db.cricut_consumables.delete_one({"_id": ObjectId(cid), "user_id": current_user["id"]})
    return {"message": "Consumabile eliminato"}

@api_router.get("/cricut/meta")
async def get_cricut_meta():
    return {
        "units": CRICUT_UNITS,
        "material_categories": CRICUT_MATERIAL_CATEGORIES,
        "consumable_types": CRICUT_CONSUMABLE_TYPES,
    }

# ----- Progetti / Preventivi Cricut -----
class CricutConsumableUsage(BaseModel):
    consumable_id: str
    uses: float = 1.0

class CricutExtraMaterial(BaseModel):
    material_id: str
    qty: float = 0.0

class CricutProjectCreate(BaseModel):
    name: str
    client: str = ""
    category: str = ""
    date: str = ""
    notes: str = ""
    # Materiale principale
    material_id: str = ""
    material_qty: float = 0.0
    material_dimensions: str = ""
    # Lavorazione (minuti)
    time_prep_min: float = 0
    time_cut_min: float = 0
    time_weeding_min: float = 0
    time_transfer_min: float = 0
    time_press_min: float = 0
    time_assembly_min: float = 0
    labor_rate_hour: float = 15.0
    # Macchina
    machine_id: str = ""
    machine_minutes: float = 0.0  # minuti di utilizzo macchina (in precedenza: machine_hours)
    # Consumabili
    consumables: List[CricutConsumableUsage] = []
    # Materiali extra
    extra_materials: List[CricutExtraMaterial] = []
    # Confezione (importi diretti in €)
    pkg_bag: float = 0
    pkg_box: float = 0
    pkg_cardstock: float = 0
    pkg_label: float = 0
    pkg_thank_card: float = 0
    pkg_ribbon: float = 0
    # Costi indiretti
    marketplace_fee_percent: float = 0
    payment_fee_percent: float = 0
    overhead_fixed: float = 0
    vat_percent: float = 0
    # Prezzo
    margin_percent: float = 50
    manual_sale_price: Optional[float] = None
    # Se True, questo preventivo appare nel dropdown del calcolatore 3D come "lavorazione Cricut"
    include_in_3d_calc: bool = False

class CricutProjectUpdate(CricutProjectCreate):
    name: Optional[str] = None
    labor_rate_hour: Optional[float] = None
    margin_percent: Optional[float] = None
    include_in_3d_calc: Optional[bool] = None

async def _compute_cricut_project(doc: dict, user_id: str) -> dict:
    """Ricalcola tutti i totali basandosi sui prezzi correnti di materiali/macchine/consumabili."""
    # Fetch mappings
    mat_ids = [doc.get("material_id")] + [e.get("material_id") for e in (doc.get("extra_materials") or [])]
    mat_ids = [ObjectId(i) for i in mat_ids if i]
    mat_map = {}
    if mat_ids:
        async for m in db.cricut_materials.find({"_id": {"$in": mat_ids}, "user_id": user_id}):
            mat_map[str(m["_id"])] = m

    cons_ids = [ObjectId(c.get("consumable_id")) for c in (doc.get("consumables") or []) if c.get("consumable_id")]
    cons_map = {}
    if cons_ids:
        async for c in db.cricut_consumables.find({"_id": {"$in": cons_ids}, "user_id": user_id}):
            cons_map[str(c["_id"])] = c

    machine = None
    mid = doc.get("machine_id")
    if mid:
        machine = await db.cricut_machines.find_one({"_id": ObjectId(mid), "user_id": user_id})

    # ---- Costo materiale principale ----
    def material_cost(material_doc, qty):
        if not material_doc or not qty:
            return 0.0, 0.0
        price = float(material_doc.get("purchase_price", 0) or 0)
        pqty = float(material_doc.get("purchase_qty", 1) or 1)
        unit = price / pqty if pqty > 0 else 0
        waste = float(material_doc.get("waste_percent", 0) or 0)
        cost_no_waste = unit * float(qty or 0)
        cost_with_waste = cost_no_waste * (1 + waste / 100.0)
        return cost_no_waste, cost_with_waste

    main_mat = mat_map.get(doc.get("material_id"))
    mcost_no_waste, mcost = material_cost(main_mat, doc.get("material_qty", 0))

    # ---- Extra materials ----
    extras_cost = 0.0
    extras_detail = []
    for e in (doc.get("extra_materials") or []):
        em = mat_map.get(e.get("material_id"))
        if not em:
            continue
        _, c = material_cost(em, e.get("qty", 0))
        extras_cost += c
        extras_detail.append({
            "material_id": e.get("material_id"),
            "name": em.get("name", ""),
            "qty": float(e.get("qty", 0) or 0),
            "cost": round(c, 4),
        })
    total_material_cost = mcost + extras_cost

    # ---- Lavorazione ----
    total_min = sum(float(doc.get(k, 0) or 0) for k in [
        "time_prep_min", "time_cut_min", "time_weeding_min",
        "time_transfer_min", "time_press_min", "time_assembly_min"
    ])
    total_hours = total_min / 60.0
    labor_rate = float(doc.get("labor_rate_hour", 15) or 0)
    labor_cost = total_hours * labor_rate

    # ---- Macchina ----
    machine_amort = 0.0
    machine_energy = 0.0
    machine_info = None
    if machine:
        machine_info = _serialize_cricut_machine(machine)
        # Retro-compat: se il doc ha ancora machine_hours (vecchi documenti), usalo
        if "machine_minutes" in doc and doc.get("machine_minutes") is not None:
            m_min = float(doc.get("machine_minutes", 0) or 0)
        else:
            m_min = float(doc.get("machine_hours", 0) or 0) * 60.0
        mh = m_min / 60.0  # converti in ore per ammortamento €/h
        machine_amort = machine_info["hourly_amortization"] * mh
        machine_energy = machine_info["hourly_energy_cost"] * mh

    # ---- Consumabili ----
    cons_cost = 0.0
    cons_detail = []
    for c in (doc.get("consumables") or []):
        cd = cons_map.get(c.get("consumable_id"))
        if not cd:
            continue
        price = float(cd.get("price", 0) or 0)
        life = float(cd.get("life_uses", 1) or 1)
        per_use = price / life if life > 0 else 0
        uses = float(c.get("uses", 1) or 0)
        cost = per_use * uses
        cons_cost += cost
        cons_detail.append({
            "consumable_id": c.get("consumable_id"),
            "name": cd.get("name", ""),
            "type": cd.get("type", ""),
            "uses": uses,
            "cost": round(cost, 4),
        })

    # ---- Confezione ----
    pkg_cost = sum(float(doc.get(k, 0) or 0) for k in [
        "pkg_bag", "pkg_box", "pkg_cardstock", "pkg_label", "pkg_thank_card", "pkg_ribbon"
    ])

    # ---- Produzione (prima costi indiretti) ----
    production_cost = total_material_cost + labor_cost + machine_amort + machine_energy + cons_cost + pkg_cost

    # ---- Prezzo di vendita ----
    margin = float(doc.get("margin_percent", 50) or 0)
    manual = doc.get("manual_sale_price")
    if manual is not None and float(manual or 0) > 0:
        recommended_price = float(manual)
    else:
        recommended_price = production_cost * (1 + margin / 100.0)

    # Costi indiretti (calcolati sul prezzo di vendita)
    mkt_fee_pct = float(doc.get("marketplace_fee_percent", 0) or 0)
    pay_fee_pct = float(doc.get("payment_fee_percent", 0) or 0)
    overhead = float(doc.get("overhead_fixed", 0) or 0)
    vat_pct = float(doc.get("vat_percent", 0) or 0)
    marketplace_cost = recommended_price * mkt_fee_pct / 100.0
    payment_cost = recommended_price * pay_fee_pct / 100.0
    vat_cost = recommended_price * vat_pct / 100.0
    indirect_total = marketplace_cost + payment_cost + overhead + vat_cost

    total_cost = production_cost + indirect_total
    net_profit = recommended_price - total_cost
    margin_actual = (net_profit / recommended_price * 100.0) if recommended_price > 0 else 0.0

    return {
        "id": str(doc["_id"]) if "_id" in doc else None,
        "name": doc.get("name", ""),
        "client": doc.get("client", ""),
        "category": doc.get("category", ""),
        "date": doc.get("date", ""),
        "notes": doc.get("notes", ""),
        "material_id": doc.get("material_id", ""),
        "material_qty": float(doc.get("material_qty", 0) or 0),
        "material_dimensions": doc.get("material_dimensions", ""),
        "material_name": (main_mat or {}).get("name", ""),
        "material_unit": (main_mat or {}).get("unit_of_measure", ""),
        "material_waste_percent": float((main_mat or {}).get("waste_percent", 0) or 0),
        "time_prep_min": float(doc.get("time_prep_min", 0) or 0),
        "time_cut_min": float(doc.get("time_cut_min", 0) or 0),
        "time_weeding_min": float(doc.get("time_weeding_min", 0) or 0),
        "time_transfer_min": float(doc.get("time_transfer_min", 0) or 0),
        "time_press_min": float(doc.get("time_press_min", 0) or 0),
        "time_assembly_min": float(doc.get("time_assembly_min", 0) or 0),
        "total_time_min": round(total_min, 2),
        "total_time_hours": round(total_hours, 4),
        "labor_rate_hour": labor_rate,
        "labor_cost": round(labor_cost, 4),
        "machine_id": doc.get("machine_id", ""),
        "machine_minutes": float(doc.get("machine_minutes") if doc.get("machine_minutes") is not None else float(doc.get("machine_hours", 0) or 0) * 60.0),
        "machine_name": (machine or {}).get("name", ""),
        "machine_amort_cost": round(machine_amort, 4),
        "machine_energy_cost": round(machine_energy, 4),
        "consumables": doc.get("consumables", []),
        "consumables_detail": cons_detail,
        "consumables_cost": round(cons_cost, 4),
        "extra_materials": doc.get("extra_materials", []),
        "extra_materials_detail": extras_detail,
        "extra_materials_cost": round(extras_cost, 4),
        "material_cost": round(mcost, 4),
        "material_cost_no_waste": round(mcost_no_waste, 4),
        "total_material_cost": round(total_material_cost, 4),
        "pkg_bag": float(doc.get("pkg_bag", 0) or 0),
        "pkg_box": float(doc.get("pkg_box", 0) or 0),
        "pkg_cardstock": float(doc.get("pkg_cardstock", 0) or 0),
        "pkg_label": float(doc.get("pkg_label", 0) or 0),
        "pkg_thank_card": float(doc.get("pkg_thank_card", 0) or 0),
        "pkg_ribbon": float(doc.get("pkg_ribbon", 0) or 0),
        "packaging_cost": round(pkg_cost, 4),
        "marketplace_fee_percent": mkt_fee_pct,
        "payment_fee_percent": pay_fee_pct,
        "overhead_fixed": overhead,
        "vat_percent": vat_pct,
        "marketplace_cost": round(marketplace_cost, 4),
        "payment_cost": round(payment_cost, 4),
        "vat_cost": round(vat_cost, 4),
        "overhead_cost": round(overhead, 4),
        "indirect_total": round(indirect_total, 4),
        "production_cost": round(production_cost, 4),
        "total_cost": round(total_cost, 4),
        "margin_percent": margin,
        "manual_sale_price": (float(manual) if manual is not None else None),
        "include_in_3d_calc": bool(doc.get("include_in_3d_calc", False)),
        "recommended_price": round(recommended_price, 2),
        "net_profit": round(net_profit, 2),
        "margin_actual": round(margin_actual, 2),
        "created_at": doc.get("created_at", ""),
    }

@api_router.get("/cricut/projects")
async def list_cricut_projects(current_user: dict = Depends(get_current_user)):
    result = []
    async for d in db.cricut_projects.find({"user_id": current_user["id"]}).sort("created_at", -1):
        result.append(await _compute_cricut_project(d, current_user["id"]))
    return result

@api_router.post("/cricut/projects")
async def create_cricut_project(p: CricutProjectCreate, current_user: dict = Depends(get_current_user)):
    doc = p.model_dump()
    doc["user_id"] = current_user["id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.cricut_projects.insert_one(doc)
    doc["_id"] = res.inserted_id
    return await _compute_cricut_project(doc, current_user["id"])

@api_router.get("/cricut/projects/{pid}")
async def get_cricut_project(pid: str, current_user: dict = Depends(get_current_user)):
    d = await db.cricut_projects.find_one({"_id": ObjectId(pid), "user_id": current_user["id"]})
    if not d:
        raise HTTPException(status_code=404, detail="Preventivo non trovato")
    return await _compute_cricut_project(d, current_user["id"])

@api_router.put("/cricut/projects/{pid}")
async def update_cricut_project(pid: str, p: CricutProjectUpdate, current_user: dict = Depends(get_current_user)):
    upd = {k: v for k, v in p.model_dump().items() if v is not None}
    await db.cricut_projects.update_one({"_id": ObjectId(pid), "user_id": current_user["id"]}, {"$set": upd})
    d = await db.cricut_projects.find_one({"_id": ObjectId(pid), "user_id": current_user["id"]})
    return await _compute_cricut_project(d, current_user["id"])

@api_router.delete("/cricut/projects/{pid}")
async def delete_cricut_project(pid: str, current_user: dict = Depends(get_current_user)):
    await db.cricut_projects.delete_one({"_id": ObjectId(pid), "user_id": current_user["id"]})
    return {"message": "Preventivo eliminato"}

@api_router.post("/cricut/projects/{pid}/duplicate")
async def duplicate_cricut_project(pid: str, current_user: dict = Depends(get_current_user)):
    orig = await db.cricut_projects.find_one({"_id": ObjectId(pid), "user_id": current_user["id"]})
    if not orig:
        raise HTTPException(status_code=404, detail="Preventivo non trovato")
    new_doc = {k: v for k, v in orig.items() if k != "_id"}
    new_doc["name"] = f"{orig.get('name', '')} (copia)"
    new_doc["created_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.cricut_projects.insert_one(new_doc)
    new_doc["_id"] = res.inserted_id
    return await _compute_cricut_project(new_doc, current_user["id"])

@api_router.get("/cricut/projects-for-3d")
async def cricut_projects_for_3d(current_user: dict = Depends(get_current_user)):
    """Lista compatta dei preventivi Cricut da usare come 'lavorazione' nel calcolatore 3D."""
    result = []
    async for d in db.cricut_projects.find(
        {"user_id": current_user["id"], "include_in_3d_calc": True}
    ).sort("name", 1):
        p = await _compute_cricut_project(d, current_user["id"])
        result.append({
            "id": p["id"],
            "name": p["name"],
            "category": p.get("category", ""),
            "total_cost": p["total_cost"],
            "recommended_price": p["recommended_price"],
        })
    return result

# Sales CRUD
@api_router.get("/sales")
async def get_sales(current_user: dict = Depends(get_current_user)):
    # Pre-load clients map per nome
    clients_map = {}
    async for c in db.clients.find({"user_id": current_user["id"]}):
        clients_map[str(c["_id"])] = c.get("name", "")
    categories_map = {str(c["_id"]): c.get("name", "") async for c in db.product_categories.find({"user_id": current_user["id"]})}
    result = []
    async for doc in db.sales.find({"user_id": current_user["id"]}).sort("date", -1):
        cid = doc.get("client_id", "") or ""
        result.append({
            "id": str(doc["_id"]),
            "date": doc.get("date", ""),
            "product_name": doc.get("product_name", ""),
            "material_type": doc.get("material_type", ""),
            "grams_used": doc.get("grams_used", 0),
            "print_time_hours": doc.get("print_time_hours", 0),
            "filament_cost": doc.get("filament_cost", 0),
            "electricity_cost": doc.get("electricity_cost", 0),
            "depreciation_cost": doc.get("depreciation_cost", 0),
            "accessories_cost": doc.get("accessories_cost", 0),
            "total_cost": doc.get("total_cost", 0),
            "sale_price": doc.get("sale_price", 0),
            "net_profit": doc.get("net_profit", 0),
            "quantity": doc.get("quantity", 1),
            "printer_id": doc.get("printer_id", ""),
            "filaments": doc.get("filaments", []),
            "accessories": doc.get("accessories", []),
            "labor_hours": doc.get("labor_hours", 0),
            "design_hours": doc.get("design_hours", 0),
            "paid": doc.get("paid", False),
            "batch_id": doc.get("batch_id"),
            "batch_index": doc.get("batch_index"),
            "batch_total": doc.get("batch_total"),
            "client_id": cid,
            "client_name": clients_map.get(cid, ""),
            "shipping_cost": doc.get("shipping_cost", 0),
            "source_module": doc.get("source_module", "3d"),
            "cricut_project_id": doc.get("cricut_project_id", ""),
            "category_id": doc.get("category_id", ""),
            "category_name": categories_map.get(doc.get("category_id", ""), "")
        })
    return result

# Product categories (per user)
class ProductCategoryIn(BaseModel):
    name: str
    color: str = "#F97316"

def _category_out(doc):
    return {"id": str(doc["_id"]), "name": doc.get("name", ""), "color": doc.get("color", "#F97316")}

@api_router.get("/product-categories")
async def get_product_categories(current_user: dict = Depends(get_current_user)):
    cats = [_category_out(d) async for d in db.product_categories.find({"user_id": current_user["id"]}).sort("name", 1)]
    counts = {r["_id"]: r["n"] async for r in db.sales.aggregate([
        {"$match": {"user_id": current_user["id"], "category_id": {"$in": [c["id"] for c in cats]}}},
        {"$group": {"_id": "$category_id", "n": {"$sum": 1}}}])}
    return [{**c, "sales_count": counts.get(c["id"], 0)} for c in cats]

async def _valid_category_id(uid: str, cat_id: Optional[str]) -> str:
    if not cat_id:
        return ""
    if not ObjectId.is_valid(cat_id) or not await db.product_categories.find_one({"_id": ObjectId(cat_id), "user_id": uid}):
        raise HTTPException(status_code=404, detail="Categoria non trovata")
    return cat_id

async def _check_category_name(uid: str, name: str, exclude_id: str = None):
    if name.lower() == "senza categoria":
        raise HTTPException(status_code=400, detail="Nome riservato, scegline un altro")
    q = {"user_id": uid, "name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}}
    if exclude_id:
        q["_id"] = {"$ne": ObjectId(exclude_id)}
    if await db.product_categories.find_one(q):
        raise HTTPException(status_code=400, detail="Esiste gia' una categoria con questo nome")

@api_router.post("/product-categories")
async def create_product_category(cat: ProductCategoryIn, current_user: dict = Depends(get_current_user)):
    name = cat.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome categoria obbligatorio")
    await _check_category_name(current_user["id"], name)
    doc = {"user_id": current_user["id"], "name": name, "color": cat.color, "created_at": datetime.now(timezone.utc).isoformat()}
    res = await db.product_categories.insert_one(doc)
    doc["_id"] = res.inserted_id
    return {**_category_out(doc), "sales_count": 0}

@api_router.put("/product-categories/{cat_id}")
async def update_product_category(cat_id: str, cat: ProductCategoryIn, current_user: dict = Depends(get_current_user)):
    if not ObjectId.is_valid(cat_id):
        raise HTTPException(status_code=400, detail="ID non valido")
    name = cat.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome categoria obbligatorio")
    await _check_category_name(current_user["id"], name, cat_id)
    res = await db.product_categories.update_one({"_id": ObjectId(cat_id), "user_id": current_user["id"]}, {"$set": {"name": name, "color": cat.color}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Categoria non trovata")
    return {"id": cat_id, "name": name, "color": cat.color}

@api_router.delete("/product-categories/{cat_id}")
async def delete_product_category(cat_id: str, current_user: dict = Depends(get_current_user)):
    if not ObjectId.is_valid(cat_id):
        raise HTTPException(status_code=400, detail="ID non valido")
    res = await db.product_categories.delete_one({"_id": ObjectId(cat_id), "user_id": current_user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Categoria non trovata")
    await db.sales.update_many({"user_id": current_user["id"], "category_id": cat_id}, {"$set": {"category_id": ""}})
    return {"message": "Categoria eliminata"}

@api_router.get("/sales/product-names")
async def get_product_names(current_user: dict = Depends(get_current_user)):
    rows = db.sales.aggregate([
        {"$match": {"user_id": current_user["id"], "product_name": {"$nin": ["", None]}}},
        {"$sort": {"created_at": -1}},
        {"$group": {"_id": "$product_name", "count": {"$sum": 1}, "category_id": {"$first": "$category_id"}, "last_date": {"$first": "$date"}}},
        {"$sort": {"count": -1}},
    ])
    return [{"name": r["_id"], "count": r["count"], "category_id": r.get("category_id") or "", "last_date": r.get("last_date", "")} async for r in rows]

class BulkSaleRename(BaseModel):
    product_names: List[str]
    new_name: Optional[str] = None
    category_id: Optional[str] = None

@api_router.post("/sales/bulk-rename")
async def bulk_rename_sales(req: BulkSaleRename, current_user: dict = Depends(get_current_user)):
    uid = current_user["id"]
    if not req.product_names:
        raise HTTPException(status_code=400, detail="Seleziona almeno un prodotto")
    update = {}
    if req.new_name is not None and req.new_name.strip():
        update["product_name"] = req.new_name.strip()
    if req.category_id is not None:
        if req.category_id:
            valid = ObjectId.is_valid(req.category_id) and await db.product_categories.find_one({"_id": ObjectId(req.category_id), "user_id": uid})
            if not valid:
                raise HTTPException(status_code=404, detail="Categoria non trovata")
        update["category_id"] = req.category_id
    if not update:
        raise HTTPException(status_code=400, detail="Indica un nuovo nome o una categoria")
    res = await db.sales.update_many({"user_id": uid, "product_name": {"$in": req.product_names}}, {"$set": update})
    return {"updated": res.modified_count, "matched": res.matched_count}

# Update sale payment status
class UpdatePaidRequest(BaseModel):
    paid: bool

@api_router.patch("/sales/{sale_id}/paid")
async def update_sale_paid(sale_id: str, request: UpdatePaidRequest, current_user: dict = Depends(get_current_user)):
    # First check if sale exists
    sale = await db.sales.find_one({"_id": ObjectId(sale_id), "user_id": current_user["id"]})
    if not sale:
        raise HTTPException(status_code=404, detail="Vendita non trovata")
    
    await db.sales.update_one(
        {"_id": ObjectId(sale_id), "user_id": current_user["id"]},
        {"$set": {"paid": request.paid}}
    )
    return {"message": "Stato pagamento aggiornato", "paid": request.paid}

# Update sale price/details
class UpdateSaleRequest(BaseModel):
    sale_price: Optional[float] = None
    product_name: Optional[str] = None
    client_id: Optional[str] = None
    accessories: Optional[List[AccessoryUsage]] = None
    shipping_cost: Optional[float] = None
    category_id: Optional[str] = None

@api_router.patch("/sales/{sale_id}")
async def update_sale(sale_id: str, request: UpdateSaleRequest, current_user: dict = Depends(get_current_user)):
    sale = await db.sales.find_one({"_id": ObjectId(sale_id), "user_id": current_user["id"]})
    if not sale:
        raise HTTPException(status_code=404, detail="Vendita non trovata")

    update_fields = {}
    if request.product_name is not None:
        update_fields["product_name"] = request.product_name
    if request.client_id is not None:
        update_fields["client_id"] = request.client_id
    if request.category_id is not None:
        update_fields["category_id"] = await _valid_category_id(current_user["id"], request.category_id)

    # Ricalcola accessory_cost se accessori cambiati
    new_accessory_cost = None
    if request.accessories is not None:
        # Restore old accessory stock first
        for usage in sale.get("accessories", []):
            if usage.get("accessory_id"):
                try:
                    await db.accessories.update_one(
                        {"_id": ObjectId(usage["accessory_id"]), "user_id": current_user["id"]},
                        {"$inc": {"stock_quantity": usage.get("quantity", 0)}}
                    )
                except Exception:
                    pass
        # Charge new stock and compute cost
        accessory_cost = 0
        new_acc_list = []
        for usage in request.accessories:
            acc = await db.accessories.find_one({"_id": ObjectId(usage.accessory_id), "user_id": current_user["id"]})
            if not acc:
                continue
            accessory_cost += acc.get("unit_cost", 0) * usage.quantity
            try:
                await db.accessories.update_one(
                    {"_id": ObjectId(usage.accessory_id), "user_id": current_user["id"]},
                    {"$inc": {"stock_quantity": -usage.quantity}}
                )
            except Exception:
                pass
            new_acc_list.append({
                "accessory_id": usage.accessory_id,
                "accessory_name": acc.get("name", ""),
                "category": acc.get("category", ""),
                "quantity": usage.quantity,
                "unit_cost": acc.get("unit_cost", 0),
                "total_cost": round(acc.get("unit_cost", 0) * usage.quantity, 2)
            })
        update_fields["accessories"] = new_acc_list
        new_accessory_cost = round(accessory_cost, 2)
        update_fields["accessory_cost"] = new_accessory_cost

    # Spese di spedizione
    new_shipping = sale.get("shipping_cost", 0)
    if request.shipping_cost is not None:
        new_shipping = max(0.0, float(request.shipping_cost))
        update_fields["shipping_cost"] = new_shipping

    # Ricalcola total_cost e net_profit se accessori o spedizione cambiati
    base_cost = sale.get("filament_cost", 0) + sale.get("electricity_cost", 0) + sale.get("depreciation_cost", 0) + sale.get("labor_cost", 0) + sale.get("design_cost", 0)
    accessory_cost_final = new_accessory_cost if new_accessory_cost is not None else sale.get("accessory_cost", 0)
    new_total = round(base_cost + accessory_cost_final + new_shipping, 2)
    if request.accessories is not None or request.shipping_cost is not None:
        update_fields["total_cost"] = new_total

    # Sale price + ricalcolo net_profit
    sale_price = sale.get("sale_price", 0)
    if request.sale_price is not None:
        update_fields["sale_price"] = request.sale_price
        sale_price = request.sale_price
    if "sale_price" in update_fields or "total_cost" in update_fields:
        update_fields["net_profit"] = round(sale_price - new_total, 2)

    if update_fields:
        await db.sales.update_one(
            {"_id": ObjectId(sale_id), "user_id": current_user["id"]},
            {"$set": update_fields}
        )
    return {"message": "Vendita aggiornata"}

# Get recent sales for copy feature
@api_router.get("/sales/recent")
async def get_recent_sales(current_user: dict = Depends(get_current_user), limit: int = 10):
    result, seen_batches = [], set()
    async for doc in db.sales.find({"user_id": current_user["id"]}).sort("created_at", -1).limit(limit * 10):
        if len(result) >= limit:
            break
        if doc.get("batch_id"):
            if doc["batch_id"] in seen_batches:
                continue
            seen_batches.add(doc["batch_id"])
        result.append({
            "id": str(doc["_id"]),
            "date": doc.get("date", ""),
            "product_name": doc.get("product_name", ""),
            "material_type": doc.get("material_type", ""),
            "grams_used": doc.get("grams_used", 0),
            "print_time_hours": doc.get("print_time_hours", 0),
            "sale_price": doc.get("sale_price", 0),
            "quantity": doc.get("quantity", 1),
            "printer_id": doc.get("printer_id", ""),
            "filaments": doc.get("filaments", []),
            "accessories": doc.get("accessories", []),
            "labor_hours": doc.get("labor_hours", 0),
            "design_hours": doc.get("design_hours", 0),
            "client_id": doc.get("client_id", ""),
            "client_name": doc.get("client_name", ""),
            "batch_total": doc.get("batch_total"),
            "category_id": doc.get("category_id", "")
        })
    return result

@api_router.post("/sales")
async def create_sale(sale: SaleCreate, current_user: dict = Depends(get_current_user)):
    is_3d = sale.source_module not in ("cricut", "manuale")
    category_id = await _valid_category_id(current_user["id"], sale.category_id)
    printer = {}
    if sale.printer_id:
        if not ObjectId.is_valid(sale.printer_id):
            raise HTTPException(status_code=400, detail="Stampante non valida")
        printer = await db.printers.find_one({"_id": ObjectId(sale.printer_id), "user_id": current_user["id"]})
        if not printer:
            raise HTTPException(status_code=404, detail="Stampante non trovata")
    elif is_3d:
        raise HTTPException(status_code=400, detail="Seleziona una stampante")
    
    # Handle multicolor filaments or legacy single filament
    filament_list = sale.filaments if sale.filaments else []
    if not filament_list and sale.filament_id and sale.grams_used:
        filament_list = [FilamentUsage(filament_id=sale.filament_id, grams_used=sale.grams_used)]
    
    if not filament_list and is_3d:
        raise HTTPException(status_code=400, detail="Nessun filamento selezionato")
    
    # Calculate material cost and decrement stock for all filaments
    material_cost = 0
    total_grams = 0
    material_types = []
    
    for f_usage in filament_list:
        filament = await db.filaments.find_one({"_id": ObjectId(f_usage.filament_id), "user_id": current_user["id"]})
        if filament:
            material_cost += f_usage.grams_used * filament.get("cost_per_gram", 0)
            total_grams += f_usage.grams_used
            material_types.append(f"{filament.get('material_type', '')} {filament.get('color', '')}")
            # Decrement filament remaining grams
            await db.filaments.update_one(
                {"_id": ObjectId(f_usage.filament_id)},
                {"$inc": {"remaining_grams": -f_usage.grams_used}}
            )
    
    electricity_cost = sale.print_time_hours * printer.get("electricity_cost_per_hour", 0)
    depreciation_cost = sale.print_time_hours * printer.get("depreciation_per_hour", 0)
    labor_cost = sale.labor_hours * 15
    design_cost = sale.design_hours * 20
    
    # Calculate accessories cost
    accessories_cost = 0
    for acc_usage in sale.accessories:
        acc = await db.accessories.find_one({"_id": ObjectId(acc_usage.accessory_id), "user_id": current_user["id"]})
        if acc:
            accessories_cost += acc.get("unit_cost", 0) * acc_usage.quantity
            # Decrement stock
            await db.accessories.update_one(
                {"_id": ObjectId(acc_usage.accessory_id)},
                {"$inc": {"stock_quantity": -acc_usage.quantity}}
            )
    
    cricut_cost = 0.0
    if sale.source_module == "cricut" and sale.cricut_project_id and ObjectId.is_valid(sale.cricut_project_id):
        project = await db.cricut_projects.find_one({"_id": ObjectId(sale.cricut_project_id), "user_id": current_user["id"]})
        if project:
            cricut_cost = float((await _compute_cricut_project(project, current_user["id"])).get("total_cost", 0) or 0) * max(1, sale.quantity)
    total_cost = material_cost + electricity_cost + depreciation_cost + labor_cost + design_cost + accessories_cost + cricut_cost
    if sale.total_cost_override is not None and sale.total_cost_override >= 0:
        total_cost = float(sale.total_cost_override)
    # Spese di spedizione: applicate al batch intero, non per unita'
    shipping_cost = max(0.0, float(getattr(sale, "shipping_cost", 0) or 0))
    total_cost += shipping_cost
    
    # Store filaments data for copy feature
    filaments_data = [{"filament_id": f.filament_id, "grams_used": f.grams_used} for f in filament_list]
    accessories_data = [{"accessory_id": a.accessory_id, "quantity": a.quantity} for a in sale.accessories]
    
    quantity = max(1, sale.quantity)
    
    # Per-unit costs
    cost_per_unit = round(total_cost / quantity, 2)
    price_per_unit = round(sale.sale_price / quantity, 2)
    profit_per_unit = round(price_per_unit - cost_per_unit, 2)
    grams_per_unit = round(total_grams / quantity, 2)
    
    # Generate a batch_id to group items from the same print run
    batch_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "_" + str(ObjectId())[:6]
    
    # Create individual rows for each unit
    created_docs = []
    for i in range(quantity):
        doc = {
            "user_id": current_user["id"],
            "date": sale.date,
            "product_name": sale.product_name,
            "material_type": " + ".join(material_types) if material_types else "",
            "grams_used": grams_per_unit,
            "print_time_hours": sale.print_time_hours,
            "printer_id": sale.printer_id,
            "filaments": filaments_data,
            "accessories": accessories_data,
            "labor_hours": sale.labor_hours,
            "design_hours": sale.design_hours,
            "quantity": 1,
            "batch_id": batch_id,
            "batch_total": quantity,
            "batch_index": i + 1,
            "filament_cost": round(material_cost / quantity, 2),
            "electricity_cost": round(electricity_cost / quantity, 2),
            "depreciation_cost": round(depreciation_cost / quantity, 2),
            "accessories_cost": round(accessories_cost / quantity, 2),
            "total_cost": cost_per_unit,
            "sale_price": price_per_unit,
            "net_profit": profit_per_unit,
            "paid": False,
            "client_id": sale.client_id or "",
            "shipping_cost": round(shipping_cost / quantity, 2),
            "source_module": sale.source_module if sale.source_module in ("3d", "cricut", "manuale") else "3d",
            "category_id": category_id,
            "cricut_project_id": sale.cricut_project_id or "",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        result = await db.sales.insert_one(doc)
        doc["id"] = str(result.inserted_id)
        doc.pop("_id", None)
        created_docs.append(doc)
    
    return {"items": created_docs, "count": quantity, "batch_id": batch_id}

@api_router.delete("/sales/{sale_id}")
async def delete_sale(sale_id: str, current_user: dict = Depends(get_current_user)):
    await db.sales.delete_one({"_id": ObjectId(sale_id), "user_id": current_user["id"]})
    return {"message": "Vendita eliminata"}

# Dashboard Stats
@api_router.get("/dashboard/stats")
async def get_dashboard_stats(current_user: dict = Depends(get_current_user)):
    sales = await db.sales.find({"user_id": current_user["id"]}).to_list(10000)
    purchases = await db.purchases.find({"user_id": current_user["id"]}).to_list(10000)
    
    total_sales = sum(s.get("sale_price", 0) for s in sales)
    total_profit = sum(s.get("net_profit", 0) for s in sales)
    total_grams = sum(s.get("grams_used", 0) for s in sales)
    total_hours = sum(s.get("print_time_hours", 0) / max(1, s.get("batch_total", 1) or 1) for s in sales)
    total_purchases = sum(p.get("price_total", 0) for p in purchases)
    
    avg_margin = 0
    if sales and total_sales > 0:
        avg_margin = (total_profit / total_sales) * 100
    
    # Most profitable product
    product_profits = {}
    for s in sales:
        name = s.get("product_name", "Sconosciuto")
        product_profits[name] = product_profits.get(name, 0) + s.get("net_profit", 0)
    most_profitable = max(product_profits, key=product_profits.get) if product_profits else "N/A"
    
    # Monthly data for charts
    monthly_data = {}
    for s in sales:
        month = s.get("date", "")[:7]  # YYYY-MM
        if month not in monthly_data:
            monthly_data[month] = {"revenue": 0, "profit": 0, "grams": 0}
        monthly_data[month]["revenue"] += s.get("sale_price", 0)
        monthly_data[month]["profit"] += s.get("net_profit", 0)
        monthly_data[month]["grams"] += s.get("grams_used", 0)
    
    chart_data = [{"month": k, **v} for k, v in sorted(monthly_data.items())]
    
    # Top products
    top_products = sorted(product_profits.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Low stock alerts
    filaments = await db.filaments.find({"user_id": current_user["id"]}).to_list(1000)
    low_stock_filaments = []
    for f in filaments:
        remaining = f.get("remaining_grams", f.get("spool_weight_g", 0))
        if remaining < 200 and not f.get("low_stock_muted"):
            low_stock_filaments.append({
                "id": str(f["_id"]),
                "material_type": f.get("material_type", ""),
                "color": f.get("color", ""),
                "brand": f.get("brand", ""),
                "remaining_grams": remaining
            })
    
    # Low stock accessories
    accessories = await db.accessories.find({"user_id": current_user["id"]}).to_list(1000)
    low_stock_accessories = [
        {"id": str(a["_id"]), "name": a.get("name", ""), "stock_quantity": a.get("stock_quantity", 0)}
        for a in accessories if a.get("stock_quantity", 0) < 10
    ]

    # Spedizioni: totale del mese corrente + media per vendita (vendite con spedizione)
    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    shipping_total_month = 0.0
    shipping_total_all = 0.0
    sales_with_shipping = 0
    sales_with_shipping_month = 0
    for s in sales:
        sc = float(s.get("shipping_cost", 0) or 0)
        if sc > 0:
            shipping_total_all += sc
            sales_with_shipping += 1
            if s.get("date", "")[:7] == current_month:
                shipping_total_month += sc
                sales_with_shipping_month += 1
    shipping_avg = round(shipping_total_all / sales_with_shipping, 2) if sales_with_shipping > 0 else 0

    return {
        "total_sales": round(total_sales, 2),
        "total_profit": round(total_profit, 2),
        "total_grams": round(total_grams, 0),
        "total_hours": round(total_hours, 1),
        "total_purchases": round(total_purchases, 2),
        "avg_margin": round(avg_margin, 1),
        "most_profitable": most_profitable,
        "sales_count": len(sales),
        "chart_data": chart_data,
        "top_products": [{"name": p[0], "profit": round(p[1], 2)} for p in top_products],
        "low_stock_filaments": low_stock_filaments,
        "low_stock_accessories": low_stock_accessories,
        "shipping_total_month": round(shipping_total_month, 2),
        "shipping_total_all": round(shipping_total_all, 2),
        "shipping_avg_per_sale": shipping_avg,
        "shipping_sales_count_month": sales_with_shipping_month
    }

@api_router.get("/stats/analytics")
async def get_analytics(start: Optional[str] = None, end: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    from analytics import build_analytics
    try:
        return await build_analytics(db, current_user["id"], start, end)
    except ValueError:
        raise HTTPException(status_code=400, detail="Date non valide (formato AAAA-MM-GG)")

# Export CSV
@api_router.get("/export/sales")
async def export_sales_csv(current_user: dict = Depends(get_current_user)):
    sales = await db.sales.find({"user_id": current_user["id"]}).sort("date", -1).to_list(10000)
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Data", "Prodotto", "Materiale", "Grammi", "Ore Stampa", "Costo Totale", "Prezzo Vendita", "Profitto"])
    
    for s in sales:
        writer.writerow([
            s.get("date", ""),
            s.get("product_name", ""),
            s.get("material_type", ""),
            s.get("grams_used", 0),
            s.get("print_time_hours", 0),
            s.get("total_cost", 0),
            s.get("sale_price", 0),
            s.get("net_profit", 0)
        ])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vendite.csv"}
    )

@api_router.get("/export/purchases")
async def export_purchases_csv(current_user: dict = Depends(get_current_user)):
    purchases = await db.purchases.find({"user_id": current_user["id"]}).sort("date", -1).to_list(10000)
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Data", "Materiale", "Brand", "Colore", "Bobine", "Totale €", "Grammi", "€/g"])
    
    for p in purchases:
        writer.writerow([
            p.get("date", ""),
            p.get("material_type", ""),
            p.get("brand", ""),
            p.get("color", ""),
            p.get("quantity_spools", 0),
            p.get("price_total", 0),
            p.get("grams_total", 0),
            round(p.get("cost_per_gram", 0), 4)
        ])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=acquisti.csv"}
    )

# Admin guard
async def require_admin(current_user: dict = Depends(get_current_user)):
    if not current_user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Accesso non autorizzato")
    return current_user

# Shop owner guard: solo chi gestisce lo shop/vetrina (proprietario del negozio)
async def require_shop_owner(current_user: dict = Depends(get_current_user)):
    if not current_user.get("is_shop_owner"):
        raise HTTPException(status_code=403, detail="Accesso riservato al proprietario dello shop")
    return current_user

# Profile endpoints
class ProfileUpdate(BaseModel):
    name: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

@api_router.put("/auth/profile")
async def update_profile(profile: ProfileUpdate, current_user: dict = Depends(get_current_user)):
    update_data = {}
    if profile.name is not None:
        update_data["name"] = profile.name
    if update_data:
        await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$set": update_data})
    user = await db.users.find_one({"_id": ObjectId(current_user["id"])})
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "name": user.get("name", ""),
        "is_admin": user.get("is_admin", False),
        "email_verified": user.get("email_verified", True)
    }

@api_router.post("/auth/change-password")
async def change_password(req: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    user = await db.users.find_one({"_id": ObjectId(current_user["id"])})
    rl_key = f"change-pw:{current_user['id']}"
    await rl_check(db, rl_key)
    if not user or not verify_password(req.current_password[:256], user["password_hash"]):
        await rl_hit(db, rl_key)
        raise HTTPException(status_code=400, detail="Password attuale non corretta")
    await validate_new_password(req.new_password, user["email"], user.get("name", ""))
    hashed = hash_password(req.new_password)
    await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$set": {"password_hash": hashed, "password_changed_at": datetime.now(timezone.utc).isoformat()}})
    await rl_reset(db, rl_key)
    await revoke_user_sessions(current_user["id"], except_sid=current_user.get("sid"))
    return {"message": "Password cambiata con successo"}

# Banner Models
class BannerCreate(BaseModel):
    position: str  # header, sidebar, footer, content
    name: str
    html_code: str
    is_active: bool = True
    pages: List[str] = ["app"]  # app, demo, shop

class BannerUpdate(BaseModel):
    position: Optional[str] = None
    name: Optional[str] = None
    html_code: Optional[str] = None
    is_active: Optional[bool] = None
    pages: Optional[List[str]] = None

# Banner Endpoints (Admin only)
@api_router.get("/banners")
async def get_banners(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.banners.find().sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "position": doc.get("position", ""),
            "name": doc.get("name", ""),
            "html_code": doc.get("html_code", ""),
            "is_active": doc.get("is_active", False),
            "pages": doc.get("pages", ["app"]),
            "created_at": doc.get("created_at", "")
        })
    return result

@api_router.post("/banners")
async def create_banner(banner: BannerCreate, current_user: dict = Depends(require_admin)):
    doc = {
        "position": banner.position,
        "name": banner.name,
        "html_code": banner.html_code,
        "is_active": banner.is_active,
        "pages": banner.pages or ["app"],
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.banners.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc

@api_router.put("/banners/{banner_id}")
async def update_banner(banner_id: str, banner: BannerUpdate, current_user: dict = Depends(require_admin)):
    update_data = {k: v for k, v in banner.model_dump().items() if v is not None}
    await db.banners.update_one({"_id": ObjectId(banner_id)}, {"$set": update_data})
    return {"message": "Banner aggiornato"}

@api_router.delete("/banners/{banner_id}")
async def delete_banner(banner_id: str, current_user: dict = Depends(require_admin)):
    await db.banners.delete_one({"_id": ObjectId(banner_id)})
    return {"message": "Banner eliminato"}

# Public endpoint - active banners for app (loggato)
@api_router.get("/banners/active")
async def get_active_banners(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.banners.find({"is_active": True, "pages": {"$in": ["app"]}}):
        result.append({
            "id": str(doc["_id"]),
            "position": doc.get("position", ""),
            "html_code": doc.get("html_code", "")
        })
    return result

# Public endpoint - active banners for demo/shop (no auth)
@api_router.get("/public/banners/{page}")
async def get_public_banners(page: str):
    if page not in ("demo", "shop"):
        raise HTTPException(status_code=400, detail="Pagina non valida")
    result = []
    async for doc in db.banners.find({"is_active": True, "pages": {"$in": [page]}}):
        result.append({
            "id": str(doc["_id"]),
            "position": doc.get("position", ""),
            "html_code": doc.get("html_code", "")
        })
    return result

# Email Verification
@api_router.get("/auth/verify-email")
async def verify_email(token: str):
    user = await db.users.find_one({"verification_token": token})
    if not user:
        raise HTTPException(status_code=400, detail="Token di verifica non valido")
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"email_verified": True}, "$unset": {"verification_token": ""}}
    )
    # Send welcome email
    send_welcome_email(user["email"], user.get("name", ""))
    await db.email_logs.insert_one({
        "to": user["email"],
        "subject": "Email di benvenuto",
        "link": "",
        "type": "welcome",
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    return {"message": "Email verificata con successo"}

@api_router.post("/auth/resend-verification")
async def resend_verification(current_user: dict = Depends(get_current_user)):
    rl_key = f"resend-verify:{current_user['id']}"
    await rl_check(db, rl_key)
    await rl_hit(db, rl_key)
    user = await db.users.find_one({"_id": ObjectId(current_user["id"])})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    if user.get("email_verified"):
        return {"message": "Email già verificata"}
    
    verification_token = secrets.token_urlsafe(32)
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"verification_token": verification_token}}
    )
    verify_link = f"{FRONTEND_URL}/verify-email?token={verification_token}"
    send_email(
        to_email=user["email"],
        subject="Conferma la tua email - FilamentProfit",
        body="Clicca sul link per verificare la tua email.",
        link=verify_link
    )
    await db.email_logs.insert_one({
        "to": user["email"],
        "subject": "Conferma email (reinvio)",
        "link": "[link riservato, non memorizzato]",
        "type": "verification",
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    return {"message": "Email di verifica reinviata"}

# Password Recovery
class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

@api_router.post("/auth/forgot-password")
async def forgot_password(req: ForgotPasswordRequest, request: Request):
    email = req.email.lower().strip()
    rl_key = f"forgot:{client_ip(request)}"
    await rl_check(db, rl_key)
    await rl_hit(db, rl_key)
    user = await db.users.find_one({"email": email})
    # Always return success to prevent email enumeration
    if not user:
        return {"message": "Se l'email è registrata, riceverai un link per reimpostare la password"}
    
    reset_token = secrets.token_urlsafe(32)
    await db.password_resets.update_many({"user_id": str(user["_id"]), "used": False}, {"$set": {"used": True, "superseded": True}})
    await db.password_resets.insert_one({
        "user_id": str(user["_id"]),
        "email": email,
        "token_hash": hash_token(reset_token),
        "expires_at_dt": datetime.now(timezone.utc) + timedelta(hours=1),
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "used": False,
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    reset_link = f"{FRONTEND_URL}/reset-password?token={reset_token}"
    send_email(
        to_email=email,
        subject="Recupero Password - FilamentProfit",
        body="Clicca sul link per reimpostare la tua password. Il link scade tra 1 ora.",
        link=reset_link
    )
    await db.email_logs.insert_one({
        "to": email,
        "subject": "Recupero password",
        "link": "[link riservato, non memorizzato]",
        "type": "password_reset",
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    return {"message": "Se l'email è registrata, riceverai un link per reimpostare la password"}

@api_router.post("/auth/reset-password")
async def reset_password(req: ResetPasswordRequest, request: Request):
    rl_key = f"reset:{client_ip(request)}"
    await rl_check(db, rl_key)
    reset = await db.password_resets.find_one({"token_hash": hash_token(req.token or ""), "used": False})
    if not reset or datetime.now(timezone.utc) > datetime.fromisoformat(reset["expires_at"]):
        await rl_hit(db, rl_key)
        raise HTTPException(status_code=400, detail="Token non valido o scaduto")
    user = await db.users.find_one({"_id": ObjectId(reset["user_id"])})
    if not user:
        raise HTTPException(status_code=400, detail="Token non valido o scaduto")
    await validate_new_password(req.new_password, user["email"], user.get("name", ""))
    claimed = await db.password_resets.find_one_and_update({"_id": reset["_id"], "used": False}, {"$set": {"used": True, "used_at": datetime.now(timezone.utc).isoformat()}})
    if not claimed:
        raise HTTPException(status_code=400, detail="Token non valido o scaduto")
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"password_hash": hash_password(req.new_password), "password_changed_at": datetime.now(timezone.utc).isoformat()}}
    )
    await revoke_user_sessions(reset["user_id"])
    await rl_reset(db, rl_key)
    return {"message": "Password reimpostata con successo"}

# ========== ADMIN PANEL ENDPOINTS ==========

# Admin - User Management
@api_router.get("/admin/users")
async def admin_get_users(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.users.find().sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "email": doc.get("email", ""),
            "name": doc.get("name", ""),
            "is_admin": doc.get("is_admin", False),
            "is_shop_owner": doc.get("is_shop_owner", False),
            "email_verified": doc.get("email_verified", False),
            "created_at": doc.get("created_at", ""),
            "last_login": doc.get("last_login", "")
        })
    return result

@api_router.post("/admin/verify-user/{user_id}")
async def admin_verify_user(user_id: str, current_user: dict = Depends(require_admin)):
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"email_verified": True}, "$unset": {"verification_token": ""}}
    )
    return {"message": "Utente verificato manualmente"}

@api_router.post("/admin/toggle-admin/{user_id}")
async def admin_toggle_admin(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    new_admin = not user.get("is_admin", False)
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"is_admin": new_admin}})
    return {"message": f"Admin {'attivato' if new_admin else 'disattivato'}", "is_admin": new_admin}


@api_router.post("/admin/toggle-shop-owner/{user_id}")
async def admin_toggle_shop_owner(user_id: str, current_user: dict = Depends(require_admin)):
    """Attiva/disattiva flag proprietario shop. Solo un altro shop_owner puo' promuovere.
    In prima implementazione permettiamo a qualsiasi admin di promuovere."""
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    new_val = not user.get("is_shop_owner", False)
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"is_shop_owner": new_val}})
    return {"message": f"Shop owner {'attivato' if new_val else 'disattivato'}", "is_shop_owner": new_val}

@api_router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, current_user: dict = Depends(require_admin)):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Non puoi eliminare te stesso")
    await db.users.delete_one({"_id": ObjectId(user_id)})
    # Clean up user data
    await db.filaments.delete_many({"user_id": user_id})
    await db.sessions.delete_many({"user_id": user_id})
    await db.password_resets.delete_many({"user_id": user_id})
    await db.printers.delete_many({"user_id": user_id})
    await db.sales.delete_many({"user_id": user_id})
    await db.purchases.delete_many({"user_id": user_id})
    await db.accessories.delete_many({"user_id": user_id})
    return {"message": "Utente e dati eliminati"}

# Admin - View User Profile (all their data)
@api_router.get("/admin/users/{user_id}/profile")
async def admin_get_user_profile(user_id: str, current_user: dict = Depends(require_admin)):
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")

    # Get user stats
    filaments_count = await db.filaments.count_documents({"user_id": user_id})
    sales_count = await db.sales.count_documents({"user_id": user_id})
    purchases_count = await db.purchases.count_documents({"user_id": user_id})
    printers_count = await db.printers.count_documents({"user_id": user_id})

    # Recent sales
    recent_sales = []
    async for doc in db.sales.find({"user_id": user_id}).sort("created_at", -1).limit(10):
        recent_sales.append({
            "id": str(doc["_id"]),
            "product_name": doc.get("product_name", ""),
            "sale_price": doc.get("sale_price", 0),
            "total_cost": doc.get("total_cost", 0),
            "profit": doc.get("profit", 0),
            "is_paid": doc.get("is_paid", False),
            "created_at": doc.get("created_at", "")
        })

    # Recent purchases
    recent_purchases = []
    async for doc in db.purchases.find({"user_id": user_id}).sort("created_at", -1).limit(10):
        recent_purchases.append({
            "id": str(doc["_id"]),
            "material_type": doc.get("material_type", ""),
            "brand": doc.get("brand", ""),
            "color": doc.get("color", ""),
            "price_total": doc.get("price_total", 0),
            "grams_total": doc.get("grams_total", 0),
            "date": doc.get("date", "")
        })

    # Filaments
    filaments = []
    async for doc in db.filaments.find({"user_id": user_id}).sort("created_at", -1):
        filaments.append({
            "id": str(doc["_id"]),
            "material_type": doc.get("material_type", ""),
            "color": doc.get("color", ""),
            "brand": doc.get("brand", ""),
            "color_hex": doc.get("color_hex", "#FFFFFF"),
            "color_hex2": doc.get("color_hex2", ""),
            "remaining_grams": doc.get("remaining_grams", 0),
            "spool_price": doc.get("spool_price", 0)
        })

    return {
        "user": {
            "id": str(user["_id"]),
            "email": user.get("email", ""),
            "name": user.get("name", ""),
            "is_admin": user.get("is_admin", False),
            "email_verified": user.get("email_verified", False),
            "language": user.get("language", "it"),
            "created_at": user.get("created_at", "")
        },
        "stats": {
            "filaments": filaments_count,
            "sales": sales_count,
            "purchases": purchases_count,
            "printers": printers_count
        },
        "recent_sales": recent_sales,
        "recent_purchases": recent_purchases,
        "filaments": filaments
    }

# Admin - Email Logs
@api_router.get("/admin/email-logs")
async def admin_get_email_logs(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.email_logs.find().sort("created_at", -1).limit(50):
        result.append({
            "id": str(doc["_id"]),
            "to": doc.get("to", ""),
            "subject": doc.get("subject", ""),
            "link": doc.get("link", ""),
            "type": doc.get("type", ""),
            "created_at": doc.get("created_at", "")
        })
    return result

# Admin - Newsletter
class NewsletterCreate(BaseModel):
    subject: str
    body: str
    is_html: bool = False
    recipient_ids: Optional[list] = None  # None or [] = all verified users
    scheduled_at: Optional[str] = None  # ISO date string, None = send immediately

@api_router.get("/admin/newsletters")
async def admin_get_newsletters(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.newsletters.find().sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "subject": doc.get("subject", ""),
            "body": doc.get("body", ""),
            "recipients_count": doc.get("recipients_count", 0),
            "status": doc.get("status", "sent"),
            "scheduled_at": doc.get("scheduled_at", ""),
            "sent_at": doc.get("sent_at", ""),
            "created_at": doc.get("created_at", "")
        })
    return result

@api_router.post("/admin/newsletters")
async def admin_create_newsletter(newsletter: NewsletterCreate, current_user: dict = Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()

    # Determine recipients
    async def get_recipients():
        if newsletter.recipient_ids and len(newsletter.recipient_ids) > 0:
            # Targeted: specific users
            users = []
            for uid in newsletter.recipient_ids:
                try:
                    u = await db.users.find_one({"_id": ObjectId(uid)})
                    if u:
                        users.append(u["email"])
                except Exception:
                    pass
            return users
        else:
            # All verified users
            emails = []
            async for u in db.users.find({"email_verified": True}):
                emails.append(u["email"])
            async for u in db.users.find({"email_verified": {"$exists": False}}):
                emails.append(u["email"])
            return emails

    if newsletter.scheduled_at:
        doc = {
            "subject": newsletter.subject,
            "body": newsletter.body,
            "is_html": newsletter.is_html,
            "recipient_ids": newsletter.recipient_ids or [],
            "status": "scheduled",
            "scheduled_at": newsletter.scheduled_at,
            "recipients_count": 0,
            "sent_by": current_user["email"],
            "created_at": now
        }
        result = await db.newsletters.insert_one(doc)
        doc["id"] = str(result.inserted_id)
        doc.pop("_id", None)
        return doc
    else:
        recipients = await get_recipients()

        for email in recipients:
            if newsletter.is_html:
                send_html_email(to_email=email, subject=newsletter.subject, html_content=newsletter.body)
            else:
                send_email(to_email=email, subject=newsletter.subject, body=newsletter.body)

        doc = {
            "subject": newsletter.subject,
            "body": newsletter.body,
            "is_html": newsletter.is_html,
            "recipient_ids": newsletter.recipient_ids or [],
            "status": "sent",
            "recipients_count": len(recipients),
            "recipients": recipients,
            "sent_by": current_user["email"],
            "sent_at": now,
            "created_at": now
        }
        result = await db.newsletters.insert_one(doc)
        doc["id"] = str(result.inserted_id)
        doc.pop("_id", None)
        doc.pop("recipients", None)
        return doc

@api_router.delete("/admin/newsletters/{newsletter_id}")
async def admin_delete_newsletter(newsletter_id: str, current_user: dict = Depends(require_admin)):
    await db.newsletters.delete_one({"_id": ObjectId(newsletter_id)})
    return {"message": "Newsletter eliminata"}

# ========== SITE SETTINGS ==========

class SiteSettingsUpdate(BaseModel):
    brand_name: Optional[str] = None
    subtitle: Optional[str] = None
    primary_color: Optional[str] = None
    accent_color: Optional[str] = None
    head_scripts: Optional[str] = None
    body_scripts: Optional[str] = None
    # Analytics/Marketing SHOP domain (separato dal calcolatore SaaS)
    head_scripts_shop: Optional[str] = None
    body_scripts_shop: Optional[str] = None
    # SEO
    shop_domain: Optional[str] = None  # es. https://shop.artestramas3d.it
    calc_domain: Optional[str] = None  # es. https://calcolatore.artestramas3d.it
    demo_banner_text: Optional[str] = None
    demo_banner_enabled: Optional[bool] = None
    demo_banner_color: Optional[str] = None
    demo_banner_link: Optional[str] = None

@api_router.get("/site-settings")
async def get_site_settings(current_user: dict = Depends(get_current_user)):
    doc = await db.site_settings.find_one({"_id": "global"})
    defaults = {
        "brand_name": "Artes&Tramas", "subtitle": "Calcolatore",
        "primary_color": "#f97316", "accent_color": "#2563eb",
        "head_scripts": "", "body_scripts": "",
        "head_scripts_shop": "", "body_scripts_shop": "",
        "shop_domain": "https://shop.artestramas3d.it",
        "calc_domain": "https://calcolatore.artestramas3d.it",
        "demo_banner_text": "", "demo_banner_enabled": False,
        "demo_banner_color": "#f97316", "demo_banner_link": ""
    }
    if not doc:
        return defaults
    return {k: doc.get(k, v) for k, v in defaults.items()}

# Public endpoint for scripts (no auth needed)
@api_router.get("/public/site-scripts")
async def get_public_site_scripts(request: Request):
    doc = await db.site_settings.find_one({"_id": "global"})
    host = (request.headers.get("host") or "").lower()
    is_shop = host.startswith("shop.")
    defaults = {"head_scripts": "", "body_scripts": "", "demo_banner_text": "",
                "demo_banner_enabled": False, "demo_banner_color": "#f97316", "demo_banner_link": ""}
    if not doc:
        return defaults
    # Seleziona gli script in base al dominio: shop.* usa gli script SHOP, altri quelli SaaS
    head_key = "head_scripts_shop" if is_shop else "head_scripts"
    body_key = "body_scripts_shop" if is_shop else "body_scripts"
    return {
        "head_scripts": doc.get(head_key) or doc.get("head_scripts", ""),
        "body_scripts": doc.get(body_key) or doc.get("body_scripts", ""),
        "demo_banner_text": doc.get("demo_banner_text", ""),
        "demo_banner_enabled": doc.get("demo_banner_enabled", False),
        "demo_banner_color": doc.get("demo_banner_color", "#f97316"),
        "demo_banner_link": doc.get("demo_banner_link", ""),
    }

@api_router.put("/admin/site-settings")
async def update_site_settings(settings: SiteSettingsUpdate, current_user: dict = Depends(require_admin)):
    update_data = {k: v for k, v in settings.model_dump().items() if v is not None}
    if update_data:
        await db.site_settings.update_one(
            {"_id": "global"},
            {"$set": update_data},
            upsert=True
        )
    doc = await db.site_settings.find_one({"_id": "global"})
    defaults = {
        "brand_name": "Artes&Tramas", "subtitle": "Calcolatore",
        "primary_color": "#f97316", "accent_color": "#2563eb",
        "head_scripts": "", "body_scripts": "",
        "head_scripts_shop": "", "body_scripts_shop": "",
        "shop_domain": "https://shop.artestramas3d.it",
        "calc_domain": "https://calcolatore.artestramas3d.it",
        "demo_banner_text": "", "demo_banner_enabled": False,
        "demo_banner_color": "#f97316", "demo_banner_link": ""
    }
    return {k: doc.get(k, v) for k, v in defaults.items()}

# ========== BUG REPORTS ==========

class BugReportCreate(BaseModel):
    title: str
    description: str
    priority: str = "media"  # bassa, media, alta
    screenshot: Optional[str] = None  # base64 encoded image

@api_router.post("/bug-reports")
async def create_bug_report(report: BugReportCreate, current_user: dict = Depends(get_current_user)):
    doc = {
        "user_id": current_user["id"],
        "user_email": current_user["email"],
        "user_name": current_user.get("name", ""),
        "title": report.title,
        "description": report.description,
        "priority": report.priority,
        "screenshot": report.screenshot,
        "status": "aperto",
        "admin_note": "",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.bug_reports.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    doc.pop("screenshot", None)  # Don't return screenshot in list
    return doc

@api_router.get("/bug-reports")
async def get_my_bug_reports(current_user: dict = Depends(get_current_user)):
    result = []
    async for doc in db.bug_reports.find({"user_id": current_user["id"]}).sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "title": doc.get("title", ""),
            "description": doc.get("description", ""),
            "priority": doc.get("priority", "media"),
            "status": doc.get("status", "aperto"),
            "admin_note": doc.get("admin_note", ""),
            "has_screenshot": bool(doc.get("screenshot")),
            "created_at": doc.get("created_at", "")
        })
    return result

@api_router.get("/admin/bug-reports")
async def admin_get_bug_reports(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.bug_reports.find().sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "user_email": doc.get("user_email", ""),
            "user_name": doc.get("user_name", ""),
            "title": doc.get("title", ""),
            "description": doc.get("description", ""),
            "priority": doc.get("priority", "media"),
            "status": doc.get("status", "aperto"),
            "admin_note": doc.get("admin_note", ""),
            "has_screenshot": bool(doc.get("screenshot")),
            "created_at": doc.get("created_at", "")
        })
    return result

@api_router.get("/admin/bug-reports/{report_id}/screenshot")
async def admin_get_screenshot(report_id: str, current_user: dict = Depends(require_admin)):
    doc = await db.bug_reports.find_one({"_id": ObjectId(report_id)})
    if not doc or not doc.get("screenshot"):
        raise HTTPException(status_code=404, detail="Screenshot non trovato")
    return {"screenshot": doc["screenshot"]}

class BugReportStatusUpdate(BaseModel):
    status: str  # aperto, in_lavorazione, risolto
    admin_note: Optional[str] = None

@api_router.put("/admin/bug-reports/{report_id}")
async def admin_update_bug_report(report_id: str, update: BugReportStatusUpdate, current_user: dict = Depends(require_admin)):
    update_data = {"status": update.status}
    if update.admin_note is not None:
        update_data["admin_note"] = update.admin_note
    await db.bug_reports.update_one({"_id": ObjectId(report_id)}, {"$set": update_data})
    return {"message": "Segnalazione aggiornata"}

# ========== PRODUCT CATALOG ==========

class ProductCreate(BaseModel):
    name: str
    description: str = ""  # Descrizione breve (card)
    description_long: str = ""  # Descrizione estesa (pagina dettaglio)
    price: float
    category: str = ""
    subcategory: str = ""
    materials: str = ""  # Legacy stringa; nuove varianti in `material_options`
    photos: List[str] = []  # list of base64 images
    photo: Optional[str] = None  # legacy single photo
    is_public: bool = True
    # Varianti (semplici, senza prezzo extra - prezzo definito su contatto)
    color_options: List[str] = []   # es. ["Rosso", "Blu", "Nero"]
    material_options: List[str] = []  # es. ["PLA", "PETG", "ABS"]
    size_options: List[str] = []   # es. ["S", "M", "L", "XL"]
    # Personalizzazione
    is_customizable: bool = False
    custom_field_label: str = ""  # es. "Nome da incidere", "Dedica"
    show_price: bool = True  # Se False, nel pubblico esce "Scrivici per sapere il prezzo"
    price_from: bool = False  # Se True, il prezzo e' visualizzato come "a partire da X"

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    description_long: Optional[str] = None
    price: Optional[float] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    materials: Optional[str] = None
    photos: Optional[List[str]] = None
    photo: Optional[str] = None
    is_public: Optional[bool] = None
    color_options: Optional[List[str]] = None
    material_options: Optional[List[str]] = None
    size_options: Optional[List[str]] = None
    is_customizable: Optional[bool] = None
    custom_field_label: Optional[str] = None
    show_price: Optional[bool] = None
    price_from: Optional[bool] = None


def _slugify(text: str) -> str:
    """Slug semplice URL-safe (no librerie esterne)"""
    import re, unicodedata
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[\s_-]+", "-", text) or "prodotto"


def _serialize_product(doc: dict, include_long: bool = True) -> dict:
    photos = doc.get("photos", [])
    if not photos and doc.get("photo"):
        photos = [doc["photo"]]
    out = {
        "id": str(doc["_id"]),
        "slug": doc.get("slug") or _slugify(doc.get("name", "")) + "-" + str(doc["_id"])[-6:],
        "name": doc.get("name", ""),
        "description": doc.get("description", ""),
        "price": doc.get("price", 0),
        "category": doc.get("category", ""),
        "subcategory": doc.get("subcategory", ""),
        "materials": doc.get("materials", ""),
        "photos": photos,
        "photo": photos[0] if photos else "",
        "is_public": doc.get("is_public", True),
        "color_options": doc.get("color_options", []),
        "material_options": doc.get("material_options", []),
        "size_options": doc.get("size_options", []),
        "is_customizable": doc.get("is_customizable", False),
        "custom_field_label": doc.get("custom_field_label", ""),
        "show_price": doc.get("show_price", True),
        "price_from": doc.get("price_from", False),
        "created_at": doc.get("created_at", ""),
    }
    if include_long:
        out["description_long"] = doc.get("description_long", "")
    return out


@api_router.get("/products")
async def get_products(current_user: dict = Depends(get_current_user)):
    # Gli admin vedono e gestiscono TUTTI i prodotti (collaborazione tra admin).
    # Gli utenti normali vedono solo i propri.
    query = {} if current_user.get("is_admin") else {"user_id": current_user["id"]}
    result = []
    async for doc in db.products.find(query).sort("created_at", -1):
        result.append(_serialize_product(doc))
    return result

@api_router.post("/products")
async def create_product(product: ProductCreate, current_user: dict = Depends(require_shop_owner)):
    photos = product.photos if product.photos else ([product.photo] if product.photo else [])
    slug = _slugify(product.name)
    # Unicita' slug
    base_slug = slug
    n = 2
    while await db.products.find_one({"slug": slug}):
        slug = f"{base_slug}-{n}"
        n += 1
    doc = {
        "user_id": current_user["id"],
        "name": product.name,
        "slug": slug,
        "description": product.description,
        "description_long": product.description_long,
        "price": product.price,
        "category": product.category,
        "subcategory": product.subcategory,
        "materials": product.materials,
        "photos": photos,
        "photo": photos[0] if photos else "",
        "is_public": product.is_public,
        "color_options": product.color_options,
        "material_options": product.material_options,
        "size_options": product.size_options,
        "is_customizable": product.is_customizable,
        "custom_field_label": product.custom_field_label,
        "show_price": product.show_price,
        "price_from": product.price_from,
        "views": 0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.products.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _serialize_product(doc)

@api_router.put("/products/{product_id}")
async def update_product(product_id: str, product: ProductUpdate, current_user: dict = Depends(require_shop_owner)):
    update_data = {k: v for k, v in product.model_dump().items() if v is not None}
    # Se cambia il nome, rigenera lo slug
    if "name" in update_data:
        new_slug = _slugify(update_data["name"])
        existing = await db.products.find_one({"slug": new_slug, "_id": {"$ne": ObjectId(product_id)}})
        if not existing:
            update_data["slug"] = new_slug
    # Admin puo' modificare qualunque prodotto (collaborazione), utente solo i propri
    q = {"_id": ObjectId(product_id)}
    if not current_user.get("is_admin"):
        q["user_id"] = current_user["id"]
    await db.products.update_one(q, {"$set": update_data})
    return {"message": "Prodotto aggiornato"}

@api_router.delete("/products/{product_id}")
async def delete_product(product_id: str, current_user: dict = Depends(require_shop_owner)):
    q = {"_id": ObjectId(product_id)}
    if not current_user.get("is_admin"):
        q["user_id"] = current_user["id"]
    await db.products.delete_one(q)
    return {"message": "Prodotto eliminato"}

# ========== PUBLIC ENDPOINTS (no auth) ==========

async def _get_domains():
    """Restituisce gli URL configurati per shop e calcolatore (con fallback sicuri)."""
    doc = await db.site_settings.find_one({"_id": "global"}) or {}
    shop = (doc.get("shop_domain") or "https://shop.artestramas3d.it").rstrip("/")
    calc = (doc.get("calc_domain") or "https://calcolatore.artestramas3d.it").rstrip("/")
    return shop, calc

@api_router.get("/sitemap.xml", include_in_schema=False)
async def sitemap_xml(request: Request):
    """Sitemap XML valida secondo protocollo sitemap.org. Include prodotti pubblici."""
    shop_url, calc_url = await _get_domains()
    host = (request.headers.get("host") or "").lower()
    # Se richiesto dal dominio shop, ritorna solo URL shop; altrimenti include entrambi
    is_shop_only = host.startswith("shop.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Costruzione URL con deduplica (dict keyed by loc)
    urls_map = {}

    # --- SHOP: home + listino + prodotti (solo nella sitemap del dominio shop) ---
    if is_shop_only:
        urls_map[f"{shop_url}/"] = (now, "weekly", "1.0")
        urls_map[f"{shop_url}/listino"] = (now, "daily", "0.9")
        async for p in db.products.find({"is_public": True}):
            slug = p.get("slug") or (_slugify(p.get("name", "")) + "-" + str(p["_id"])[-6:])
            lastmod = (p.get("updated_at") or p.get("created_at") or "")[:10] or now
            urls_map[f"{shop_url}/shop/prodotto/{slug}"] = (lastmod, "weekly", "0.7")

    # Le notizie hanno come dominio ufficiale il calcolatore (lo shop fa redirect 301)
    news_count = await db.news.count_documents({"is_published": True})
    news_images = {}

    # --- CALCOLATORE: home + guida (solo se richiesta non è dal dominio shop) ---
    if not is_shop_only:
        urls_map[f"{calc_url}/"] = (now, "weekly", "0.9")
        urls_map[f"{calc_url}/guide"] = (now, "monthly", "0.7")
        news_dates = []
        async for n in db.news.find({"is_published": True}).sort("updated_at", -1):
            if not n.get("slug"):
                continue
            seo = news_seo.build_seo(n, calc_url)
            lastmod = (n.get("updated_at") or n.get("created_at") or "")[:10] or now
            news_dates.append(lastmod)
            urls_map[seo["canonical"]] = (lastmod, "monthly", "0.7")
            if seo["image"]:
                news_images[seo["canonical"]] = (seo["image"], seo["image_alt"])
        if news_count > 0:
            urls_map[f"{calc_url}/news"] = (max(news_dates or [now]), "weekly", "0.8")

    # Rendering XML (ogni tag su riga separata per leggibilità)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    from xml.sax.saxutils import escape as _xesc
    for loc, (lastmod, changefreq, priority) in urls_map.items():
        lines.append("  <url>")
        lines.append(f"    <loc>{_xesc(loc)}</loc>")
        if loc in news_images:
            lines.append(f"    <image:image><image:loc>{_xesc(news_images[loc][0])}</image:loc><image:title>{_xesc(news_images[loc][1])}</image:title></image:image>")
        lines.append(f"    <lastmod>{lastmod}</lastmod>")
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    xml = "\n".join(lines) + "\n"

    return Response(
        content=xml,
        media_type="application/xml",
        headers={"Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600"},
    )

@api_router.get("/robots.txt", include_in_schema=False)
async def robots_txt(request: Request):
    """robots.txt dinamico basato sul dominio richiedente."""
    shop_url, calc_url = await _get_domains()
    host = (request.headers.get("host") or "").lower()
    is_shop = host.startswith("shop.")

    if is_shop:
        # Su shop.*: indicizza tutto pubblico, blocca le route SaaS che restano montate
        body = (
            "User-agent: *\n"
            "Allow: /\n"
            "Disallow: /admin\n"
            "Disallow: /login\n"
            "Disallow: /register\n"
            "Disallow: /forgot-password\n"
            "Disallow: /reset-password\n"
            "Disallow: /verify-email\n"
            "Disallow: /profile\n"
            "Disallow: /bug-report\n"
            f"\nSitemap: {shop_url}/sitemap.xml\n"
        )
    else:
        # Sul calcolatore SaaS: blocca l'area privata, permetti landing/guide/cookie
        body = (
            "User-agent: *\n"
            "Allow: /\n"
            "Allow: /guide\n"
            "Allow: /cookie-policy\n"
            "Disallow: /admin\n"
            "Disallow: /dashboard\n"
            "Disallow: /calculator\n"
            "Disallow: /cricut\n"
            "Disallow: /filaments\n"
            "Disallow: /accessories\n"
            "Disallow: /warehouse\n"
            "Disallow: /print3d\n"
            "Disallow: /statistics\n"
            "Allow: /api/public/news-cover/\n"
            "Allow: /news\n"
            "Disallow: /sales\n"
            "Disallow: /purchases\n"
            "Disallow: /settings\n"
            "Disallow: /banners\n"
            "Disallow: /clients\n"
            "Disallow: /quotes\n"
            "Disallow: /profile\n"
            "Disallow: /bug-report\n"
            "Disallow: /login\n"
            "Disallow: /register\n"
            "Disallow: /forgot-password\n"
            "Disallow: /reset-password\n"
            "Disallow: /verify-email\n"
            f"\nSitemap: {calc_url}/sitemap.xml\n"
        )
    return Response(content=body, media_type="text/plain")

# ========== NEWS / NOTIZIE ==========
NEWS_CATEGORIES_DEFAULT = ["Novità", "Guide", "Offerte", "Eventi", "Aggiornamenti"]

class NewsCreate(BaseModel):
    title: str
    slug: str = ""
    category: str = "Novità"
    excerpt: str = ""
    content_html: str = ""  # Rich text HTML (dal tiptap)
    cover_image: str = ""   # base64 o URL
    is_published: bool = False
    is_featured: bool = False
    cover_image_title: str = ""
    cover_image_alt: str = ""
    cover_image_caption: str = ""
    meta_title: str = ""
    meta_description: str = ""
    focus_keyword: str = ""
    canonical_url: str = ""
    schema_type: str = "auto"

class NewsUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    category: Optional[str] = None
    excerpt: Optional[str] = None
    content_html: Optional[str] = None
    cover_image: Optional[str] = None
    is_published: Optional[bool] = None
    is_featured: Optional[bool] = None
    cover_image_title: Optional[str] = None
    cover_image_alt: Optional[str] = None
    cover_image_caption: Optional[str] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    focus_keyword: Optional[str] = None
    canonical_url: Optional[str] = None
    schema_type: Optional[str] = None

def _serialize_news(doc, include_content=True):
    out = {
        "id": str(doc["_id"]),
        "title": doc.get("title", ""),
        "slug": doc.get("slug", ""),
        "category": doc.get("category", "Novità"),
        "excerpt": doc.get("excerpt", ""),
        "cover_image": doc.get("cover_image", ""),
        "is_published": bool(doc.get("is_published", False)),
        "is_featured": bool(doc.get("is_featured", False)),
        "views": int(doc.get("views", 0)),
        "author_id": doc.get("author_id", ""),
        "author_name": doc.get("author_name", ""),
        "created_at": doc.get("created_at", ""),
        "updated_at": doc.get("updated_at", ""),
        "published_at": doc.get("published_at") or doc.get("created_at", ""),
    }
    for k in NEWS_SEO_FIELDS:
        out[k] = doc.get(k) or ("auto" if k == "schema_type" else "")
    if include_content:
        out["content_html"] = sanitize_html(doc.get("content_html", ""))
    return out

NEWS_SEO_FIELDS = ("cover_image_title", "cover_image_alt", "cover_image_caption", "meta_title",
                   "meta_description", "focus_keyword", "canonical_url", "schema_type")

async def _unique_news_slug(slug: str, exclude_id=None) -> str:
    base = _slugify(slug) or "notizia"
    slug, counter = base, 0
    while True:
        q = {"$or": [{"slug": slug}, {"old_slugs": slug}]}
        if exclude_id:
            q["_id"] = {"$ne": exclude_id}
        if not await db.news.find_one(q, {"_id": 1}):
            return slug
        counter += 1
        slug = f"{base}-{counter}"

async def _check_news_seo(data: dict):
    _, calc_url = await _get_domains()
    can = (data.get("canonical_url") or "").strip()
    if can and not can.startswith(calc_url + "/"):
        raise HTTPException(status_code=400, detail=f"L'URL canonico deve iniziare con {calc_url}/")
    if data.get("schema_type") and data["schema_type"] not in ("auto", "Article", "NewsArticle"):
        raise HTTPException(status_code=400, detail="Tipo di contenuto non valido")
    for k in ("meta_title", "meta_description", "cover_image_alt", "cover_image_title", "cover_image_caption", "focus_keyword"):
        if k in data and data[k] is not None:
            data[k] = data[k].strip()

async def _news_require_editor(current_user: dict = Depends(get_current_user)):
    if not (current_user.get("is_admin") or current_user.get("is_shop_owner")):
        raise HTTPException(status_code=403, detail="Solo admin e proprietari shop possono gestire le notizie")
    return current_user

@api_router.get("/admin/news")
async def admin_list_news(current_user: dict = Depends(_news_require_editor)):
    return [_serialize_news(d, include_content=False) async for d in db.news.find({}).sort("created_at", -1)]

@api_router.post("/admin/news")
async def create_news(n: NewsCreate, current_user: dict = Depends(_news_require_editor)):
    slug = await _unique_news_slug(n.slug or n.title)
    now = datetime.now(timezone.utc).isoformat()
    doc = n.model_dump()
    await _check_news_seo(doc)
    doc["content_html"] = sanitize_html(doc.get("content_html", ""))
    doc["slug"] = slug
    doc["author_id"] = current_user["id"]
    doc["author_name"] = current_user.get("name", "")
    doc["views"] = 0
    doc["created_at"] = now
    doc["updated_at"] = now
    if doc.get("is_published"):
        doc["published_at"] = now
    res = await db.news.insert_one(doc)
    doc["_id"] = res.inserted_id
    return _serialize_news(doc)

@api_router.put("/admin/news/{nid}")
async def update_news(nid: str, n: NewsUpdate, current_user: dict = Depends(_news_require_editor)):
    if not ObjectId.is_valid(nid):
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    cur = await db.news.find_one({"_id": ObjectId(nid)}, {"slug": 1, "canonical_url": 1})
    if not cur:
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    upd = {k: v for k, v in n.model_dump().items() if v is not None}
    await _check_news_seo(upd)
    if "content_html" in upd:
        upd["content_html"] = sanitize_html(upd["content_html"])
    extra = {}
    raw_slug = (upd.pop("slug", "") or "").strip()
    new_slug = _slugify(raw_slug) if raw_slug else ""
    if new_slug and new_slug != cur.get("slug"):
        upd["slug"] = await _unique_news_slug(new_slug, exclude_id=cur["_id"])
        if cur.get("slug"):
            extra = {"$addToSet": {"old_slugs": cur["slug"]}}
            _, calc_url = await _get_domains()
            can = upd.get("canonical_url", cur.get("canonical_url")) or ""
            if can.rstrip("/") == f"{calc_url}/news/{cur['slug']}":
                upd["canonical_url"] = f"{calc_url}/news/{upd['slug']}"
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    if upd.get("is_published"):
        old = await db.news.find_one({"_id": ObjectId(nid)}, {"is_published": 1})
        if old and not old.get("is_published"):
            upd["published_at"] = upd["updated_at"]
    await db.news.update_one({"_id": ObjectId(nid)}, {"$set": upd, **extra})
    if "slug" in upd:
        await db.news.update_one({"_id": ObjectId(nid)}, {"$pull": {"old_slugs": upd["slug"]}})
    d = await db.news.find_one({"_id": ObjectId(nid)})
    return _serialize_news(d)

@api_router.get("/admin/news/{nid}")
async def admin_get_news(nid: str, current_user: dict = Depends(_news_require_editor)):
    d = await db.news.find_one({"_id": ObjectId(nid)}) if ObjectId.is_valid(nid) else None
    if not d:
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    return _serialize_news(d)

@api_router.delete("/admin/news/{nid}")
async def delete_news(nid: str, current_user: dict = Depends(_news_require_editor)):
    res = await db.news.delete_one({"_id": ObjectId(nid)}) if ObjectId.is_valid(nid) else None
    if not res or not res.deleted_count:
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    return {"message": "Notizia eliminata"}

@api_router.get("/public/news")
async def public_list_news(category: Optional[str] = None, limit: int = 50, featured_only: bool = False):
    q = {"is_published": True}
    if category:
        q["category"] = category
    if featured_only:
        q["is_featured"] = True
    result = []
    async for d in db.news.find(q).sort("created_at", -1).limit(max(1, min(limit, 100))):
        result.append(_serialize_news(d, include_content=False))
    return result

@api_router.get("/public/news/{slug}")
async def public_news_detail(slug: str):
    d = await db.news.find_one({"slug": slug, "is_published": True})
    if not d:
        moved = await db.news.find_one({"old_slugs": slug, "is_published": True}, {"slug": 1})
        if moved:
            return RedirectResponse(url=f"/api/public/news/{moved['slug']}", status_code=301)
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    # Incrementa contatore letture
    await db.news.update_one({"_id": d["_id"]}, {"$inc": {"views": 1}})
    d["views"] = int(d.get("views", 0)) + 1
    _, calc_url = await _get_domains()
    out = _serialize_news(d)
    out["seo"] = news_seo.build_seo(d, calc_url)
    return out

async def _related_news(d: dict, limit: int = 3) -> list:
    base = {"is_published": True, "_id": {"$ne": d["_id"]}}
    out = [x async for x in db.news.find({**base, "category": d.get("category")}).sort("created_at", -1).limit(limit)]
    if len(out) < limit:
        q = {**base, "_id": {"$nin": [d["_id"]] + [x["_id"] for x in out]}}
        out += [x async for x in db.news.find(q).sort("created_at", -1).limit(limit - len(out))]
    return out

@api_router.get("/public/news/{slug}/related")
async def public_news_related(slug: str):
    d = await db.news.find_one({"slug": slug, "is_published": True}, {"category": 1})
    if not d:
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    return [_serialize_news(x, include_content=False) for x in await _related_news(d)]

@api_router.get("/public/news-cover/{nid}", include_in_schema=False)
async def public_news_cover(nid: str):
    if not ObjectId.is_valid(nid):
        raise HTTPException(status_code=404, detail="Immagine non trovata")
    d = await db.news.find_one({"_id": ObjectId(nid), "is_published": True}, {"cover_image": 1})
    img = (d or {}).get("cover_image") or ""
    m = re.match(r"data:(image/[\w.+-]+);base64,(.*)", img, re.S)
    if not m:
        raise HTTPException(status_code=404, detail="Immagine non trovata")
    return Response(content=base64.b64decode(m.group(2)), media_type=m.group(1),
                    headers={"Cache-Control": "public, max-age=86400"})

_index_cache = {"html": None, "ts": 0.0}

async def _spa_index() -> str:
    now = datetime.now(timezone.utc).timestamp()
    if _index_cache["html"] and now - _index_cache["ts"] < 60:
        return _index_cache["html"]
    async with httpx.AsyncClient(timeout=5) as c:
        r = await c.get(os.environ["SEO_INDEX_URL"])
        r.raise_for_status()
    _index_cache.update(html=r.text, ts=now)
    return r.text

@api_router.get("/seo/render", include_in_schema=False)
async def seo_render(path: str, request: Request):
    """Prerender HTML delle pagine notizie (chiamato da nginx del frontend)."""
    shop_url, calc_url = await _get_domains()
    host = (request.headers.get("host") or "").lower()
    path = "/" + path.strip("/")
    if host and host != calc_url.split("://", 1)[-1] and (host.startswith("shop.") or host.startswith("listino.")):
        return RedirectResponse(url=calc_url + path, status_code=301)
    index = await _spa_index()
    headers = {"Cache-Control": "public, max-age=300"}
    if path == "/news":
        items = [d async for d in db.news.find({"is_published": True}, {"title": 1, "slug": 1, "excerpt": 1}).sort("created_at", -1).limit(100)]
        seo = {"title": "Notizie", "full_title": f"Notizie · {news_seo.SITE_NAME}",
               "description": "Novità, guide e aggiornamenti su stampa 3D, calcolo costi e lavorazioni Cricut.",
               "canonical": f"{calc_url}/news", "image": "", "type": "website",
               "json_ld": {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Notizie", "url": f"{calc_url}/news",
                           "hasPart": [{"@type": "Article", "headline": d.get("title", ""), "url": f"{calc_url}/news/{d.get('slug', '')}"} for d in items]}}
        return HTMLResponse(news_seo.inject(index, news_seo.head_tags(seo), news_seo.news_list_body(items)), headers=headers)
    m = re.fullmatch(r"/news/([\w-]+)", path)
    d = await db.news.find_one({"slug": m.group(1), "is_published": True}) if m else None
    if m and not d:
        moved = await db.news.find_one({"old_slugs": m.group(1), "is_published": True}, {"slug": 1})
        if moved:
            return RedirectResponse(url=f"{calc_url}/news/{moved['slug']}", status_code=301)
    if not d:
        seo = {"full_title": f"Pagina non trovata · {news_seo.SITE_NAME}", "description": "Contenuto non disponibile."}
        return HTMLResponse(news_seo.inject(index, news_seo.head_tags(seo, noindex=True), ""), status_code=404)
    seo = news_seo.build_seo(d, calc_url)
    body = news_seo.article_body(d, seo, sanitize_html(d.get("content_html", "")), await _related_news(d))
    return HTMLResponse(news_seo.inject(index, news_seo.head_tags(seo), body), headers=headers)

@api_router.get("/news/unread")
async def news_unread(current_user: dict = Depends(get_current_user)):
    u = await db.users.find_one({"_id": ObjectId(current_user["id"])}, {"news_seen_since": 1, "news_read_ids": 1, "news_dot_cleared_at": 1}) or {}
    since = u.get("news_seen_since")
    if not since:
        since = datetime.now(timezone.utc).isoformat()
        await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$set": {"news_seen_since": since}})
    read = set(u.get("news_read_ids") or [])
    cleared = max(since, u.get("news_dot_cleared_at") or "")
    ids, dot = [], 0
    async for d in db.news.find({"is_published": True}, {"published_at": 1, "created_at": 1}):
        nid = str(d["_id"])
        pub = d.get("published_at") or d.get("created_at") or ""
        if pub > since and nid not in read:
            ids.append(nid)
            dot += pub > cleared
    return {"count": dot, "ids": ids}

@api_router.post("/news/seen")
async def news_mark_seen(current_user: dict = Depends(get_current_user)):
    await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$set": {"news_dot_cleared_at": datetime.now(timezone.utc).isoformat()}})
    return {"ok": True}

@api_router.post("/news/{nid}/read")
async def news_mark_read(nid: str, current_user: dict = Depends(get_current_user)):
    if not ObjectId.is_valid(nid):
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    if not await db.news.find_one({"_id": ObjectId(nid), "is_published": True}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Notizia non trovata")
    await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$addToSet": {"news_read_ids": nid}})
    return {"ok": True}

@api_router.get("/public/news-categories")
async def public_news_categories():
    cats = set(NEWS_CATEGORIES_DEFAULT)
    async for d in db.news.find({"is_published": True}, {"category": 1}):
        c = d.get("category")
        if c:
            cats.add(c)
    return sorted(cats)

@api_router.get("/public/listino")
async def get_public_listino():
    """Public price list - no auth required"""
    settings = await db.site_settings.find_one({"_id": "global"})
    brand = settings.get("brand_name", "Artes&Tramas") if settings else "Artes&Tramas"
    primary = settings.get("primary_color", "#f97316") if settings else "#f97316"

    products = []
    async for doc in db.products.find({"is_public": True}).sort("category", 1):
        products.append(_serialize_product(doc, include_long=False))
    return {"brand_name": brand, "primary_color": primary, "products": products}


@api_router.get("/public/product/{slug}")
async def get_public_product(slug: str):
    """Public product detail by slug + increments view counter"""
    doc = await db.products.find_one({"slug": slug, "is_public": True})
    if not doc:
        # Fallback: prova ad usare l'id (per retrocompat con prodotti senza slug)
        try:
            doc = await db.products.find_one({"_id": ObjectId(slug), "is_public": True})
        except Exception:
            doc = None
    if not doc:
        raise HTTPException(status_code=404, detail="Prodotto non trovato")
    # Increment view counter (non blocca la risposta in caso di errore)
    try:
        await db.products.update_one({"_id": doc["_id"]}, {"$inc": {"views": 1}})
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        await db.product_views.update_one(
            {"product_id": str(doc["_id"]), "date": today},
            {"$inc": {"count": 1}},
            upsert=True
        )
    except Exception:
        pass
    settings = await db.site_settings.find_one({"_id": "global"})
    brand = settings.get("brand_name", "Artes&Tramas") if settings else "Artes&Tramas"
    primary = settings.get("primary_color", "#f97316") if settings else "#f97316"
    return {
        "brand_name": brand,
        "primary_color": primary,
        "product": _serialize_product(doc, include_long=True)
    }


class ProductInquiry(BaseModel):
    product_id: Optional[str] = None
    product_name: str = ""
    customer_name: str
    customer_email: str
    customer_phone: str = ""
    message: str
    is_custom: bool = False
    # Nuovi campi shop avanzato
    selected_color: str = ""
    selected_material: str = ""
    selected_size: str = ""
    custom_text: str = ""
    inquiry_type: str = "info"  # info | quote (preventivo)

@api_router.post("/public/product-inquiry")
async def product_inquiry(inquiry: ProductInquiry):
    """Send inquiry email for a product or custom request"""
    if inquiry.is_custom:
        subject_prefix = "Richiesta Personalizzata"
    elif inquiry.inquiry_type == "quote":
        subject_prefix = f"Richiesta Preventivo: {inquiry.product_name}"
    else:
        subject_prefix = f"Richiesta Info: {inquiry.product_name}"

    # Costruisci righe varianti / personalizzazione
    variant_rows = ""
    if inquiry.selected_color:
        variant_rows += f"<tr><td style='padding:8px;color:#666;'>Colore:</td><td style='padding:8px;font-weight:bold;'>{inquiry.selected_color}</td></tr>"
    if inquiry.selected_material:
        variant_rows += f"<tr><td style='padding:8px;color:#666;'>Materiale:</td><td style='padding:8px;font-weight:bold;'>{inquiry.selected_material}</td></tr>"
    if inquiry.selected_size:
        variant_rows += f"<tr><td style='padding:8px;color:#666;'>Dimensione:</td><td style='padding:8px;font-weight:bold;'>{inquiry.selected_size}</td></tr>"
    custom_block = ""
    if inquiry.custom_text:
        custom_block = f"""
        <div style="margin-top:12px;padding:12px;background:#fff7ed;border-left:3px solid #f97316;border-radius:4px;">
            <p style="font-size:12px;color:#92400e;margin:0 0 4px;font-weight:bold;">Personalizzazione richiesta:</p>
            <p style="font-size:14px;margin:0;color:#1f2937;">{inquiry.custom_text}</p>
        </div>"""

    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;">
        <div style="background:linear-gradient(135deg,#f97316,#ea580c);padding:20px;text-align:center;">
            <h2 style="color:white;margin:0;">{subject_prefix}</h2>
        </div>
        <div style="padding:20px;background:white;">
            <table style="width:100%;font-size:14px;">
                <tr><td style="padding:8px;color:#666;width:120px;">Nome:</td><td style="padding:8px;font-weight:bold;">{inquiry.customer_name}</td></tr>
                <tr><td style="padding:8px;color:#666;">Email:</td><td style="padding:8px;"><a href="mailto:{inquiry.customer_email}">{inquiry.customer_email}</a></td></tr>
                {"<tr><td style='padding:8px;color:#666;'>Telefono:</td><td style='padding:8px;'>" + inquiry.customer_phone + "</td></tr>" if inquiry.customer_phone else ""}
                {"<tr><td style='padding:8px;color:#666;'>Prodotto:</td><td style='padding:8px;font-weight:bold;'>" + inquiry.product_name + "</td></tr>" if inquiry.product_name else ""}
                {variant_rows}
            </table>
            {custom_block}
            <div style="margin-top:15px;padding:15px;background:#f8fafc;border-radius:8px;">
                <p style="font-size:13px;color:#666;margin:0 0 5px;">Messaggio:</p>
                <p style="font-size:14px;margin:0;white-space:pre-wrap;">{inquiry.message}</p>
            </div>
        </div>
    </div>"""

    send_html_email(to_email="info@artestramas3d.it", subject=f"{subject_prefix} - {inquiry.customer_name}", html_content=html)

    await db.inquiries.insert_one({
        "product_id": inquiry.product_id,
        "product_name": inquiry.product_name,
        "customer_name": inquiry.customer_name,
        "customer_email": inquiry.customer_email,
        "customer_phone": inquiry.customer_phone,
        "message": inquiry.message,
        "is_custom": inquiry.is_custom,
        "inquiry_type": inquiry.inquiry_type,
        "selected_color": inquiry.selected_color,
        "selected_material": inquiry.selected_material,
        "selected_size": inquiry.selected_size,
        "custom_text": inquiry.custom_text,
        "status": "nuova",
        "created_at": datetime.now(timezone.utc).isoformat()
    })

    return {"message": "Richiesta inviata con successo"}

@api_router.get("/public/landing")
async def get_public_landing():
    """Landing page data - no auth required"""
    settings = await db.site_settings.find_one({"_id": "global"})
    landing = await db.landing_settings.find_one({"_id": "global"})
    brand = settings.get("brand_name", "Artes&Tramas") if settings else "Artes&Tramas"
    primary = settings.get("primary_color", "#f97316") if settings else "#f97316"
    data = {
        "brand_name": brand,
        "primary_color": primary,
        "hero_title": landing.get("hero_title", "") if landing else "",
        "hero_subtitle": landing.get("hero_subtitle", "") if landing else "",
        "about_text": landing.get("about_text", "") if landing else "",
        "services": landing.get("services", []) if landing else [],
        "contact_email": landing.get("contact_email", "") if landing else "",
        "contact_phone": landing.get("contact_phone", "") if landing else "",
        "social_instagram": landing.get("social_instagram", "") if landing else "",
        "social_facebook": landing.get("social_facebook", "") if landing else "",
    }
    # Include public products as portfolio
    products = []
    async for doc in db.products.find({"is_public": True}).sort("created_at", -1).limit(12):
        products.append({
            "name": doc.get("name", ""),
            "description": doc.get("description", ""),
            "price": doc.get("price", 0),
            "photo": doc.get("photo", ""),
            "category": doc.get("category", ""),
        })
    data["portfolio"] = products
    return data

class ContactFormRequest(BaseModel):
    name: str
    email: str
    message: str
    phone: str = ""

@api_router.post("/public/contact")
async def submit_contact_form(form: ContactFormRequest):
    """Public contact form - sends email to info@artestramas3d.it"""
    # Save to DB
    await db.contact_requests.insert_one({
        "name": form.name,
        "email": form.email,
        "phone": form.phone,
        "message": form.message,
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    # Send email notification to info@artestramas3d.it
    send_email(
        to_email="info@artestramas3d.it",
        subject=f"Nuova richiesta preventivo da {form.name}",
        body=f"Nome: {form.name}\nEmail: {form.email}\nTelefono: {form.phone}\n\nMessaggio:\n{form.message}"
    )
    return {"message": "Richiesta inviata con successo"}

# Landing Settings (Admin)
class LandingSettingsUpdate(BaseModel):
    hero_title: Optional[str] = None
    hero_subtitle: Optional[str] = None
    about_text: Optional[str] = None
    services: Optional[List[str]] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    social_instagram: Optional[str] = None
    social_facebook: Optional[str] = None

@api_router.get("/admin/landing-settings")
async def get_landing_settings(current_user: dict = Depends(require_admin)):
    doc = await db.landing_settings.find_one({"_id": "global"})
    if not doc:
        return {"hero_title": "", "hero_subtitle": "", "about_text": "", "services": [], "contact_email": "", "contact_phone": "", "social_instagram": "", "social_facebook": ""}
    return {k: doc.get(k, "") for k in ["hero_title", "hero_subtitle", "about_text", "services", "contact_email", "contact_phone", "social_instagram", "social_facebook"]}

@api_router.put("/admin/landing-settings")
async def update_landing_settings(settings: LandingSettingsUpdate, current_user: dict = Depends(require_admin)):
    update_data = {k: v for k, v in settings.model_dump().items() if v is not None}
    if update_data:
        await db.landing_settings.update_one({"_id": "global"}, {"$set": update_data}, upsert=True)
    doc = await db.landing_settings.find_one({"_id": "global"})
    return {k: doc.get(k, "") for k in ["hero_title", "hero_subtitle", "about_text", "services", "contact_email", "contact_phone", "social_instagram", "social_facebook"]}

# Admin - Contact Requests
@api_router.get("/admin/contact-requests")
async def get_contact_requests(current_user: dict = Depends(require_admin)):
    result = []
    async for doc in db.contact_requests.find().sort("created_at", -1).limit(50):
        result.append({
            "id": str(doc["_id"]),
            "name": doc.get("name", ""),
            "email": doc.get("email", ""),
            "phone": doc.get("phone", ""),
            "message": doc.get("message", ""),
            "created_at": doc.get("created_at", "")
        })
    return result

# ========== BAMBU STUDIO .3MF IMPORT ==========

def _parse_time_string(time_str):
    """Parse time strings like '2h 36m 25s', '1h 30m', etc. Returns seconds."""
    secs = 0
    h = re.search(r'(\d+)\s*h', time_str)
    m = re.search(r'(\d+)\s*m', time_str)
    s = re.search(r'(\d+)\s*s', time_str)
    if h: secs += int(h.group(1)) * 3600
    if m: secs += int(m.group(1)) * 60
    if s: secs += int(s.group(1))
    return secs

MAX_3MF_UPLOAD = 50 * 1024 * 1024
MAX_3MF_MEMBERS = 3000
MAX_3MF_TOTAL = 2 * 1024 * 1024 * 1024
MAX_3MF_MEMBER_READ = 32 * 1024 * 1024
MAX_3MF_RATIO = 200

def _check_3mf_archive(zf):
    infos = zf.infolist()
    if len(infos) > MAX_3MF_MEMBERS:
        raise HTTPException(status_code=400, detail="Archivio .3mf non valido: troppi file")
    if sum(i.file_size for i in infos) > MAX_3MF_TOTAL:
        raise HTTPException(status_code=400, detail="Archivio .3mf non valido: contenuto decompresso troppo grande")
    for i in infos:
        if i.file_size > 10 * 1024 * 1024 and i.compress_size and i.file_size / i.compress_size > MAX_3MF_RATIO:
            raise HTTPException(status_code=400, detail="Archivio .3mf non valido: compressione anomala")

def _zip_read(zf, name, limit=MAX_3MF_MEMBER_READ):
    with zf.open(name) as fh:
        data = fh.read(limit + 1)
    if len(data) > limit and not name.endswith('.gcode'):
        raise ValueError("member too large")
    return data[:limit]

def _parse_3mf_zip(zf):
    """Multi-slicer 3MF parser: Bambu Studio, OrcaSlicer, Creality Print, PrusaSlicer, Cura"""
    result = {"plates": [], "total_time_seconds": 0, "total_filament_grams": 0}
    file_list = zf.namelist()
    logger.info(f"3MF files: {file_list}")

    # === Strategy 1: Bambu/Orca plate JSON (Metadata/plate_*.json) ===
    has_plate_json = False
    for name in file_list:
        if name.startswith('Metadata/plate_') and name.endswith('.json'):
            has_plate_json = True
            try:
                plate_data = json.loads(_zip_read(zf, name).decode('utf-8'))
                plate_info = {"plate": name, "print_time_seconds": 0, "filament_grams": 0, "filament_details": []}

                raw_time = plate_data.get("prediction", plate_data.get("print_time", 0))
                if isinstance(raw_time, (int, float)):
                    plate_info["print_time_seconds"] = int(raw_time)
                elif isinstance(raw_time, str):
                    plate_info["print_time_seconds"] = _parse_time_string(raw_time)

                filament_data = plate_data.get("filament", [])
                total_grams = 0
                items = filament_data if isinstance(filament_data, list) else (filament_data.values() if isinstance(filament_data, dict) else [])
                for f in items:
                    if not isinstance(f, dict):
                        continue
                    g = float(f.get("used_g", f.get("g", 0)) or 0)
                    if g == 0:
                        used_m = float(f.get("used_m", 0) or 0)
                        if used_m > 0:
                            diameter = float(f.get("diameter", 1.75) or 1.75)
                            density = float(f.get("density", 1.24) or 1.24)
                            radius_cm = (diameter / 2) / 10
                            length_cm = used_m / 10
                            volume_cm3 = 3.14159 * radius_cm * radius_cm * length_cm
                            g = volume_cm3 * density
                    total_grams += g
                    plate_info["filament_details"].append({
                        "type": f.get("type", f.get("filament_type", "")),
                        "color": f.get("color", ""),
                        "grams": round(g, 2)
                    })

                if total_grams == 0:
                    weight = plate_data.get("weight", 0)
                    if weight:
                        total_grams = float(weight)

                # Only add plate if it has actual data
                if plate_info["print_time_seconds"] > 0 or total_grams > 0:
                    plate_info["filament_grams"] = round(total_grams, 2)
                    plate_info["print_time_hours"] = round(plate_info["print_time_seconds"] / 3600, 2)
                    result["plates"].append(plate_info)
                    result["total_time_seconds"] += plate_info["print_time_seconds"]
                    result["total_filament_grams"] += total_grams
            except Exception as e:
                logger.warning(f"Errore parsing plate {name}: {e}")

    if result["total_time_seconds"] > 0 or result["total_filament_grams"] > 0:
        return result

    # === Strategy 2: Bambu/Orca slice_info.config (XML metadata) ===
    for name in file_list:
        if 'slice_info' in name.lower():
            try:
                content = _zip_read(zf, name).decode('utf-8', errors='ignore')
                
                # Try XML parsing first (Bambu Studio v2.x format)
                try:
                    root = ET.fromstring(content)
                    for plate_elem in root.iter('plate'):
                        time_secs = 0
                        weight_g = 0.0
                        filament_details = []
                        
                        for meta in plate_elem.findall('metadata'):
                            key = meta.get('key', '')
                            val = meta.get('value', '')
                            if key == 'prediction' and val:
                                try:
                                    time_secs = int(float(val))
                                except ValueError:
                                    time_secs = _parse_time_string(val)
                            elif key == 'weight' and val:
                                try:
                                    weight_g = float(val.replace(',', '.'))
                                except ValueError:
                                    pass
                        
                        # Parse filament elements
                        filament_total_g = 0
                        for fil in plate_elem.findall('filament'):
                            g = float(fil.get('used_g', 0) or 0)
                            filament_details.append({
                                "type": fil.get('type', ''),
                                "color": fil.get('color', ''),
                                "grams": round(g, 2)
                            })
                            filament_total_g += g
                        
                        # Use filament sum if available, otherwise use weight from metadata
                        if filament_total_g > 0:
                            weight_g = filament_total_g
                        
                        if time_secs > 0 or weight_g > 0:
                            result["total_time_seconds"] = time_secs
                            result["total_filament_grams"] = round(weight_g, 2)
                            result["plates"].append({
                                "plate": name,
                                "print_time_seconds": time_secs,
                                "print_time_hours": round(time_secs / 3600, 2),
                                "filament_grams": round(weight_g, 2),
                                "filament_details": filament_details
                            })
                            return result
                except ET.ParseError:
                    pass
                
                # Fallback: comment-style parsing (older format)
                time_match = re.search(r'estimated printing time.*?=\s*(.+)', content)
                weight_match = re.search(r'total filament used \[g\]\s*=\s*([\d.]+)', content)
                length_match = re.search(r'filament used \[mm\]\s*=\s*([\d.]+)', content)
                if time_match:
                    result["total_time_seconds"] = _parse_time_string(time_match.group(1))
                if weight_match:
                    g = float(weight_match.group(1))
                    if g > 0:
                        result["total_filament_grams"] = g
                if result["total_filament_grams"] == 0 and length_match:
                    length_mm = float(length_match.group(1))
                    radius_cm = (1.75 / 2) / 10
                    length_cm = length_mm / 10
                    result["total_filament_grams"] = round(3.14159 * radius_cm * radius_cm * length_cm * 1.24, 2)
                if result["total_time_seconds"] > 0 or result["total_filament_grams"] > 0:
                    result["plates"].append({
                        "plate": name,
                        "print_time_seconds": result["total_time_seconds"],
                        "print_time_hours": round(result["total_time_seconds"] / 3600, 2),
                        "filament_grams": result["total_filament_grams"],
                        "filament_details": []
                    })
                    return result
            except Exception as e:
                logger.warning(f"Errore parsing slice_info {name}: {e}")

    # === Strategy 3: Creality Print PrintTicket.xml ===
    for name in file_list:
        if 'printticket' in name.lower() or name == '3D/PrintTicket.xml':
            try:
                xml_content = _zip_read(zf, name).decode('utf-8', errors='ignore')
                root = ET.fromstring(xml_content)
                # Search recursively for filament and time data
                for elem in root.iter():
                    tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                    if tag == 'Weight' and elem.text:
                        try:
                            result["total_filament_grams"] = round(float(elem.text), 2)
                        except ValueError:
                            pass
                    if tag == 'EstimatedPrintTime' and elem.text:
                        try:
                            result["total_time_seconds"] = int(float(elem.text))
                        except ValueError:
                            pass
                if result["total_time_seconds"] > 0 or result["total_filament_grams"] > 0:
                    result["plates"].append({
                        "plate": name,
                        "print_time_seconds": result["total_time_seconds"],
                        "print_time_hours": round(result["total_time_seconds"] / 3600, 2),
                        "filament_grams": result["total_filament_grams"],
                        "filament_details": []
                    })
                    return result
            except Exception as e:
                logger.warning(f"Errore parsing PrintTicket {name}: {e}")

    # === Strategy 4: Creality Print XML model metadata ===
    for name in file_list:
        if name.endswith('.model') or (name.endswith('.xml') and '3d' in name.lower()):
            try:
                xml_content = _zip_read(zf, name).decode('utf-8', errors='ignore')
                root = ET.fromstring(xml_content)
                for elem in root.iter():
                    tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                    if tag == 'metadata' or tag == 'meta':
                        attr_name = elem.get('name', '').lower()
                        val = elem.text or elem.get('value', '')
                        if not val:
                            continue
                        if 'weight' in attr_name and 'filament' in attr_name:
                            try:
                                result["total_filament_grams"] = round(float(val), 2)
                            except ValueError:
                                pass
                        if 'time' in attr_name and ('print' in attr_name or 'estimated' in attr_name):
                            try:
                                result["total_time_seconds"] = int(float(val))
                            except ValueError:
                                result["total_time_seconds"] = _parse_time_string(val)
            except Exception:
                pass

    if result["total_time_seconds"] > 0 or result["total_filament_grams"] > 0:
        result["plates"].append({
            "plate": "xml_metadata",
            "print_time_seconds": result["total_time_seconds"],
            "print_time_hours": round(result["total_time_seconds"] / 3600, 2),
            "filament_grams": result["total_filament_grams"],
            "filament_details": []
        })
        return result

    # === Strategy 5: GCode comments (all slicers) ===
    for name in file_list:
        if name.endswith('.gcode'):
            try:
                gcode = _zip_read(zf, name, 200000).decode('utf-8', errors='ignore')[:50000]
                time_secs = 0
                weight_g = 0.0

                # Bambu v2: "; total estimated time: 11m 42s" or "; model printing time: 4m 43s"
                t0 = re.search(r'; total estimated time:\s*(.+?)(?:;|$)', gcode)
                if t0:
                    time_secs = _parse_time_string(t0.group(1))
                if time_secs == 0:
                    t0b = re.search(r'; model printing time:\s*(.+?)(?:;|$)', gcode)
                    if t0b:
                        time_secs = _parse_time_string(t0b.group(1))

                # Bambu/Orca: "; estimated printing time (normal mode) = 2h 36m 25s"
                if time_secs == 0:
                    t1 = re.search(r'; estimated printing time.*?=\s*(.+)', gcode)
                    if t1:
                        time_secs = _parse_time_string(t1.group(1))

                # Creality: ";TIME:9185" or ";TIME:<9185.19>"
                if time_secs == 0:
                    t2 = re.search(r';TIME:<?(\d+\.?\d*)>?', gcode)
                    if t2:
                        time_secs = int(float(t2.group(1)))

                # Cura/PrusaSlicer: ";TIME_ELAPSED:9185"
                if time_secs == 0:
                    t3 = re.search(r';TIME_ELAPSED:([\d.]+)', gcode)
                    if t3:
                        time_secs = int(float(t3.group(1)))

                # PrusaSlicer: "; estimated printing time = 2h 36m 25s"
                if time_secs == 0:
                    t4 = re.search(r'; estimated printing time\s*=\s*(.+)', gcode)
                    if t4:
                        time_secs = _parse_time_string(t4.group(1))

                # Bambu: "; total filament used [g] = 43.85"
                w1 = re.search(r'; total filament used \[g\]\s*=\s*([\d.]+)', gcode)
                if w1:
                    weight_g = float(w1.group(1))

                # Bambu v2: "; total filament weight [g] : 1.13"
                if weight_g == 0:
                    w1b = re.search(r'; total filament weight \[g\]\s*:\s*([\d.]+)', gcode)
                    if w1b:
                        weight_g = float(w1b.group(1))

                # Creality: ";Filament Weight:25.58"
                if weight_g == 0:
                    w2 = re.search(r';Filament Weight:([\d.]+)', gcode)
                    if w2:
                        weight_g = float(w2.group(1))

                # Fallback: ";Filament used: 8.57m" or "; filament used [mm] = 14664"
                if weight_g == 0:
                    w3 = re.search(r';Filament used:([\d.]+)m', gcode)
                    w4 = re.search(r'; filament used \[mm\]\s*=\s*([\d.]+)', gcode)
                    length_mm = 0
                    if w3:
                        length_mm = float(w3.group(1)) * 1000
                    elif w4:
                        length_mm = float(w4.group(1))
                    if length_mm > 0:
                        radius_cm = (1.75 / 2) / 10
                        length_cm = length_mm / 10
                        weight_g = round(3.14159 * radius_cm * radius_cm * length_cm * 1.24, 2)

                if time_secs > 0 or weight_g > 0:
                    result["total_time_seconds"] = time_secs
                    result["total_filament_grams"] = round(weight_g, 2)
                    result["plates"].append({
                        "plate": name,
                        "print_time_seconds": time_secs,
                        "print_time_hours": round(time_secs / 3600, 2),
                        "filament_grams": round(weight_g, 2),
                        "filament_details": []
                    })
                    return result
            except Exception:
                pass

    return result

@api_router.post("/import/3mf")
async def import_3mf(file: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    """Parse .3mf file from Bambu Studio, OrcaSlicer, Creality Print, PrusaSlicer, Cura"""
    if not file.filename.endswith('.3mf'):
        raise HTTPException(status_code=400, detail="Il file deve essere in formato .3mf")

    content = await file.read(MAX_3MF_UPLOAD + 1)
    if len(content) > MAX_3MF_UPLOAD:
        raise HTTPException(status_code=400, detail="File troppo grande (max 50MB)")

    try:
        with zipfile.ZipFile(io.BytesIO(content), 'r') as zf:
            _check_3mf_archive(zf)
            result = _parse_3mf_zip(zf)

        result["total_time_hours"] = round(result["total_time_seconds"] / 3600, 2)
        result["total_filament_grams"] = round(result["total_filament_grams"], 2)

        if not result["plates"]:
            # Detect why no data was found
            file_list = []
            with zipfile.ZipFile(io.BytesIO(content), 'r') as zf:
                file_list = zf.namelist()
            has_gcode = any(n.endswith('.gcode') for n in file_list)
            has_plate_json = any(n.startswith('Metadata/plate_') and n.endswith('.json') for n in file_list)
            has_model = any(n.endswith('.model') for n in file_list)
            
            if has_model and has_plate_json and not has_gcode:
                # Bambu Studio project saved but NOT exported as sliced file
                raise HTTPException(status_code=400, detail="Questo file .3mf è un progetto Bambu Studio/OrcaSlicer ma NON contiene i dati di slicing. Per importare tempo e grammi devi: 1) Fare lo Slicing nel slicer 2) Usare 'File → Esporta → Esporta file piatto slicato' (NON 'Salva progetto')")
            elif has_model and not has_gcode and not has_plate_json:
                raise HTTPException(status_code=400, detail="Il file .3mf contiene solo il modello 3D ma non i dati di stampa. Devi prima eseguire lo SLICING nel tuo slicer (Bambu Studio, OrcaSlicer, Creality Print) e poi esportare il file .3mf.")
            else:
                raise HTTPException(status_code=400, detail="Nessun dato di stampa trovato nel file .3mf. Assicurati di aver eseguito lo slicing e di esportare il file slicato (non il progetto).")

        return result
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Il file non è un archivio .3mf valido")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Errore parsing .3mf: {type(e).__name__}")
        raise HTTPException(status_code=400, detail="Impossibile analizzare il file .3mf: file non valido o non supportato")

# Admin - Stats
@api_router.get("/admin/stats")
async def admin_get_stats(current_user: dict = Depends(require_admin)):
    total_users = await db.users.count_documents({})
    verified_users = await db.users.count_documents({"email_verified": True})
    # Count legacy users (without email_verified field) as verified
    legacy_users = await db.users.count_documents({"email_verified": {"$exists": False}})
    total_sales = await db.sales.count_documents({})
    total_newsletters = await db.newsletters.count_documents({})
    return {
        "total_users": total_users,
        "verified_users": verified_users + legacy_users,
        "unverified_users": total_users - verified_users - legacy_users,
        "total_sales": total_sales,
        "total_newsletters": total_newsletters
    }


# ========== CLIENTS / RUBRICA ==========
class ClientCreate(BaseModel):
    name: str
    surname: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    notes: str = ""

@api_router.get("/clients")
async def get_clients(current_user: dict = Depends(get_current_user)):
    clients = []
    async for doc in db.clients.find({"user_id": current_user["id"]}).sort("name", 1):
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        clients.append(doc)
    return clients

@api_router.post("/clients")
async def create_client(client: ClientCreate, current_user: dict = Depends(get_current_user)):
    doc = {
        "user_id": current_user["id"],
        **client.dict(),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.clients.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc

@api_router.put("/clients/{client_id}")
async def update_client(client_id: str, client: ClientCreate, current_user: dict = Depends(get_current_user)):
    result = await db.clients.update_one(
        {"_id": ObjectId(client_id), "user_id": current_user["id"]},
        {"$set": client.dict()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    return {"message": "Cliente aggiornato"}

@api_router.delete("/clients/{client_id}")
async def delete_client(client_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.clients.delete_one({"_id": ObjectId(client_id), "user_id": current_user["id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    return {"message": "Cliente eliminato"}

@api_router.get("/clients/{client_id}/sales")
async def get_client_sales(client_id: str, current_user: dict = Depends(get_current_user)):
    sales = []
    async for doc in db.sales.find({"user_id": current_user["id"], "client_id": client_id}).sort("date", -1):
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        sales.append(doc)
    return sales

# ========== BUSINESS SETTINGS ==========
class BusinessSettings(BaseModel):
    company_name: str = ""
    address: str = ""
    city: str = ""
    zip_code: str = ""
    vat_number: str = ""
    phone: str = ""
    email: str = ""
    logo_base64: str = ""

@api_router.get("/business-settings")
async def get_business_settings(current_user: dict = Depends(get_current_user)):
    settings = await db.business_settings.find_one({"user_id": current_user["id"]})
    if not settings:
        return {"company_name": "", "address": "", "city": "", "zip_code": "", "vat_number": "", "phone": "", "email": "", "logo_base64": ""}
    settings.pop("_id", None)
    return settings

@api_router.put("/business-settings")
async def update_business_settings(data: BusinessSettings, current_user: dict = Depends(get_current_user)):
    await db.business_settings.update_one(
        {"user_id": current_user["id"]},
        {"$set": {**data.dict(), "user_id": current_user["id"]}},
        upsert=True
    )
    return {"message": "Dati aziendali aggiornati"}

# ========== QUOTE / PREVENTIVO PDF ==========
class QuoteItem(BaseModel):
    description: str
    quantity: int = 1
    unit_price: float

class QuoteCreate(BaseModel):
    client_id: Optional[str] = None
    client_name: str = ""
    items: List[QuoteItem]
    notes: str = ""
    valid_days: int = 30
    sale_id: Optional[str] = None  # Se generato da una vendita esistente

@api_router.post("/quotes/generate-pdf")
async def generate_quote_pdf(quote: QuoteCreate, current_user: dict = Depends(get_current_user)):
    # Get business settings
    biz = await db.business_settings.find_one({"user_id": current_user["id"]})
    if not biz:
        biz = {}
    
    # Get client info
    client = None
    if quote.client_id:
        client = await db.clients.find_one({"_id": ObjectId(quote.client_id), "user_id": current_user["id"]})
    
    client_name = client.get("name", "") + " " + client.get("surname", "") if client else quote.client_name
    client_address = client.get("address", "") if client else ""
    client_email = client.get("email", "") if client else ""
    client_phone = client.get("phone", "") if client else ""
    
    now = datetime.now(timezone.utc)
    quote_number = f"PRV-{now.strftime('%Y%m%d')}-{now.strftime('%H%M%S')}"
    valid_until = (now + timedelta(days=quote.valid_days)).strftime("%d/%m/%Y")
    
    # Calculate totals
    subtotal = sum(item.quantity * item.unit_price for item in quote.items)
    
    # Save quote to DB
    quote_doc = {
        "user_id": current_user["id"],
        "quote_number": quote_number,
        "client_id": quote.client_id,
        "client_name": client_name.strip(),
        "items": [i.dict() for i in quote.items],
        "subtotal": round(subtotal, 2),
        "notes": quote.notes,
        "valid_until": valid_until,
        "sale_id": quote.sale_id,
        "created_at": now.isoformat()
    }
    await db.quotes.insert_one(quote_doc)
    quote_doc.pop("_id", None)
    
    # Generate HTML for PDF
    logo_html = ""
    if biz.get("logo_base64"):
        logo_html = f'<img src="{biz["logo_base64"]}" style="max-height:60px;max-width:200px;" />'
    
    items_html = ""
    for item in quote.items:
        total = item.quantity * item.unit_price
        items_html += f"""
        <tr>
            <td style="padding:8px 12px;border-bottom:1px solid #eee;">{item.description}</td>
            <td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:center;">{item.quantity}</td>
            <td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;">&euro;{item.unit_price:.2f}</td>
            <td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;font-weight:bold;">&euro;{total:.2f}</td>
        </tr>"""
    
    client_block = ""
    if client_name.strip():
        client_lines = [f"<strong>{client_name.strip()}</strong>"]
        if client_address: client_lines.append(client_address)
        if client_email: client_lines.append(client_email)
        if client_phone: client_lines.append(client_phone)
        client_block = f'<div style="margin-bottom:20px;">{"<br/>".join(client_lines)}</div>'
    
    biz_name = biz.get("company_name", "")
    biz_lines = []
    if biz.get("address"): biz_lines.append(biz["address"])
    if biz.get("city") or biz.get("zip_code"): biz_lines.append(f'{biz.get("zip_code","")} {biz.get("city","")}'.strip())
    if biz.get("vat_number"): biz_lines.append(f'P.IVA: {biz["vat_number"]}')
    if biz.get("phone"): biz_lines.append(f'Tel: {biz["phone"]}')
    if biz.get("email"): biz_lines.append(biz["email"])
    
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
body {{ font-family: Arial, sans-serif; color: #333; margin: 0; padding: 30px; }}
.header {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 30px; border-bottom: 2px solid #f97316; padding-bottom: 20px; }}
.company {{ text-align: right; font-size: 13px; color: #555; line-height: 1.6; }}
.company h2 {{ color: #333; margin: 0 0 5px; font-size: 18px; }}
.quote-info {{ background: #fff7ed; padding: 15px; border-radius: 8px; margin-bottom: 20px; display: flex; justify-content: space-between; }}
.quote-info div {{ font-size: 13px; }}
.quote-info strong {{ color: #ea580c; }}
table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
th {{ background: #f97316; color: white; padding: 10px 12px; text-align: left; font-size: 13px; }}
th:nth-child(2), th:nth-child(3), th:nth-child(4) {{ text-align: center; }}
th:last-child {{ text-align: right; }}
td {{ font-size: 13px; }}
.total-row {{ font-size: 18px; text-align: right; padding: 15px 0; border-top: 2px solid #f97316; }}
.notes {{ background: #f8fafc; padding: 15px; border-radius: 8px; margin-top: 20px; font-size: 12px; color: #555; }}
.footer {{ text-align: center; margin-top: 40px; font-size: 11px; color: #999; border-top: 1px solid #eee; padding-top: 15px; }}
</style></head><body>
<div class="header">
    <div>{logo_html}</div>
    <div class="company">
        <h2>{biz_name}</h2>
        {'<br/>'.join(biz_lines)}
    </div>
</div>
<div class="quote-info">
    <div>
        <strong>PREVENTIVO {quote_number}</strong><br/>
        Data: {now.strftime("%d/%m/%Y")}<br/>
        Valido fino al: {valid_until}
    </div>
    <div style="text-align:right;">
        {client_block}
    </div>
</div>
<table>
    <thead>
        <tr><th>Descrizione</th><th>Qta</th><th>Prezzo Unit.</th><th>Totale</th></tr>
    </thead>
    <tbody>
        {items_html}
    </tbody>
</table>
<div class="total-row">
    <strong>TOTALE: &euro;{subtotal:.2f}</strong>
</div>
{"<div class='notes'><strong>Note:</strong> " + quote.notes + "</div>" if quote.notes else ""}
<div class="footer">{biz_name} {(' - ' + biz.get('vat_number','')) if biz.get('vat_number') else ''}</div>
</body></html>"""
    
    return {"html": html, "quote_number": quote_number, "total": round(subtotal, 2)}

@api_router.get("/quotes")
async def get_quotes(current_user: dict = Depends(get_current_user)):
    quotes = []
    async for doc in db.quotes.find({"user_id": current_user["id"]}).sort("created_at", -1):
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        quotes.append(doc)
    return quotes


@api_router.get("/quotes/sales-map")
async def get_quotes_sales_map(current_user: dict = Depends(get_current_user)):
    """Ritorna un mapping sale_id -> [quote_number, ...] per l'utente corrente.
    Serve al frontend per mostrare quali vendite hanno gia' un preventivo associato."""
    result = {}
    async for doc in db.quotes.find(
        {"user_id": current_user["id"], "sale_id": {"$ne": None, "$exists": True}},
        {"sale_id": 1, "quote_number": 1, "created_at": 1}
    ).sort("created_at", -1):
        sid = doc.get("sale_id")
        if not sid:
            continue
        result.setdefault(sid, []).append({
            "quote_number": doc.get("quote_number", ""),
            "created_at": doc.get("created_at", "")
        })
    return result

# ========== DEMO VISIT COUNTER ==========
@api_router.post("/public/demo-visit")
async def record_demo_visit():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    await db.demo_visits.update_one(
        {"date": today},
        {"$inc": {"count": 1}},
        upsert=True
    )
    # Also increment total
    await db.demo_visits.update_one(
        {"_id": "total"},
        {"$inc": {"count": 1}},
        upsert=True
    )
    return {"ok": True}

@api_router.get("/admin/demo-stats")
async def get_demo_stats(current_user: dict = Depends(require_admin)):
    total_doc = await db.demo_visits.find_one({"_id": "total"})
    total = total_doc.get("count", 0) if total_doc else 0
    
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_doc = await db.demo_visits.find_one({"date": today})
    today_count = today_doc.get("count", 0) if today_doc else 0
    
    # Last 7 days
    daily = []
    for i in range(7):
        d = (datetime.now(timezone.utc) - timedelta(days=i)).strftime("%Y-%m-%d")
        doc = await db.demo_visits.find_one({"date": d})
        daily.append({"date": d, "count": doc.get("count", 0) if doc else 0})
    
    return {"total": total, "today": today_count, "daily": daily}


# ========== ADMIN - INQUIRIES (Richieste prodotto/personalizzate) ==========

@api_router.get("/admin/inquiries")
async def admin_get_inquiries(current_user: dict = Depends(require_admin)):
    """Lista tutte le richieste prodotti / personalizzate / preventivi"""
    result = []
    async for doc in db.inquiries.find().sort("created_at", -1):
        result.append({
            "id": str(doc["_id"]),
            "product_id": doc.get("product_id"),
            "product_name": doc.get("product_name", ""),
            "customer_name": doc.get("customer_name", ""),
            "customer_email": doc.get("customer_email", ""),
            "customer_phone": doc.get("customer_phone", ""),
            "message": doc.get("message", ""),
            "is_custom": doc.get("is_custom", False),
            "inquiry_type": doc.get("inquiry_type", "info"),
            "selected_color": doc.get("selected_color", ""),
            "selected_material": doc.get("selected_material", ""),
            "selected_size": doc.get("selected_size", ""),
            "custom_text": doc.get("custom_text", ""),
            "status": doc.get("status", "nuova"),
            "admin_note": doc.get("admin_note", ""),
            "created_at": doc.get("created_at", "")
        })
    return result


class InquiryStatusUpdate(BaseModel):
    status: str  # nuova | in_lavorazione | preventivo_inviato | chiusa
    admin_note: Optional[str] = None


@api_router.put("/admin/inquiries/{inquiry_id}")
async def admin_update_inquiry(inquiry_id: str, update: InquiryStatusUpdate, current_user: dict = Depends(require_admin)):
    valid = {"nuova", "in_lavorazione", "preventivo_inviato", "chiusa"}
    if update.status not in valid:
        raise HTTPException(status_code=400, detail="Stato non valido")
    upd = {"status": update.status}
    if update.admin_note is not None:
        upd["admin_note"] = update.admin_note
    await db.inquiries.update_one({"_id": ObjectId(inquiry_id)}, {"$set": upd})
    return {"message": "Richiesta aggiornata"}


@api_router.delete("/admin/inquiries/{inquiry_id}")
async def admin_delete_inquiry(inquiry_id: str, current_user: dict = Depends(require_admin)):
    await db.inquiries.delete_one({"_id": ObjectId(inquiry_id)})
    return {"message": "Richiesta eliminata"}


# ========== ADMIN - PRODUCT ANALYTICS ==========

@api_router.get("/admin/product-stats")
async def admin_product_stats(current_user: dict = Depends(require_admin)):
    """Top prodotti per visualizzazioni + inquiries totali per prodotto"""
    # Aggrega inquiry per product_name
    inquiry_counts = {}
    async for doc in db.inquiries.find({"is_custom": {"$ne": True}}):
        name = doc.get("product_name") or "(senza nome)"
        inquiry_counts[name] = inquiry_counts.get(name, 0) + 1

    # Top prodotti per views
    top = []
    async for doc in db.products.find({}).sort("views", -1).limit(10):
        photos = doc.get("photos", [])
        if not photos and doc.get("photo"):
            photos = [doc["photo"]]
        name = doc.get("name", "")
        top.append({
            "id": str(doc["_id"]),
            "name": name,
            "slug": doc.get("slug", ""),
            "photo": photos[0] if photos else "",
            "price": doc.get("price", 0),
            "views": doc.get("views", 0),
            "inquiries": inquiry_counts.get(name, 0),
            "is_public": doc.get("is_public", True)
        })

    total_inquiries = await db.inquiries.count_documents({})
    custom_requests = await db.inquiries.count_documents({"is_custom": True})
    quote_requests = await db.inquiries.count_documents({"inquiry_type": "quote"})

    return {
        "top_products": top,
        "total_inquiries": total_inquiries,
        "custom_requests": custom_requests,
        "quote_requests": quote_requests
    }


# ========== ADMIN - PAGE ANALYTICS (Visite uniche per pagina) ==========

class PageViewIn(BaseModel):
    path: str
    referrer: str = ""
    visitor_id: Optional[str] = None  # ID stabile generato dal frontend (localStorage)

@api_router.post("/track/page-view")
async def track_page_view(view: PageViewIn, request: Request):
    """Endpoint pubblico (no auth) per tracciare ogni navigazione del frontend.
    Aggrega per (path, data) e conta visite totali + visitatori unici."""
    path = (view.path or "/")[:120]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    # ID visitatore: usa quello passato dal frontend, altrimenti fallback su IP+UA
    visitor = view.visitor_id
    if not visitor:
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()
        ua = request.headers.get("user-agent", "")[:80]
        visitor = hashlib.md5(f"{ip}|{ua}".encode()).hexdigest()[:16]

    # Incremento visite totali
    await db.page_views.update_one(
        {"path": path, "date": today},
        {"$inc": {"total": 1}, "$set": {"path": path, "date": today}},
        upsert=True
    )
    # Tentativo di insert sulla collezione visitatori unici per (path, date, visitor)
    try:
        await db.page_views_unique.insert_one({"path": path, "date": today, "visitor": visitor, "created_at": datetime.now(timezone.utc).isoformat()})
        await db.page_views.update_one({"path": path, "date": today}, {"$inc": {"unique": 1}})
    except Exception:
        # Duplicato => visitatore gia' contato oggi su questa pagina
        pass
    return {"ok": True}


@api_router.get("/admin/page-stats")
async def admin_page_stats(days: int = 7, current_user: dict = Depends(require_admin)):
    """Restituisce statistiche per pagina degli ultimi N giorni (default 7)."""
    days = max(1, min(90, days))
    today = datetime.now(timezone.utc)
    cutoff = (today - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    # Aggrega per path
    pipeline = [
        {"$match": {"date": {"$gte": cutoff}}},
        {"$group": {
            "_id": "$path",
            "total_views": {"$sum": "$total"},
            "unique_visitors": {"$sum": "$unique"},
            "days_active": {"$sum": 1}
        }},
        {"$sort": {"unique_visitors": -1}},
        {"$limit": 50}
    ]
    by_page = []
    async for r in db.page_views.aggregate(pipeline):
        by_page.append({
            "path": r["_id"],
            "total_views": r["total_views"],
            "unique_visitors": r["unique_visitors"],
            "days_active": r["days_active"]
        })
    # Trend giornaliero (totale visite + unici per giorno)
    daily = []
    cumulative_unique_today = 0
    daily_pipeline = [
        {"$match": {"date": {"$gte": cutoff}}},
        {"$group": {"_id": "$date", "total": {"$sum": "$total"}, "unique": {"$sum": "$unique"}}},
        {"$sort": {"_id": 1}}
    ]
    async for r in db.page_views.aggregate(daily_pipeline):
        daily.append({"date": r["_id"], "total": r["total"], "unique": r["unique"]})

    total_views = sum(p["total_views"] for p in by_page)
    total_unique = sum(p["unique_visitors"] for p in by_page)
    return {
        "days": days,
        "by_page": by_page,
        "daily": daily,
        "total_views": total_views,
        "total_unique": total_unique
    }


@api_router.delete("/admin/page-stats")
async def admin_page_stats_reset(current_user: dict = Depends(require_admin)):
    """Reset completo delle statistiche page-view (con cautela)."""
    await db.page_views.delete_many({})
    await db.page_views_unique.delete_many({})
    return {"message": "Statistiche resettate"}


# ========== AFFILIATE LINKS ==========

class AffiliateLinkCreate(BaseModel):
    title: str
    url: str
    description: str = ""
    image_url: str = ""  # opzionale (es. logo del partner)
    coupon_code: str = ""  # opzionale (es. ARTES10)
    placements: List[str] = ["guida"]  # guida, shop_footer, calculator, demo
    is_active: bool = True
    sort_order: int = 0

class AffiliateLinkUpdate(BaseModel):
    title: Optional[str] = None
    url: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    coupon_code: Optional[str] = None
    placements: Optional[List[str]] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = None


def _serialize_affiliate(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "title": doc.get("title", ""),
        "url": doc.get("url", ""),
        "description": doc.get("description", ""),
        "image_url": doc.get("image_url", ""),
        "coupon_code": doc.get("coupon_code", ""),
        "placements": doc.get("placements", []),
        "is_active": doc.get("is_active", True),
        "sort_order": doc.get("sort_order", 0),
        "clicks": doc.get("clicks", 0),
        "created_at": doc.get("created_at", "")
    }


@api_router.get("/admin/affiliate-links")
async def admin_get_affiliates(current_user: dict = Depends(require_admin)):
    out = []
    async for doc in db.affiliate_links.find().sort([("sort_order", 1), ("created_at", -1)]):
        out.append(_serialize_affiliate(doc))
    return out


@api_router.post("/admin/affiliate-links")
async def admin_create_affiliate(link: AffiliateLinkCreate, current_user: dict = Depends(require_admin)):
    doc = link.model_dump()
    doc["clicks"] = 0
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    r = await db.affiliate_links.insert_one(doc)
    doc["_id"] = r.inserted_id
    return _serialize_affiliate(doc)


def _parse_affiliate_oid(link_id: str) -> ObjectId:
    try:
        return ObjectId(link_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID link non valido")


@api_router.put("/admin/affiliate-links/{link_id}")
async def admin_update_affiliate(link_id: str, link: AffiliateLinkUpdate, current_user: dict = Depends(require_admin)):
    oid = _parse_affiliate_oid(link_id)
    update = {k: v for k, v in link.model_dump().items() if v is not None}
    result = await db.affiliate_links.update_one({"_id": oid}, {"$set": update})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Link non trovato")
    return {"message": "Link aggiornato"}


@api_router.delete("/admin/affiliate-links/{link_id}")
async def admin_delete_affiliate(link_id: str, current_user: dict = Depends(require_admin)):
    oid = _parse_affiliate_oid(link_id)
    result = await db.affiliate_links.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Link non trovato")
    return {"message": "Link eliminato"}


@api_router.get("/affiliate-links/{placement}")
async def get_affiliate_links_by_placement(placement: str):
    """Endpoint pubblico (no auth) per recuperare i link affiliati attivi per una posizione."""
    valid = {"guida", "shop_footer", "calculator", "demo", "filaments_low_stock", "dashboard"}
    if placement not in valid:
        raise HTTPException(status_code=400, detail="Placement non valido")
    out = []
    async for doc in db.affiliate_links.find({"is_active": True, "placements": {"$in": [placement]}}).sort("sort_order", 1):
        s = _serialize_affiliate(doc)
        # Non esporre clicks pubblicamente
        s.pop("clicks", None)
        out.append(s)
    return out


@api_router.post("/affiliate-links/{link_id}/click")
async def track_affiliate_click(link_id: str):
    """Tracking click (no auth). Restituisce URL di redirect."""
    oid = _parse_affiliate_oid(link_id)
    doc = await db.affiliate_links.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Link non trovato")
    await db.affiliate_links.update_one({"_id": oid}, {"$inc": {"clicks": 1}})
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    await db.affiliate_clicks.insert_one({
        "link_id": link_id,
        "date": today,
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    return {"url": doc.get("url", "")}


@api_router.get("/admin/affiliate-links/stats")
async def admin_affiliate_stats(days: int = 7, current_user: dict = Depends(require_admin)):
    """Statistiche aggregate link affiliati: top link + click giornalieri + totali."""
    days = max(1, min(int(days), 90))
    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=days)
    cutoff_date = cutoff_dt.strftime("%Y-%m-%d")

    # Click per giorno nel periodo
    daily_pipeline = [
        {"$match": {"date": {"$gte": cutoff_date}}},
        {"$group": {"_id": "$date", "clicks": {"$sum": 1}}},
        {"$sort": {"_id": 1}}
    ]
    daily = []
    async for r in db.affiliate_clicks.aggregate(daily_pipeline):
        daily.append({"date": r["_id"], "clicks": r["clicks"]})

    # Top link nel periodo (per click nel range)
    period_pipeline = [
        {"$match": {"date": {"$gte": cutoff_date}}},
        {"$group": {"_id": "$link_id", "clicks_period": {"$sum": 1}}},
        {"$sort": {"clicks_period": -1}},
        {"$limit": 10}
    ]
    period_counts = {}
    async for r in db.affiliate_clicks.aggregate(period_pipeline):
        period_counts[r["_id"]] = r["clicks_period"]

    # Top link all-time (dai contatori sul documento)
    top = []
    async for doc in db.affiliate_links.find().sort("clicks", -1).limit(10):
        lid = str(doc["_id"])
        top.append({
            "id": lid,
            "title": doc.get("title", ""),
            "url": doc.get("url", ""),
            "placements": doc.get("placements", []),
            "is_active": doc.get("is_active", True),
            "clicks_total": doc.get("clicks", 0),
            "clicks_period": period_counts.get(lid, 0),
        })

    total_period = sum(d["clicks"] for d in daily)
    # Totale all-time su TUTTI i link (non solo top-10)
    all_time_pipeline = [{"$group": {"_id": None, "total": {"$sum": "$clicks"}}}]
    total_all_time = 0
    async for r in db.affiliate_links.aggregate(all_time_pipeline):
        total_all_time = r.get("total", 0)
    return {
        "days": days,
        "daily": daily,
        "top": top,
        "total_clicks_period": total_period,
        "total_clicks_all_time": total_all_time,
    }


@api_router.delete("/quotes/{quote_id}")
async def delete_quote(quote_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.quotes.delete_one({"_id": ObjectId(quote_id), "user_id": current_user["id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Preventivo non trovato")
    return {"message": "Preventivo eliminato"}


# ========== SHOP SETTINGS (impostazioni globali del negozio) ==========
class ShopSettingsModel(BaseModel):
    # Hero
    hero_title: Optional[str] = None
    hero_subtitle: Optional[str] = None
    hero_image_url: Optional[str] = None
    hero_cta_label: Optional[str] = None
    # Info aziendali
    company_name: Optional[str] = None
    vat_number: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    # Social
    social_instagram: Optional[str] = None
    social_facebook: Optional[str] = None
    social_tiktok: Optional[str] = None
    social_whatsapp: Optional[str] = None
    # Testi editabili
    about_text: Optional[str] = None
    shipping_info: Optional[str] = None
    returns_info: Optional[str] = None
    terms_url: Optional[str] = None
    privacy_url: Optional[str] = None
    # Featured
    featured_categories: Optional[List[str]] = None
    # Immagini categoria (base64): {"Cake Topper": "data:image/jpeg;base64,..."}
    category_images: Optional[dict] = None
    # Immagini sottocategoria (base64): {"Compleanno": "data:..."}
    subcategory_images: Optional[dict] = None


SHOP_SETTINGS_DEFAULTS = {
    "hero_title": "Idee 3D fatte a mano per te",
    "hero_subtitle": "Cake topper, portachiavi, lampade e regali personalizzati stampati in 3D con cura artigianale.",
    "hero_image_url": "",
    "hero_cta_label": "Scopri i prodotti",
    "company_name": "Artes&Tramas 3D",
    "vat_number": "",
    "email": "info@artestramas3d.it",
    "phone": "",
    "address": "",
    "social_instagram": "",
    "social_facebook": "",
    "social_tiktok": "",
    "social_whatsapp": "",
    "about_text": "Siamo un piccolo laboratorio artigianale specializzato in stampa 3D personalizzata. Ogni pezzo e' curato nei dettagli e realizzato con materiali di qualita'.",
    "shipping_info": "Spediamo in tutta Italia in 3-5 giorni lavorativi. Spedizione gratuita sopra i 50 €.",
    "returns_info": "Prodotti personalizzati non rimborsabili salvo difetto di fabbricazione.",
    "terms_url": "",
    "privacy_url": "",
    "featured_categories": ["Cake Topper", "Portachiavi", "Lampade LED", "Idee Regalo", "Personalizzati"],
    "category_images": {},
    "subcategory_images": {},
}


@api_router.get("/public/shop-settings")
async def public_shop_settings():
    """Impostazioni pubbliche del negozio (senza dati sensibili). Usato dallo Shop pubblico."""
    doc = await db.shop_settings.find_one({"_id": "singleton"}) or {}
    out = {**SHOP_SETTINGS_DEFAULTS, **{k: v for k, v in doc.items() if k != "_id"}}
    return out


@api_router.get("/public/sitemap.xml")
async def public_sitemap(request: Request):
    """Sitemap XML dinamica: home + listino + tutti i prodotti pubblici."""
    host = request.headers.get("host", "shop.artestramas3d.it")
    scheme = "https"
    base = f"{scheme}://{host}"
    urls = [
        f"{base}/",
        f"{base}/listino",
    ]
    async for p in db.products.find({"is_public": True}, {"slug": 1, "_id": 1, "updated_at": 1, "created_at": 1}):
        slug = p.get("slug") or str(p.get("_id"))
        urls.append(f"{base}/shop/prodotto/{slug}")

    xml_parts = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        xml_parts.append(f'  <url><loc>{u}</loc><changefreq>weekly</changefreq><priority>0.8</priority></url>')
    xml_parts.append('</urlset>')
    return Response(content="\n".join(xml_parts), media_type="application/xml")


@api_router.get("/admin/shop-settings")
async def admin_get_shop_settings(current_user: dict = Depends(require_shop_owner)):
    doc = await db.shop_settings.find_one({"_id": "singleton"}) or {}
    return {**SHOP_SETTINGS_DEFAULTS, **{k: v for k, v in doc.items() if k != "_id"}}


@api_router.put("/admin/shop-settings")
async def admin_update_shop_settings(settings: ShopSettingsModel, current_user: dict = Depends(require_shop_owner)):
    update = {k: v for k, v in settings.model_dump().items() if v is not None}
    await db.shop_settings.update_one(
        {"_id": "singleton"},
        {"$set": update},
        upsert=True
    )
    doc = await db.shop_settings.find_one({"_id": "singleton"}) or {}
    return {**SHOP_SETTINGS_DEFAULTS, **{k: v for k, v in doc.items() if k != "_id"}}

@api_router.put("/quotes/{quote_id}")
async def update_quote(quote_id: str, quote: QuoteCreate, current_user: dict = Depends(get_current_user)):
    existing = await db.quotes.find_one({"_id": ObjectId(quote_id), "user_id": current_user["id"]})
    if not existing:
        raise HTTPException(status_code=404, detail="Preventivo non trovato")
    
    subtotal = sum(item.quantity * item.unit_price for item in quote.items)
    client = None
    if quote.client_id:
        client = await db.clients.find_one({"_id": ObjectId(quote.client_id), "user_id": current_user["id"]})
    client_name = client.get("name", "") + " " + client.get("surname", "") if client else quote.client_name
    
    update_data = {
        "client_id": quote.client_id,
        "client_name": client_name.strip(),
        "items": [i.dict() for i in quote.items],
        "subtotal": round(subtotal, 2),
        "notes": quote.notes,
        "valid_until": (datetime.now(timezone.utc) + timedelta(days=quote.valid_days)).strftime("%d/%m/%Y"),
    }
    await db.quotes.update_one({"_id": ObjectId(quote_id)}, {"$set": update_data})
    return {"message": "Preventivo aggiornato"}

class QuoteEmailRequest(BaseModel):
    quote_id: str
    to_email: str

@api_router.post("/quotes/send-email")
async def send_quote_email(req: QuoteEmailRequest, current_user: dict = Depends(get_current_user)):
    quote = await db.quotes.find_one({"_id": ObjectId(req.quote_id), "user_id": current_user["id"]})
    if not quote:
        raise HTTPException(status_code=404, detail="Preventivo non trovato")
    
    # Regenerate HTML
    biz = await db.business_settings.find_one({"user_id": current_user["id"]}) or {}
    
    logo_html = ""
    if biz.get("logo_base64"):
        logo_html = f'<img src="{biz["logo_base64"]}" style="max-height:60px;max-width:200px;" />'
    
    items_html = ""
    for item in quote.get("items", []):
        total = item["quantity"] * item["unit_price"]
        items_html += f'<tr><td style="padding:8px 12px;border-bottom:1px solid #eee;">{item["description"]}</td><td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:center;">{item["quantity"]}</td><td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;">&euro;{item["unit_price"]:.2f}</td><td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;font-weight:bold;">&euro;{total:.2f}</td></tr>'
    
    biz_name = biz.get("company_name", "Artes&Tramas")
    html = f"""<div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;">
    <div style="background:linear-gradient(135deg,#f97316,#ea580c);padding:20px;text-align:center;">
        <h2 style="color:white;margin:0;">Preventivo {quote.get('quote_number','')}</h2>
        <p style="color:rgba(255,255,255,0.8);margin:5px 0 0;font-size:14px;">{biz_name}</p>
    </div>
    <div style="padding:20px;">
        <p>Gentile {quote.get('client_name','Cliente')},</p>
        <p>In allegato il preventivo richiesto:</p>
        <table style="width:100%;border-collapse:collapse;margin:15px 0;">
            <tr style="background:#f97316;color:white;"><th style="padding:8px 12px;text-align:left;">Descrizione</th><th style="padding:8px;text-align:center;">Qta</th><th style="padding:8px;text-align:right;">Prezzo</th><th style="padding:8px 12px;text-align:right;">Totale</th></tr>
            {items_html}
        </table>
        <p style="text-align:right;font-size:20px;font-weight:bold;color:#f97316;">TOTALE: &euro;{quote.get('subtotal',0):.2f}</p>
        <p style="font-size:13px;color:#666;">Valido fino al: {quote.get('valid_until','')}</p>
        {f'<p style="font-size:13px;color:#666;background:#f8fafc;padding:10px;border-radius:4px;">{quote.get("notes","")}</p>' if quote.get("notes") else ''}
    </div>
    <div style="padding:15px;text-align:center;background:#f3f4f6;font-size:11px;color:#999;">{biz_name}</div>
    </div>"""
    
    send_html_email(to_email=req.to_email, subject=f"Preventivo {quote.get('quote_number','')} - {biz_name}", html_content=html)
    await db.quotes.update_one({"_id": ObjectId(req.quote_id)}, {"$set": {"sent_to": req.to_email, "sent_at": datetime.now(timezone.utc).isoformat()}})
    return {"message": f"Preventivo inviato a {req.to_email}"}



# ========== EXPORT CSV/EXCEL ==========
@api_router.get("/export/filaments")
async def export_filaments_csv(current_user: dict = Depends(get_current_user)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Materiale", "Variante", "Colore", "Brand", "Peso Bobina (g)", "Prezzo Bobina", "Costo/g", "Rimanenti (g)", "Note"])
    async for f in db.filaments.find({"user_id": current_user["id"]}):
        writer.writerow([f.get("material_type",""), f.get("variant",""), f.get("color",""), f.get("brand",""), f.get("spool_weight_g",0), f.get("spool_price",0), round(f.get("cost_per_gram",0),4), f.get("remaining_grams",0), f.get("notes","")])
    output.seek(0)
    return StreamingResponse(io.BytesIO(output.getvalue().encode('utf-8-sig')), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=filamenti.csv"})

@api_router.get("/export/clients")
async def export_clients_csv(current_user: dict = Depends(get_current_user)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Nome", "Cognome", "Telefono", "Email", "Indirizzo", "Note"])
    async for c in db.clients.find({"user_id": current_user["id"]}):
        writer.writerow([c.get("name",""), c.get("surname",""), c.get("phone",""), c.get("email",""), c.get("address",""), c.get("notes","")])
    output.seek(0)
    return StreamingResponse(io.BytesIO(output.getvalue().encode('utf-8-sig')), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=clienti.csv"})


@api_router.post("/admin/cleanup-inactive-accounts")
async def admin_run_cleanup(dry_run: bool = False, current_user: dict = Depends(require_admin)):
    """Esegue manualmente la pulizia degli account inattivi. Usa ?dry_run=true per solo preview."""
    report = await _run_inactive_accounts_cleanup(dry_run=dry_run)
    if not dry_run:
        try:
            await db.cleanup_logs.insert_one({
                "type": "inactive_accounts_manual",
                "triggered_by": current_user.get("email", ""),
                "ran_at": report["ran_at"],
                "counts": report["counts"],
                "details": {k: report[k] for k in ("deleted_unverified", "deactivated", "permanent_deleted")},
            })
        except Exception:
            pass
    return report

@api_router.get("/admin/cleanup-logs")
async def admin_cleanup_logs(current_user: dict = Depends(require_admin)):
    logs = []
    async for d in db.cleanup_logs.find({}).sort("ran_at", -1).limit(50):
        logs.append({
            "id": str(d["_id"]),
            "type": d.get("type", ""),
            "ran_at": d.get("ran_at", ""),
            "triggered_by": d.get("triggered_by", ""),
            "counts": d.get("counts", {}),
        })
    return logs


# Include router
app.include_router(api_router)

# CORS: origini da CORS_ORIGINS (separate da virgola). In produzione solo https.
_DEFAULT_ORIGINS = "https://calcolatore.artestramas3d.it,https://listino.artestramas3d.it,https://shop.artestramas3d.it,https://artestramas3d.it,https://www.artestramas3d.it"
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", _DEFAULT_ORIGINS).split(",") if o.strip() and o.strip() != "*"]
if IS_PRODUCTION:
    ALLOWED_ORIGINS = [o for o in ALLOWED_ORIGINS if o.startswith("https://")]
_FRONTEND_ORIGIN = FRONTEND_URL.rstrip("/").split("/", 3)[:3]
if len(_FRONTEND_ORIGIN) == 3 and "/".join(_FRONTEND_ORIGIN) not in ALLOWED_ORIGINS:
    ALLOWED_ORIGINS.append("/".join(_FRONTEND_ORIGIN))

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_CSRF_EXEMPT = set()

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # CSRF: richieste che modificano dati con cookie di sessione devono provenire da un'origine consentita
    if request.method in _UNSAFE_METHODS and request.url.path not in _CSRF_EXEMPT and (
            request.cookies.get("access_token") or request.cookies.get("refresh_token")):
        origin = request.headers.get("origin")
        if not origin:
            ref = request.headers.get("referer", "")
            origin = "/".join(ref.split("/", 3)[:3]) if ref else ""
        own = f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.headers.get('host', '')}"
        if origin and origin.rstrip("/") not in ALLOWED_ORIGINS and origin.rstrip("/") != own:
            return JSONResponse(status_code=403, content={"detail": "Origine della richiesta non consentita"})
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Cache-Control", "no-store")
    if IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(f"Errore non gestito su {request.method} {request.url.path}: {type(exc).__name__}")
    return JSONResponse(status_code=500, content={"detail": "Errore interno del server"})

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)

async def newsletter_scheduler():
    """Background task to send scheduled newsletters"""
    while True:
        try:
            now = datetime.now(timezone.utc).isoformat()
            scheduled = await db.newsletters.find({"status": "scheduled", "scheduled_at": {"$lte": now}}).to_list(100)
            for nl in scheduled:
                # Check if targeted or all users
                recipient_ids = nl.get("recipient_ids", [])
                if recipient_ids and len(recipient_ids) > 0:
                    emails = []
                    for uid in recipient_ids:
                        try:
                            u = await db.users.find_one({"_id": ObjectId(uid)})
                            if u:
                                emails.append(u["email"])
                        except Exception:
                            pass
                    recipients = emails
                else:
                    users = []
                    async for u in db.users.find({"email_verified": True}):
                        users.append(u)
                    async for u in db.users.find({"email_verified": {"$exists": False}}):
                        users.append(u)
                    recipients = [u["email"] for u in users]

                is_html = nl.get("is_html", False)
                for email in recipients:
                    if is_html:
                        send_html_email(to_email=email, subject=nl["subject"], html_content=nl["body"])
                    else:
                        send_email(to_email=email, subject=nl["subject"], body=nl["body"])
                await db.newsletters.update_one(
                    {"_id": nl["_id"]},
                    {"$set": {"status": "sent", "recipients_count": len(recipients), "recipients": recipients, "sent_at": now}}
                )
                logger.info(f"Newsletter programmata inviata: {nl['subject']} a {len(recipients)} destinatari")
        except Exception as e:
            logger.error(f"Errore scheduler newsletter: {e}")
        await asyncio.sleep(60)

# ==================== ACCOUNT CLEANUP ====================
# Policy:
# - Non verificati + nessun login + creati da > 90 giorni  -> ELIMINATI
# - Verificati + nessun login da > 12 mesi (365 giorni)    -> DISATTIVATI (is_active=False)
#   * L'utente puo' riattivarsi facendo login (login endpoint gestisce is_active=True)
# - Verificati disattivati da > 12 mesi (24 mesi totali)   -> ELIMINATI DEFINITIVAMENTE
# admin/testuser/shop_owner sono sempre esclusi.

UNVERIFIED_DAYS_LIMIT = 90
INACTIVE_MONTHS_LIMIT = 12
DELETE_AFTER_DEACTIVATION_MONTHS = 12  # dopo 12 mesi da deactivated_at -> eliminazione

def _parse_iso(dt_str: str):
    if not dt_str:
        return None
    try:
        # supporta ISO con o senza Z
        s = dt_str.replace("Z", "+00:00") if isinstance(dt_str, str) else dt_str
        return datetime.fromisoformat(s) if isinstance(s, str) else s
    except Exception:
        return None

async def _run_inactive_accounts_cleanup(dry_run: bool = False) -> dict:
    """Esegue la pulizia degli account inattivi. Ritorna il report delle azioni."""
    now = datetime.now(timezone.utc)
    unverified_cutoff = now - timedelta(days=UNVERIFIED_DAYS_LIMIT)
    inactive_cutoff = now - timedelta(days=INACTIVE_MONTHS_LIMIT * 30)
    permanent_delete_cutoff = now - timedelta(days=DELETE_AFTER_DEACTIVATION_MONTHS * 30)

    deleted_unverified = []
    deactivated = []
    permanent_deleted = []

    async for u in db.users.find({}):
        email = u.get("email", "")
        # Escludi admin, shop_owner e testuser
        if u.get("is_admin") or u.get("is_shop_owner") or email == "testuser@example.com":
            continue

        created_at = _parse_iso(u.get("created_at", ""))
        last_login = _parse_iso(u.get("last_login", ""))
        deactivated_at = _parse_iso(u.get("deactivated_at", ""))
        is_verified = bool(u.get("email_verified", False))
        is_active = u.get("is_active", True)

        # 1) Eliminazione permanente: disattivati da oltre 12 mesi
        if is_active is False and deactivated_at and deactivated_at < permanent_delete_cutoff:
            if not dry_run:
                await _delete_user_and_data(str(u["_id"]))
            permanent_deleted.append({"email": email, "deactivated_at": u.get("deactivated_at")})
            continue

        # 2) Non verificati vecchi (> 90 giorni) -> elimina
        if not is_verified and created_at and created_at < unverified_cutoff and not last_login:
            if not dry_run:
                await _delete_user_and_data(str(u["_id"]))
            deleted_unverified.append({"email": email, "created_at": u.get("created_at", "")})
            continue

        # 3) Verificati inattivi da > 12 mesi -> disattivazione (se ancora attivi)
        if is_verified and is_active is not False:
            reference = last_login or created_at
            if reference and reference < inactive_cutoff:
                if not dry_run:
                    await db.users.update_one(
                        {"_id": u["_id"]},
                        {"$set": {"is_active": False, "deactivated_at": now.isoformat()}}
                    )
                deactivated.append({"email": email, "last_login": u.get("last_login", ""), "created_at": u.get("created_at", "")})

    return {
        "dry_run": dry_run,
        "ran_at": now.isoformat(),
        "deleted_unverified": deleted_unverified,
        "deactivated": deactivated,
        "permanent_deleted": permanent_deleted,
        "counts": {
            "deleted_unverified": len(deleted_unverified),
            "deactivated": len(deactivated),
            "permanent_deleted": len(permanent_deleted),
        },
    }

async def _delete_user_and_data(user_id: str):
    """Elimina l'utente e tutti i suoi dati collegati."""
    collections = [
        "filaments", "printers", "accessories", "equipment", "purchases", "sales", "clients",
        "cricut_projects", "cricut_materials", "cricut_machines", "cricut_consumables",
        "bug_reports", "quotes", "news", "products",
    ]
    for coll in collections:
        try:
            await db[coll].delete_many({"user_id": user_id})
        except Exception:
            pass
    try:
        await db.users.delete_one({"_id": ObjectId(user_id)})
    except Exception:
        pass

async def inactive_accounts_scheduler():
    """Esegue la pulizia account una volta al giorno (24h)."""
    # Attendi 1 minuto all'avvio, poi loop ogni 24h
    await asyncio.sleep(60)
    while True:
        try:
            report = await _run_inactive_accounts_cleanup(dry_run=False)
            logger.info(f"Account cleanup: {report['counts']}")
            await db.cleanup_logs.insert_one({
                "type": "inactive_accounts",
                "ran_at": report["ran_at"],
                "counts": report["counts"],
                "details": {k: report[k] for k in ("deleted_unverified", "deactivated", "permanent_deleted")},
            })
        except Exception as e:
            logger.error(f"Errore scheduler account cleanup: {e}")
        await asyncio.sleep(24 * 3600)  # 24 ore

@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    # Indice unique per page-view unique visitors per (path, date, visitor)
    try:
        await db.page_views_unique.create_index(
            [("path", 1), ("date", 1), ("visitor", 1)], unique=True
        )
    except Exception:
        pass
    await ensure_rate_limit_indexes(db)
    await db.sessions.create_index("sid", unique=True)
    await db.sessions.create_index("user_id")
    await db.sessions.create_index("max_expires_at", expireAfterSeconds=0)
    await db.password_resets.create_index("token_hash")
    await db.password_resets.create_index("expires_at_dt", expireAfterSeconds=86400)
    # Migrazione: Cricut projects - machine_hours -> machine_minutes
    try:
        async for d in db.cricut_projects.find({"machine_hours": {"$exists": True}, "machine_minutes": {"$exists": False}}):
            mh = float(d.get("machine_hours", 0) or 0)
            await db.cricut_projects.update_one(
                {"_id": d["_id"]},
                {"$set": {"machine_minutes": mh * 60.0}, "$unset": {"machine_hours": ""}}
            )
    except Exception as e:
        logger.warning(f"Cricut machine_hours migration failed: {e}")
    # Start newsletter scheduler
    asyncio.create_task(newsletter_scheduler())
    # Start account cleanup scheduler (daily)
    asyncio.create_task(inactive_accounts_scheduler())
    logger.info("Database indexes created, schedulers started")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
