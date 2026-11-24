from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path(__file__).parent / '.env')

import os
import contextvars
import uuid
import math
import calendar
import logging
import jwt
import bcrypt
from datetime import datetime, timezone, timedelta, date
from zoneinfo import ZoneInfo
from typing import Optional, List
from fastapi import FastAPI, APIRouter, HTTPException, Request, Depends, UploadFile, File, Form
from fastapi.responses import Response
import asyncio
import re
import requests
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel

client = AsyncIOMotorClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]
JWT_SECRET = os.environ['JWT_SECRET']
TZ = ZoneInfo("Asia/Jakarta")
MAIN = "main"
MAX_USERS = 20
MAX_RANGE_DAYS = 123
MENUS = ["dasbor", "nasabah", "pinjaman", "pembayaran", "buku_cicilan", "cashbond_petugas", "tabungan", "adm",
         "storting", "laporan_petugas", "laporan_keuangan", "user", "salinan", "owner", "operasional", "pengaturan"]
DATA_COLS = ["nasabah", "loans", "payments", "ledger", "savings_tx", "staff_modal", "cashbond_periods", "cashbond_usage", "files", "storting_manual", "operasional"]
TYPE_LABEL = {
    "modal": "Modal Staff", "pencairan": "Pencairan Pinjaman", "pencairan_topup": "Pencairan Top Up",
    "pencairan_cashbond": "Pencairan Cashbond Nasabah", "adm": "Biaya Administrasi", "tabungan_setor": "Setoran / Potongan Tabungan",
    "angsuran": "Pembayaran Angsuran", "denda": "Denda Keterlambatan", "pelunasan_cepat": "Pelunasan Cepat",
    "pelunasan_topup": "Pelunasan via Top Up", "penarikan_tabungan": "Penarikan Tabungan",
    "cashbond_petugas": "Setoran Cashbond", "cashbond_konfirmasi": "Konfirmasi Cashbond",
    "operasional": "Biaya Operasional",
}
DEFAULT_SETTINGS = {"nama_koperasi": "Koperasi Simpan Pinjam", "alamat": "", "telepon": "", "logo": "",
                    "op_enabled": False, "op_start": "", "op_end": "", "holidays": [], "izin_usaha": "", "kode_pos": "",
                    "def_adm_mode": "persen", "def_adm_value": 0, "def_tab_mode": "persen", "def_tab_value": 0, "def_bunga_pct": 0}

app = FastAPI()
api = APIRouter(prefix="/api")


# ---------- helpers ----------
def now():
    return datetime.now(TZ)


def today():
    return now().date().isoformat()


def nid():
    return uuid.uuid4().hex[:12]


async def find(col, q, sort=None, proj=None):
    cur = db[col].find(q, {"_id": 0, **(proj or {})})
    if sort:
        cur = cur.sort(sort)
    return await cur.to_list(50000)


async def one(col, q):
    return await db[col].find_one(q, {"_id": 0})


def hash_pw(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_pw(p, h):
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except Exception:
        return False


def make_token(u):
    return jwt.encode({"sub": u["id"], "ws": u["ws"], "type": "access",
                       "exp": datetime.now(timezone.utc) + timedelta(hours=12)}, JWT_SECRET, algorithm="HS256")


async def current_user(request: Request):
    h = request.headers.get("Authorization", "")
    if not h.startswith("Bearer "):
        raise HTTPException(401, "Belum login")
    try:
        p = jwt.decode(h[7:], JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sesi berakhir, silakan login ulang")
    u = await db.users.find_one({"id": p["sub"], "ws": p["ws"]}, {"_id": 0, "password_hash": 0})
    if not u or not u.get("active", True):
        raise HTTPException(401, "Akun tidak aktif")
    wl = set(await db.staff_modal.distinct("wilayah", {"ws": u["ws"], "petugas_id": u["id"]}))
    wl.add(u.get("wilayah") or "")
    u["wilayahs"] = sorted(w for w in wl if w)
    return u


def is_root(u):
    return u["role"] == "admin_utama"


def need(*menus):
    async def dep(u=Depends(current_user)):
        if not is_root(u) and not any(m in u.get("menus", []) for m in menus):
            raise HTTPException(403, "Anda tidak memiliki akses ke menu ini")
        return u
    return dep


def root_only(u):
    if not is_root(u):
        raise HTTPException(403, "Hanya Admin Utama")


async def main_root(u=Depends(current_user)):
    if not is_root(u) or u["ws"] != MAIN:
        raise HTTPException(403, "Hanya Admin Utama di proyek utama yang dapat mengelola salinan proyek")
    return u


HOLIDAYS = {}


async def get_settings(ws):
    s = await one("settings", {"ws": ws})
    if not s:
        s = {"ws": ws, **DEFAULT_SETTINGS}
        await db.settings.insert_one(dict(s))
        s.pop("_id", None)
    HOLIDAYS[ws] = set(s.get("holidays") or [])
    return {**DEFAULT_SETTINGS, **s}


async def check_op(u):
    if is_root(u):
        return
    s = await get_settings(u["ws"])
    if s.get("op_enabled") and s.get("op_start") and s.get("op_end"):
        t = today()
        if not (s["op_start"] <= t <= s["op_end"]):
            raise HTTPException(403, f"Di luar jadwal operasional ({s['op_start']} s/d {s['op_end']})")
    if today() in (s.get("holidays") or []):
        raise HTTPException(403, "Hari ini ditetapkan sebagai hari libur, transaksi tidak dapat dilakukan")


def check_range(start, end):
    try:
        d1, d2 = date.fromisoformat(start), date.fromisoformat(end)
    except Exception:
        raise HTTPException(400, "Format tanggal tidak valid")
    if d2 < d1:
        raise HTTPException(400, "Tanggal akhir harus setelah tanggal awal")
    if (d2 - d1).days > MAX_RANGE_DAYS:
        raise HTTPException(400, "Rentang tanggal maksimal 4 bulan")


def scope_q(u):
    if is_root(u):
        return {}
    ors = [{"petugas_id": u["id"]}]
    if u.get("wilayahs"):
        ors.append({"wilayah": {"$in": u["wilayahs"]}})
    return {"$or": ors}


def ledger_scope(u):
    if is_root(u):
        return {}
    ors = [{"petugas_id": u["id"]}, {"input_by_id": u["id"]}]
    if u.get("wilayahs"):
        ors.append({"wilayah": {"$in": u["wilayahs"]}})
    return {"$or": ors}


async def scoped_loan(u, lid):
    ln = await one("loans", {"id": lid, "ws": u["ws"], **scope_q(u)})
    if not ln:
        raise HTTPException(404, "Pinjaman tidak ditemukan")
    return ln


def owner_of(rec):
    return {"id": rec["petugas_id"], "name": rec["petugas_name"]}


TXT = contextvars.ContextVar("tx_time", default=None)


def tx_time(d):
    if not d or d == today():
        t = now()
    else:
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            raise HTTPException(400, "Format tanggal transaksi tidak valid")
        if dd > now().date():
            raise HTTPException(400, "Tanggal transaksi tidak boleh melebihi hari ini")
        t = now().replace(year=dd.year, month=dd.month, day=dd.day)
    TXT.set(t)
    return t


async def post_ledger(u, type_, direction, amount, desc, nasabah=None, ref=None, petugas=None, extra=None):
    t = TXT.get() or now()
    p = petugas or u
    doc = {"id": nid(), "ws": u["ws"], "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(),
           "type": type_, "type_label": TYPE_LABEL.get(type_, type_), "direction": direction, "amount": round(amount),
           "description": desc, "nasabah_id": (nasabah or {}).get("id"), "nasabah_name": (nasabah or {}).get("name", ""),
           "petugas_id": p["id"], "petugas_name": p["name"], "input_by": u["name"], "input_by_id": u["id"],
           "wilayah": (nasabah or {}).get("wilayah") or p.get("wilayah", ""), "ref": ref, **(extra or {})}
    await db.ledger.insert_one(dict(doc))
    return doc


async def guard_archived(ws, refs):
    r = await db.ledger.find_one({"ws": ws, "ref": {"$in": refs}, "archived": True, "type": {"$ne": "cashbond_konfirmasi"}}, {"archive_period_id": 1})
    return r["archive_period_id"] if r else None


async def restamp(ws, ref, types, arch):
    if arch:
        await db.ledger.update_many({"ws": ws, "ref": ref, "type": {"$in": types}}, {"$set": {"archived": True, "archive_period_id": arch}})


def calc_amt(mode, val, base):
    v = float(val or 0)
    return round(base * v / 100) if mode == "persen" else round(v)


def add_months(d, n):
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def shift_holiday(d, ws):
    hol = HOLIDAYS.get(ws) or set()
    while d.isoformat() in hol:
        d += timedelta(days=1)
    return d


WEEKS = {"mingguan": 1, "2mingguan": 2, "3mingguan": 3}


def schedule_dates(loan):
    d0 = date.fromisoformat(loan["start_date"])
    f = loan["frequency"]
    ws = loan.get("ws")
    out = []
    if f == "harian":
        hol = HOLIDAYS.get(ws) or set()
        x = d0
        while len(out) < loan["tenor"]:
            x += timedelta(days=1)
            if x.isoformat() not in hol:
                out.append(x)
        return out
    for i in range(1, loan["tenor"] + 1):
        x = d0 + timedelta(weeks=i * WEEKS[f]) if f in WEEKS else add_months(d0, i)
        out.append(shift_holiday(x, ws))
    return out


def loan_state(loan, on=None):
    d = date.fromisoformat(on) if on else now().date()
    dues = schedule_dates(loan)
    due_count = sum(1 for x in dues if x <= d)
    expected = min(due_count * loan["angsuran"], loan["total_utang"])
    tunggakan = max(0, expected - loan["paid_total"])
    paid_inst = int(loan["paid_total"] // loan["angsuran"]) if loan["angsuran"] else 0
    next_due = dues[paid_inst] if paid_inst < len(dues) else None
    days_late = (d - next_due).days if next_due and next_due < d and tunggakan > 0 else 0
    missed = math.ceil(tunggakan / loan["angsuran"]) if loan["angsuran"] else 0
    if loan["status"] != "aktif":
        status = "lunas"
    elif missed >= 20:
        status = "nonaktif"
    elif tunggakan > 0:
        status = "macet"
    else:
        status = "aktif"
    return {"due_today": d in dues, "tunggakan": tunggakan, "days_late": days_late, "missed": missed,
            "next_due": next_due.isoformat() if next_due else None, "status_bayar": status,
            "denda_saran": round(days_late * loan.get("denda_per_hari", 0)), "due_count": due_count}


# ---------- models ----------
class LoginIn(BaseModel):
    email: str
    password: str
    ws_id: Optional[str] = None
    access_code: Optional[str] = ""


class UserIn(BaseModel):
    name: str
    email: str
    password: Optional[str] = ""
    role: str = "petugas"
    wilayah: str = ""
    menus: List[str] = []
    active: bool = True


class NasabahIn(BaseModel):
    name: str
    nik: str = ""
    phone: str = ""
    address: str = ""
    wilayah: str = ""
    petugas_id: Optional[str] = None


class LoanIn(BaseModel):
    kind: str = "pinjaman"
    nasabah_id: Optional[str] = None
    new_nasabah: Optional[NasabahIn] = None
    pokok: float
    bunga_pct: float = 0
    tenor: int = 1
    frequency: str = "harian"
    adm_mode: str = "persen"
    adm_value: float = 0
    tab_mode: str = "persen"
    tab_value: float = 0
    denda_per_hari: float = 0
    start_date: Optional[str] = None
    color: str = ""
    source: str = "kas"
    cashbond_petugas_id: Optional[str] = None
    note: str = ""


class PayIn(BaseModel):
    date: Optional[str] = None
    loan_id: str
    amount: float
    denda: float = 0
    note: str = ""


class PayoffIn(BaseModel):
    date: Optional[str] = None
    denda: float = 0
    note: str = ""


class SavingIn(BaseModel):
    date: Optional[str] = None
    nasabah_id: str
    amount: float
    note: str = ""


class ModalIn(BaseModel):
    petugas_id: str
    amount: float
    wilayah: str = ""
    date: Optional[str] = None
    note: str = ""


class CashbondIn(BaseModel):
    date: Optional[str] = None
    petugas_id: Optional[str] = None
    amount: float
    note: str = ""


class SettingsIn(BaseModel):
    nama_koperasi: Optional[str] = None
    alamat: Optional[str] = None
    telepon: Optional[str] = None
    izin_usaha: Optional[str] = None
    kode_pos: Optional[str] = None
    holidays: Optional[List[str]] = None
    logo: Optional[str] = None
    op_enabled: Optional[bool] = None
    op_start: Optional[str] = None
    op_end: Optional[str] = None
    def_adm_mode: Optional[str] = None
    def_adm_value: Optional[float] = None
    def_tab_mode: Optional[str] = None
    def_tab_value: Optional[float] = None
    def_bunga_pct: Optional[float] = None


class WorkspaceIn(BaseModel):
    name: str
    access_code: str
    admin_name: str = "Admin Utama"
    admin_email: str
    admin_password: str
    copy_data: bool = False


class CodeIn(BaseModel):
    access_code: str
    name: Optional[str] = None


class ConfirmIn(BaseModel):
    confirm: str


# ---------- auth ----------
def parse_device(ua):
    ua = ua or ""
    os_ = next((n for k, n in [("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
                               ("Mac OS", "macOS"), ("Linux", "Linux")] if k in ua), "Lainnya")
    br = next((n for k, n in [("Edg", "Edge"), ("OPR", "Opera"), ("Chrome", "Chrome"), ("Firefox", "Firefox"),
                              ("Safari", "Safari")] if k in ua), "Browser")
    return f"{br} di {os_}"


@api.post("/auth/login")
async def login(body: LoginIn, request: Request):
    email = body.email.strip().lower()
    ident = f"{request.client.host if request.client else ''}:{email}"
    att = await one("login_attempts", {"identifier": ident})
    if att and att.get("count", 0) >= 5 and att.get("until", "") > datetime.now(timezone.utc).isoformat():
        raise HTTPException(429, "Terlalu banyak percobaan, coba lagi 15 menit lagi")
    cands = await find("users", {"email": email, **({"ws": body.ws_id} if body.ws_id else {})})
    matches = [c for c in cands if verify_pw(body.password, c.get("password_hash", ""))]
    if not matches:
        cnt = (att or {}).get("count", 0) + 1
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {
            "count": cnt, "until": (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()}}, upsert=True)
        raise HTTPException(401, "Email atau sandi salah")
    await db.login_attempts.delete_one({"identifier": ident})
    if len(matches) > 1:
        names = {w["id"]: w["name"] for w in await find("workspaces", {"id": {"$in": [m["ws"] for m in matches]}})}
        return {"choose": [{"ws_id": m["ws"], "name": "Proyek Utama" if m["ws"] == MAIN else names.get(m["ws"], m["ws"])}
                            for m in matches]}
    u = matches[0]
    ws = u["ws"]
    if not u.get("active", True):
        raise HTTPException(403, "Akun dinonaktifkan oleh Admin Utama")
    ua = request.headers.get("user-agent", "")
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    t = now()
    dev = parse_device(ua)
    await db.login_history.insert_one({"id": nid(), "ws": ws, "user_id": u["id"], "name": u["name"], "email": u["email"],
                                       "role": u["role"], "ts": t.isoformat(), "date": t.date().isoformat(),
                                       "time": t.strftime("%H:%M:%S"), "device": dev, "user_agent": ua, "ip": ip})
    await db.users.update_one({"id": u["id"], "ws": ws}, {"$set": {"last_login": t.isoformat(), "last_device": dev}})
    u.pop("password_hash", None)
    return {"token": make_token(u), "user": u}


@api.get("/auth/me")
async def me(u=Depends(current_user)):
    s = await get_settings(u["ws"])
    w = await one("workspaces", {"id": u["ws"]}) if u["ws"] != MAIN else None
    return {"user": u, "settings": s, "workspace": w, "menus": MENUS}


@api.get("/public/branding")
async def branding():
    s = await get_settings(MAIN)
    return {"nama_koperasi": s["nama_koperasi"], "logo": s.get("logo", "")}


# ---------- users ----------
@api.get("/users")
async def list_users(u=Depends(need("user"))):
    return await find("users", {"ws": u["ws"]}, [("created_at", 1)], {"password_hash": 0})


@api.get("/users/lite")
async def users_lite(u=Depends(current_user)):
    return await find("users", {"ws": u["ws"], **({} if is_root(u) else {"id": u["id"]})}, [("created_at", 1)],
                      {"password_hash": 0, "menus": 0, "email": 0, "last_device": 0})


@api.post("/users")
async def create_user(body: UserIn, u=Depends(need("user"))):
    root_only(u)
    if await db.users.count_documents({"ws": u["ws"]}) >= MAX_USERS:
        raise HTTPException(400, f"Maksimal {MAX_USERS} pengguna")
    email = body.email.strip().lower()
    if await one("users", {"ws": u["ws"], "email": email}):
        raise HTTPException(400, "Email sudah terdaftar")
    if not body.password or len(body.password) < 6:
        raise HTTPException(400, "Sandi minimal 6 karakter")
    doc = {"id": nid(), "ws": u["ws"], "name": body.name, "email": email, "password_hash": hash_pw(body.password),
           "role": body.role, "wilayah": body.wilayah, "menus": [m for m in body.menus if m in MENUS],
           "active": body.active, "created_at": now().isoformat()}
    await db.users.insert_one(dict(doc))
    doc.pop("password_hash")
    return doc


@api.put("/users/{uid}")
async def update_user(uid: str, body: UserIn, u=Depends(need("user"))):
    root_only(u)
    target = await one("users", {"id": uid, "ws": u["ws"]})
    if not target:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    email = body.email.strip().lower()
    if await one("users", {"ws": u["ws"], "email": email, "id": {"$ne": uid}}):
        raise HTTPException(400, "Email sudah dipakai")
    upd = {"name": body.name, "email": email, "role": body.role, "wilayah": body.wilayah,
           "menus": [m for m in body.menus if m in MENUS], "active": body.active}
    if uid == u["id"]:
        upd["role"], upd["active"] = "admin_utama", True
    if body.password:
        if len(body.password) < 6:
            raise HTTPException(400, "Sandi minimal 6 karakter")
        upd["password_hash"] = hash_pw(body.password)
    await db.users.update_one({"id": uid, "ws": u["ws"]}, {"$set": upd})
    return {"ok": True}


@api.delete("/users/{uid}")
async def delete_user(uid: str, u=Depends(need("user"))):
    root_only(u)
    if uid == u["id"]:
        raise HTTPException(400, "Tidak bisa menghapus akun sendiri")
    await db.users.delete_one({"id": uid, "ws": u["ws"]})
    return {"ok": True}


@api.get("/login-history")
async def login_history(u=Depends(need("user", "owner"))):
    return await find("login_history", {"ws": u["ws"], **({} if is_root(u) else {"user_id": u["id"]})}, [("ts", -1)])


# ---------- nasabah ----------
async def resolve_petugas(u, pid):
    if not pid:
        return u
    p = await one("users", {"id": pid, "ws": u["ws"]})
    if not p:
        raise HTTPException(400, "Petugas tidak ditemukan")
    return p


async def nasabah_summary(ws, nas_list):
    ids = [n["id"] for n in nas_list]
    loans = await find("loans", {"ws": ws, "nasabah_id": {"$in": ids}})
    by = {}
    for ln in loans:
        by.setdefault(ln["nasabah_id"], []).append(ln)
    for n in nas_list:
        ls = by.get(n["id"], [])
        act = [x for x in ls if x["status"] == "aktif"]
        n["pinjaman_aktif"] = len(act)
        n["sisa_utang"] = sum(x["sisa"] for x in act)
        n["total_pinjaman"] = sum(x["pokok"] for x in ls)
        st = [loan_state(x)["status_bayar"] for x in act]
        n["status"] = ("nonaktif" if "nonaktif" in st else "macet" if "macet" in st else "aktif") if act else ("lunas" if ls else "baru")
        n["has_cashbond"] = any(x["kind"] == "cashbond" for x in ls)
        n["has_topup"] = any(x["kind"] == "topup" for x in ls)
        n["has_pelunasan_cepat"] = any(x.get("lunas_via") == "pelunasan_cepat" for x in ls)
        n["is_new"] = (n.get("created_at") or "")[:7] == today()[:7]
    return nas_list


@api.get("/nasabah")
async def list_nasabah(u=Depends(current_user)):
    q = {"ws": u["ws"], **scope_q(u)}
    return await nasabah_summary(u["ws"], await find("nasabah", q, [("created_at", 1)]))


@api.post("/nasabah")
async def create_nasabah(body: NasabahIn, u=Depends(need("nasabah", "pinjaman"))):
    return await insert_nasabah(u, body)


async def insert_nasabah(u, body: NasabahIn):
    p = await resolve_petugas(u, body.petugas_id)
    doc = {"id": nid(), "ws": u["ws"], "name": body.name.strip(), "nik": body.nik, "phone": body.phone,
           "address": body.address, "wilayah": body.wilayah or p.get("wilayah", ""), "petugas_id": p["id"],
           "petugas_name": p["name"], "savings": 0, "created_at": now().isoformat(), "created_by": u["name"]}
    if not doc["name"]:
        raise HTTPException(400, "Nama nasabah wajib diisi")
    await db.nasabah.insert_one(dict(doc))
    return doc


@api.put("/nasabah/{nid_}")
async def update_nasabah(nid_: str, body: NasabahIn, u=Depends(need("nasabah"))):
    n = await one("nasabah", {"id": nid_, "ws": u["ws"], **scope_q(u)})
    if not n:
        raise HTTPException(404, "Nasabah tidak ditemukan")
    p = await resolve_petugas(u, body.petugas_id or n["petugas_id"])
    upd = {"name": body.name, "nik": body.nik, "phone": body.phone, "address": body.address,
           "wilayah": body.wilayah, "petugas_id": p["id"], "petugas_name": p["name"]}
    await db.nasabah.update_one({"id": nid_, "ws": u["ws"]}, {"$set": upd})
    await db.loans.update_many({"nasabah_id": nid_, "ws": u["ws"]}, {"$set": {
        "nasabah_name": body.name, "phone": body.phone, "wilayah": body.wilayah, "petugas_id": p["id"], "petugas_name": p["name"]}})
    return {"ok": True}


@api.delete("/nasabah/{nid_}")
async def delete_nasabah(nid_: str, u=Depends(need("nasabah"))):
    if not await one("nasabah", {"id": nid_, "ws": u["ws"], **scope_q(u)}):
        raise HTTPException(404, "Nasabah tidak ditemukan")
    if await db.loans.count_documents({"nasabah_id": nid_, "ws": u["ws"]}):
        raise HTTPException(400, "Nasabah memiliki riwayat pinjaman, tidak dapat dihapus")
    await db.nasabah.delete_one({"id": nid_, "ws": u["ws"]})
    return {"ok": True}


# ---------- cashbond helpers ----------
async def open_period(ws, pid):
    return await db.cashbond_periods.find_one({"ws": ws, "petugas_id": pid, "status": "open"}, {"_id": 0})


async def period_used(ws, period_id):
    rows = await find("cashbond_usage", {"ws": ws, "period_id": period_id})
    return sum(r["amount"] for r in rows)


# ---------- loans ----------
async def create_loan_core(u, body: LoanIn, nas, kind, prev=None):
    if body.pokok <= 0 or body.tenor < 1:
        raise HTTPException(400, "Jumlah pinjaman dan tenor harus diisi")
    if body.frequency not in ("harian", "bulanan", *WEEKS):
        raise HTTPException(400, "Jenis angsuran tidak valid")
    P = round(body.pokok)
    sisa_lama = prev["sisa"] if prev else 0
    if P <= sisa_lama:
        raise HTTPException(400, "Pinjaman top up harus lebih besar dari sisa utang lama")
    total_bunga = round(P * body.bunga_pct / 100)
    total = P + total_bunga
    angsuran = math.ceil(total / body.tenor)
    base = P - sisa_lama
    adm = calc_amt(body.adm_mode, body.adm_value, P)
    tab = calc_amt(body.tab_mode, body.tab_value, P)
    cair = base - adm - tab
    if cair < 0:
        raise HTTPException(400, "Biaya administrasi dan tabungan melebihi dana yang dicairkan")
    source = "cashbond" if kind == "cashbond" else body.source
    period = None
    if source == "cashbond":
        cb_p = await resolve_petugas(u, body.cashbond_petugas_id)
        period = await open_period(u["ws"], cb_p["id"])
        sisa_cb = (await staff_balances(u["ws"], cb_p["id"]))[0]["saldo"]
        if cair > sisa_cb:
            raise HTTPException(400, f"Saldo cashbond tidak cukup (sisa Rp {sisa_cb:,.0f})".replace(",", "."))
    t = tx_time(body.start_date)
    pet = owner_of(nas)
    loan = {"id": nid(), "ws": u["ws"], "kind": kind, "nasabah_id": nas["id"], "nasabah_name": nas["name"],
            "phone": nas.get("phone", ""), "wilayah": nas.get("wilayah", ""), "petugas_id": nas["petugas_id"],
            "petugas_name": nas["petugas_name"], "pokok": P, "bunga_pct": body.bunga_pct, "total_bunga": total_bunga,
            "total_utang": total, "tenor": body.tenor, "frequency": body.frequency, "angsuran": angsuran,
            "adm_mode": body.adm_mode, "adm_value": body.adm_value, "adm": adm, "tab_mode": body.tab_mode,
            "tab_value": body.tab_value, "tabungan": tab, "base": base, "cair": cair, "sisa_lama": sisa_lama,
            "prev_loan_id": prev["id"] if prev else None, "denda_per_hari": round(body.denda_per_hari),
            "start_date": body.start_date or t.date().isoformat(), "date": t.date().isoformat(),
            "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(), "paid_total": 0, "sisa": total, "status": "aktif",
            "color": body.color, "source": source, "cashbond_period_id": period["id"] if period else None,
            "input_by": u["name"], "input_by_id": u["id"], "note": body.note}
    await db.loans.insert_one(dict(loan))
    label = {"pinjaman": "pencairan", "topup": "pencairan_topup", "cashbond": "pencairan_cashbond"}[kind]
    src = " (dana cashbond petugas)" if source == "cashbond" else ""
    if prev:
        await db.loans.update_one({"id": prev["id"], "ws": u["ws"]}, {"$set": {
            "status": "lunas", "lunas_via": "topup", "paid_total": prev["total_utang"], "sisa": 0, "lunas_at": t.isoformat()}})
        bp = round(sisa_lama * prev["total_bunga"] / prev["total_utang"]) if prev["total_utang"] else 0
        await post_ledger(u, "pelunasan_topup", "in", sisa_lama, f"Pelunasan sisa utang lama via top up", nas, prev["id"],
                          petugas=pet, extra={"bunga_part": bp, "loan_id": prev["id"]})
    await post_ledger(u, label, "out", P, f"{TYPE_LABEL[label]} {body.tenor}x {body.frequency}{src}", nas, loan["id"],
                      petugas=pet, extra={"loan_id": loan["id"], "color": body.color})
    if adm:
        rate = f"{body.adm_value:g}%" if body.adm_mode == "persen" else "nominal"
        await post_ledger(u, "adm", "in", adm, f"Biaya adm {rate} dari Rp {P:,.0f}".replace(",", "."), nas, loan["id"],
                          petugas=pet, extra={"loan_id": loan["id"], "pokok": P, "base": base, "rate": rate, "kind": kind})
    if tab:
        await db.nasabah.update_one({"id": nas["id"], "ws": u["ws"]}, {"$inc": {"savings": tab}})
        n2 = await one("nasabah", {"id": nas["id"], "ws": u["ws"]})
        await db.savings_tx.insert_one({"id": nid(), "ws": u["ws"], "nasabah_id": nas["id"], "nasabah_name": nas["name"],
                                        "type": "setor", "amount": tab, "balance": n2["savings"], "ref": loan["id"],
                                        "note": "Potongan tabungan pencairan", "date": t.date().isoformat(),
                                        "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(), "petugas_name": u["name"]})
        await post_ledger(u, "tabungan_setor", "in", tab, "Potongan tabungan dari pencairan", nas, loan["id"],
                          petugas=pet, extra={"loan_id": loan["id"]})
    if period:
        await db.cashbond_usage.insert_one({"id": nid(), "ws": u["ws"], "period_id": period["id"], "loan_id": loan["id"],
                                            "nasabah_name": nas["name"], "kind": kind, "amount": cair,
                                            "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"),
                                            "ts": t.isoformat(), "input_by": u["name"]})
    return loan


@api.post("/loans")
async def create_loan(body: LoanIn, u=Depends(need("pinjaman"))):
    await check_op(u)
    if body.kind != "pinjaman":
        raise HTTPException(400, "Jenis tidak valid")
    if body.nasabah_id:
        nas = await one("nasabah", {"id": body.nasabah_id, "ws": u["ws"], **scope_q(u)})
        if not nas:
            raise HTTPException(404, "Nasabah tidak ditemukan")
    elif body.new_nasabah:
        tx_time(body.start_date)
        nas = await insert_nasabah(u, body.new_nasabah)
        try:
            return await create_loan_core(u, body, nas, body.kind)
        except HTTPException:
            await db.nasabah.delete_one({"id": nas["id"], "ws": u["ws"]})
            raise
    else:
        raise HTTPException(400, "Pilih nasabah atau isi data nasabah baru")
    return await create_loan_core(u, body, nas, body.kind)


@api.post("/loans/{lid}/topup")
async def topup(lid: str, body: LoanIn, u=Depends(need("pinjaman"))):
    await check_op(u)
    prev = await scoped_loan(u, lid)
    if prev["status"] != "aktif":
        raise HTTPException(400, "Pinjaman tidak aktif")
    nas = await one("nasabah", {"id": prev["nasabah_id"], "ws": u["ws"]})
    return await create_loan_core(u, body, nas, "topup", prev)


@api.get("/loans")
async def list_loans(kind: Optional[str] = None, status: Optional[str] = None, u=Depends(need("pinjaman", "pembayaran"))):
    q = {"ws": u["ws"], **scope_q(u)}
    if kind:
        q["kind"] = {"$in": kind.split(",")}
    if status:
        q["status"] = status
    loans = await find("loans", q, [("ts", 1)])
    for ln in loans:
        ln["state"] = loan_state(ln)
    return loans


@api.get("/loans/{lid}")
async def get_loan(lid: str, u=Depends(current_user)):
    ln = await scoped_loan(u, lid)
    dues = schedule_dates(ln)
    sched, cum = [], 0
    for i, d in enumerate(dues):
        amt = min(ln["angsuran"], ln["total_utang"] - cum)
        cum += amt
        sched.append({"no": i + 1, "due": d.isoformat(), "amount": amt,
                      "status": "lunas" if ln["paid_total"] >= cum else ("sebagian" if ln["paid_total"] > cum - amt else "belum")})
    if dues and ln["frequency"] == "harian":
        a, b = (ln["start_date"], dues[-1].isoformat())
        sched += [{"no": "", "due": h, "amount": 0, "status": "libur", "libur": True}
                  for h in HOLIDAYS.get(u["ws"]) or set() if a < h <= b]
        sched.sort(key=lambda r: r["due"])
    ln["schedule"] = sched
    ln["payments"] = await find("payments", {"ws": u["ws"], "loan_id": lid}, [("ts", 1)])
    ln["state"] = loan_state(ln)
    return ln


class LoanInfoIn(BaseModel):
    name: str
    nik: str = ""
    phone: str = ""
    address: str = ""
    wilayah: str = ""
    color: str = ""
    note: str = ""
    pokok: float
    bunga_pct: float = 0
    tenor: int = 1
    frequency: str = "harian"
    adm_mode: str = "persen"
    adm_value: float = 0
    tab_mode: str = "persen"
    tab_value: float = 0
    denda_per_hari: float = 0
    start_date: Optional[str] = None


async def apply_loan_numbers(u, ln, body):
    ws = u["ws"]
    if body.pokok <= 0 or body.tenor < 1:
        raise HTTPException(400, "Jumlah pinjaman dan tenor harus diisi")
    if body.frequency not in ("harian", "bulanan", *WEEKS):
        raise HTTPException(400, "Jenis angsuran tidak valid")
    if body.adm_mode not in ("persen", "nominal") or body.tab_mode not in ("persen", "nominal"):
        raise HTTPException(400, "Mode biaya tidak valid")
    P, sisa_lama = round(body.pokok), ln.get("sisa_lama", 0)
    if P <= sisa_lama:
        raise HTTPException(400, "Pinjaman top up harus lebih besar dari sisa utang lama")
    total_bunga = round(P * body.bunga_pct / 100)
    total = P + total_bunga
    base = P - sisa_lama
    adm, tab = calc_amt(body.adm_mode, body.adm_value, P), calc_amt(body.tab_mode, body.tab_value, P)
    cair = base - adm - tab
    if cair < 0:
        raise HTTPException(400, "Biaya administrasi dan tabungan melebihi dana yang dicairkan")
    if total < ln["paid_total"]:
        raise HTTPException(400, "Total utang baru lebih kecil dari angsuran yang sudah dibayar")
    pays = await find("payments", {"ws": ws, "loan_id": ln["id"]}, [("ts", 1)])
    arch = await guard_archived(ws, [ln["id"]])
    sd = body.start_date or ln["date"]
    t = tx_time(sd) if sd != ln["date"] else datetime.fromisoformat(ln["ts"])
    TXT.set(t)
    if pays and t.date().isoformat() > pays[0]["date"]:
        raise HTTPException(400, "Tanggal pinjaman tidak boleh setelah tanggal pembayaran pertama")
    if pays and t >= datetime.fromisoformat(pays[0]["ts"]):
        t = datetime.fromisoformat(pays[0]["ts"]) - timedelta(seconds=1)
        TXT.set(t)
    if ln.get("source") == "cashbond" and cair > ln.get("cair", 0) and not arch:
        sisa_cb = (await staff_balances(ws, ln["petugas_id"]) or [{"saldo": 0}])[0]["saldo"]
        if cair - ln.get("cair", 0) > sisa_cb:
            raise HTTPException(400, f"Saldo cashbond tidak cukup (sisa Rp {sisa_cb:,.0f})".replace(",", "."))
    nas = await one("nasabah", {"id": ln["nasabah_id"], "ws": ws})
    old_tx = await find("savings_tx", {"ws": ws, "ref": ln["id"]})
    await db.savings_tx.delete_many({"ws": ws, "ref": ln["id"]})
    new_tx = {"id": nid(), "ws": ws, "nasabah_id": nas["id"], "nasabah_name": nas["name"], "type": "setor", "amount": tab,
              "balance": 0, "ref": ln["id"], "note": "Potongan tabungan pencairan", "date": t.date().isoformat(),
              "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(), "petugas_name": u["name"]}
    if tab:
        await db.savings_tx.insert_one(dict(new_tx))
    if await recompute_savings(ws, nas["id"]) is None:
        await db.savings_tx.delete_many({"ws": ws, "ref": ln["id"]})
        if old_tx:
            await db.savings_tx.insert_many([dict(x) for x in old_tx])
        await recompute_savings(ws, nas["id"])
        raise HTTPException(400, "Perubahan potongan tabungan membuat saldo tabungan nasabah minus")
    upd = {"pokok": P, "bunga_pct": body.bunga_pct, "total_bunga": total_bunga, "total_utang": total, "tenor": body.tenor,
           "frequency": body.frequency, "angsuran": math.ceil(total / body.tenor), "adm_mode": body.adm_mode,
           "adm_value": body.adm_value, "adm": adm, "tab_mode": body.tab_mode, "tab_value": body.tab_value, "tabungan": tab,
           "base": base, "cair": cair, "denda_per_hari": round(body.denda_per_hari), "start_date": t.date().isoformat(),
           "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat()}
    await db.loans.update_one({"id": ln["id"], "ws": ws}, {"$set": upd})
    ln.update(upd)
    label = {"pinjaman": "pencairan", "topup": "pencairan_topup", "cashbond": "pencairan_cashbond"}[ln["kind"]]
    await db.ledger.delete_many({"ws": ws, "ref": ln["id"], "type": {"$in": [label, "adm", "tabungan_setor"]}})
    pet = owner_of(nas)
    await post_ledger(u, label, "out", P, f"{TYPE_LABEL[label]} {body.tenor}x {body.frequency} (diedit)", nas, ln["id"],
                      petugas=pet, extra={"loan_id": ln["id"], "color": ln.get("color", "")})
    if adm:
        rate = f"{body.adm_value:g}%" if body.adm_mode == "persen" else "nominal"
        await post_ledger(u, "adm", "in", adm, f"Biaya adm {rate} dari Rp {P:,.0f}".replace(",", "."), nas, ln["id"],
                          petugas=pet, extra={"loan_id": ln["id"], "pokok": P, "base": base, "rate": rate, "kind": ln["kind"]})
    if tab:
        await post_ledger(u, "tabungan_setor", "in", tab, "Potongan tabungan dari pencairan", nas, ln["id"],
                          petugas=pet, extra={"loan_id": ln["id"]})
    if ln.get("prev_loan_id"):
        ts = {"date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat()}
        await db.ledger.update_many({"ws": ws, "ref": ln["prev_loan_id"], "type": "pelunasan_topup"}, {"$set": ts})
        await db.loans.update_one({"id": ln["prev_loan_id"], "ws": ws}, {"$set": {"lunas_at": t.isoformat()}})
    await restamp(ws, ln["id"], [label, "adm", "tabungan_setor"], arch)
    await db.cashbond_usage.update_many({"ws": ws, "loan_id": ln["id"]}, {"$set": {"amount": cair}})
    await recalc_loan(ws, ln)


@api.put("/loans/{lid}")
async def edit_loan(lid: str, body: LoanInfoIn, u=Depends(need("pinjaman"))):
    await check_op(u)
    ln = await scoped_loan(u, lid)
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Nama nasabah wajib diisi")
    await apply_loan_numbers(u, ln, body)
    nas = {"name": name, "nik": body.nik.strip(), "phone": body.phone.strip(), "address": body.address.strip(), "wilayah": body.wilayah.strip()}
    await db.nasabah.update_one({"id": ln["nasabah_id"], "ws": u["ws"]}, {"$set": nas})
    await db.loans.update_many({"nasabah_id": ln["nasabah_id"], "ws": u["ws"]}, {"$set": {
        "nasabah_name": name, "phone": nas["phone"], "wilayah": nas["wilayah"]}})
    await db.loans.update_one({"id": lid, "ws": u["ws"]}, {"$set": {"color": body.color or ln.get("color", ""), "note": body.note.strip()[:300],
                                                       "edited_by": u["name"], "edited_at": now().isoformat()}})
    await db.ledger.update_many({"nasabah_id": ln["nasabah_id"], "ws": u["ws"]}, {"$set": {"nasabah_name": name}})
    await db.savings_tx.update_many({"nasabah_id": ln["nasabah_id"], "ws": u["ws"]}, {"$set": {"nasabah_name": name}})
    await db.payments.update_many({"loan_id": {"$in": [x["id"] for x in await find("loans", {"nasabah_id": ln["nasabah_id"], "ws": u["ws"]})]}, "ws": u["ws"]},
                                  {"$set": {"nasabah_name": name}})
    return await one("loans", {"id": lid, "ws": u["ws"]})


@api.delete("/loans/{lid}")
async def delete_loan(lid: str, u=Depends(need("pinjaman"))):
    await check_op(u)
    ln = await scoped_loan(u, lid)
    if await db.loans.count_documents({"ws": u["ws"], "prev_loan_id": lid}):
        raise HTTPException(400, "Pinjaman ini sudah di-top up, hapus pinjaman top up terlebih dahulu")
    await guard_archived(u["ws"], [lid] + [p["id"] for p in await find("payments", {"ws": u["ws"], "loan_id": lid})])
    old_tx = await find("savings_tx", {"ws": u["ws"], "ref": lid})
    await db.savings_tx.delete_many({"ws": u["ws"], "ref": lid})
    if await recompute_savings(u["ws"], ln["nasabah_id"]) is None:
        if old_tx:
            await db.savings_tx.insert_many([dict(x) for x in old_tx])
        await recompute_savings(u["ws"], ln["nasabah_id"])
        raise HTTPException(400, "Potongan tabungan pinjaman ini sudah ditarik, hapus membuat saldo tabungan minus")
    if ln.get("prev_loan_id"):
        prev = await one("loans", {"id": ln["prev_loan_id"], "ws": u["ws"]})
        restored = prev["total_utang"] - ln["sisa_lama"]
        await db.loans.update_one({"id": prev["id"], "ws": u["ws"]}, {"$set": {
            "status": "aktif", "paid_total": restored, "sisa": ln["sisa_lama"]}, "$unset": {"lunas_via": "", "lunas_at": ""}})
        await db.ledger.delete_many({"ws": u["ws"], "ref": prev["id"], "type": "pelunasan_topup"})
    pay_ids = [p["id"] for p in await find("payments", {"ws": u["ws"], "loan_id": lid})]
    await db.ledger.delete_many({"ws": u["ws"], "ref": {"$in": [lid] + pay_ids}})
    await db.payments.delete_many({"ws": u["ws"], "loan_id": lid})
    await db.cashbond_usage.delete_many({"ws": u["ws"], "loan_id": lid})
    await db.loans.delete_one({"id": lid, "ws": u["ws"]})
    return {"ok": True}


# ---------- payments ----------
async def record_payment(u, ln, amount, denda, kind, note, when=None):
    amount = round(amount)
    if denda < 0:
        raise HTTPException(400, "Denda tidak boleh negatif")
    if amount <= 0:
        raise HTTPException(400, "Jumlah bayar harus lebih dari 0")
    if amount > ln["sisa"]:
        raise HTTPException(400, "Jumlah bayar melebihi sisa utang")
    t = tx_time(when)
    if t.date().isoformat() < ln["date"]:
        raise HTTPException(400, f"Tanggal pembayaran tidak boleh sebelum tanggal pinjaman ({ln['date']})")
    paid = ln["paid_total"] + amount
    a = ln["angsuran"] or 1
    ke_from = min(ln["tenor"], int(ln["paid_total"] // a) + 1)
    ke_to = min(ln["tenor"], math.ceil(paid / a))
    angsuran_ke = str(ke_from) if ke_to <= ke_from else f"{ke_from}-{ke_to}"
    sisa = ln["total_utang"] - paid
    status = "lunas" if sisa <= 0 else "aktif"
    upd = {"paid_total": paid, "sisa": sisa, "status": status}
    if status == "lunas":
        upd["lunas_at"] = t.isoformat()
        upd["lunas_via"] = kind
    await db.loans.update_one({"id": ln["id"], "ws": u["ws"]}, {"$set": upd})
    bp = round(amount * ln["total_bunga"] / ln["total_utang"]) if ln["total_utang"] else 0
    pid = nid()
    pay = {"id": pid, "ws": u["ws"], "receipt_no": f"KW-{t.strftime('%Y%m%d')}-{pid[:6].upper()}", "loan_id": ln["id"],
           "nasabah_id": ln["nasabah_id"], "nasabah_name": ln["nasabah_name"], "phone": ln.get("phone", ""),
           "kind": kind, "amount": amount, "denda": round(denda), "total": amount + round(denda), "bunga_part": bp,
           "sisa_after": sisa, "paid_total": paid, "total_utang": ln["total_utang"], "lunas": status == "lunas",
           "petugas_id": u["id"], "petugas_name": u["name"], "loan_petugas": ln["petugas_name"], "note": note,
           "frequency": ln["frequency"], "angsuran": ln["angsuran"], "loan_kind": ln["kind"],
           "angsuran_ke": angsuran_ke, "tenor": ln["tenor"],
           "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat()}
    await db.payments.insert_one(dict(pay))
    nas = {"id": ln["nasabah_id"], "name": ln["nasabah_name"], "wilayah": ln.get("wilayah", "")}
    pet = owner_of(ln)
    typ = "pelunasan_cepat" if kind == "pelunasan_cepat" else "angsuran"
    await post_ledger(u, typ, "in", amount, f"{TYPE_LABEL[typ]} {pay['receipt_no']} (angsuran ke {angsuran_ke} dari {ln['tenor']})" + (" — LUNAS" if pay["lunas"] else ""),
                      nas, pid, petugas=pet, extra={"bunga_part": bp, "loan_id": ln["id"]})
    if denda > 0:
        await post_ledger(u, "denda", "in", denda, f"Denda keterlambatan {pay['receipt_no']}", nas, pid, petugas=pet,
                          extra={"loan_id": ln["id"]})
    return pay


@api.post("/payments")
async def pay(body: PayIn, u=Depends(need("pembayaran", "buku_cicilan"))):
    if not is_root(u):
        await check_op(u)
    ln = await scoped_loan(u, body.loan_id)
    if ln["status"] != "aktif":
        raise HTTPException(400, "Pinjaman tidak aktif")
    return await record_payment(u, ln, body.amount, body.denda, "angsuran", body.note, body.date)


@api.post("/loans/{lid}/payoff")
async def payoff(lid: str, body: PayoffIn, u=Depends(need("pinjaman", "pembayaran"))):
    if not is_root(u):
        await check_op(u)
    ln = await scoped_loan(u, lid)
    if ln["status"] != "aktif":
        raise HTTPException(400, "Pinjaman tidak aktif")
    return await record_payment(u, ln, ln["sisa"], body.denda, "pelunasan_cepat", body.note, body.date)


class PayEditIn(BaseModel):
    amount: float


async def editable_payment(u, pid):
    if not is_root(u):
        await check_op(u)
    p = await one("payments", {"id": pid, "ws": u["ws"]})
    if not p:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    ln = await scoped_loan(u, p["loan_id"])
    if ln.get("lunas_via") == "topup":
        raise HTTPException(400, "Pinjaman sudah dilunasi lewat top up, transaksi tidak dapat diubah")
    return p, ln


async def recalc_loan(ws, ln):
    pays = await find("payments", {"ws": ws, "loan_id": ln["id"]}, [("ts", 1)])
    a = ln["angsuran"] or 1
    paid = 0
    for x in pays:
        ke_from = min(ln["tenor"], int(paid // a) + 1)
        paid += x["amount"]
        ke_to = min(ln["tenor"], math.ceil(paid / a))
        ke = str(ke_from) if ke_to <= ke_from else f"{ke_from}-{ke_to}"
        s_after = ln["total_utang"] - paid
        await db.payments.update_one({"id": x["id"], "ws": ws}, {"$set": {"paid_total": paid, "sisa_after": s_after,
                                                                         "angsuran_ke": ke, "lunas": s_after <= 0}})
        typ = "pelunasan_cepat" if x["kind"] == "pelunasan_cepat" else "angsuran"
        await db.ledger.update_one({"ws": ws, "ref": x["id"], "type": typ}, {"$set": {
            "description": f"{TYPE_LABEL[typ]} {x['receipt_no']} (angsuran ke {ke} dari {ln['tenor']})" + (" — LUNAS" if s_after <= 0 else "")}})
    sisa = ln["total_utang"] - paid
    upd = {"paid_total": paid, "sisa": sisa, "status": "lunas" if sisa <= 0 else "aktif"}
    unset = {}
    if sisa <= 0:
        upd.update({"lunas_at": pays[-1]["ts"], "lunas_via": pays[-1]["kind"]})
    else:
        unset = {"lunas_at": "", "lunas_via": ""}
    await db.loans.update_one({"id": ln["id"], "ws": ws}, {"$set": upd, **({"$unset": unset} if unset else {})})


@api.put("/payments/{pid}")
async def edit_payment(pid: str, body: PayEditIn, u=Depends(need("pembayaran", "buku_cicilan"))):
    p, ln = await editable_payment(u, pid)
    await guard_archived(u["ws"], [pid])
    amount = round(body.amount)
    if amount <= 0:
        raise HTTPException(400, "Nominal harus lebih dari 0")
    if amount > ln["sisa"] + p["amount"]:
        raise HTTPException(400, "Nominal melebihi sisa utang")
    bp = round(amount * ln["total_bunga"] / ln["total_utang"]) if ln["total_utang"] else 0
    await db.payments.update_one({"id": pid, "ws": u["ws"]}, {"$set": {
        "amount": amount, "total": amount + p.get("denda", 0), "bunga_part": bp, "edited_by": u["name"],
        "edited_at": now().isoformat(), "old_amount": p.get("old_amount", p["amount"])}})
    await db.ledger.update_one({"ws": u["ws"], "ref": pid, "type": {"$in": ["angsuran", "pelunasan_cepat"]}},
                               {"$set": {"amount": amount, "bunga_part": bp, "edited_by": u["name"]}})
    await recalc_loan(u["ws"], ln)
    return await one("payments", {"id": pid, "ws": u["ws"]})


@api.delete("/payments/{pid}")
async def delete_payment(pid: str, u=Depends(need("pembayaran", "buku_cicilan"))):
    p, ln = await editable_payment(u, pid)
    await guard_archived(u["ws"], [pid])
    await db.payments.delete_one({"id": pid, "ws": u["ws"]})
    await db.ledger.delete_many({"ws": u["ws"], "ref": pid})
    await recalc_loan(u["ws"], ln)
    return {"ok": True}


@api.get("/payments")
async def list_payments(start: str, end: str, u=Depends(current_user)):
    check_range(start, end)
    q = {"ws": u["ws"], "date": {"$gte": start, "$lte": end}}
    if not is_root(u):
        q["loan_id"] = {"$in": [x["id"] for x in await find("loans", {"ws": u["ws"], **scope_q(u)}, proj={"id": 1})]}
    return await find("payments", q, [("ts", 1)])


@api.get("/billing")
async def billing(start: Optional[str] = None, end: Optional[str] = None, petugas_id: Optional[str] = None,
                  mode: Optional[str] = None, u=Depends(need("pembayaran"))):
    s = start or today()
    e = end or s
    check_range(s, e)
    d1, d2 = date.fromisoformat(s), date.fromisoformat(e)
    q = {"ws": u["ws"], "lunas_via": {"$ne": "topup"}, **scope_q(u)}
    if petugas_id:
        q["petugas_id"] = petugas_id
    loans = await find("loans", q, [("ts", 1)])
    pays = await find("payments", {"ws": u["ws"], "date": {"$gte": s, "$lte": e},
                                   "loan_id": {"$in": [x["id"] for x in loans]}}, [("ts", 1)])
    last, total = {}, {}
    for p in pays:
        last[p["loan_id"]] = p
        total[p["loan_id"]] = total.get(p["loan_id"], 0) + p["amount"]
    rows = []
    for ln in loans:
        p = last.get(ln["id"])
        if ln["status"] != "aktif" and not p:
            continue
        st = loan_state(ln, e)
        due_in = any(d1 <= x <= d2 for x in schedule_dates(ln))
        if mode == "due" and not (due_in or st["tunggakan"] > 0 or p):
            continue
        rows.append({**ln, "state": {**st, "due_in_range": due_in}, "paid_today": bool(p), "payment": p,
                     "paid_amount": total.get(ln["id"], 0)})
    rows.sort(key=lambda r: (r["status"] != "aktif", r["paid_today"], -r["state"]["tunggakan"]))
    return {"rows": rows, "payments": pays}


# ---------- buku cicilan ----------
class KetIn(BaseModel):
    ket: str = ""


@api.get("/buku-cicilan")
async def buku_cicilan(petugas_id: Optional[str] = None, wilayah: Optional[str] = None, status: Optional[str] = "aktif",
                       start: Optional[str] = None, end: Optional[str] = None, u=Depends(need("buku_cicilan", "pembayaran"))):
    today = datetime.now(TZ).date()
    try:
        s = date.fromisoformat(start) if start else today.replace(day=1)
        e = date.fromisoformat(end) if end else today
    except ValueError:
        raise HTTPException(400, "Format tanggal tidak valid")
    if e < s:
        raise HTTPException(400, "Tanggal akhir harus setelah tanggal awal")
    if (e - s).days > 123:
        raise HTTPException(400, "Rentang tanggal maksimal 4 bulan")
    q = {"ws": u["ws"], **scope_q(u)}
    if status == "aktif":
        q["status"] = {"$in": ["aktif", "lunas"]}
    elif status:
        q["status"] = status
    if petugas_id:
        q["petugas_id"] = petugas_id
    if wilayah:
        q["wilayah"] = wilayah
    loans = await find("loans", q, [("date", 1), ("ts", 1)])
    pays = await find("payments", {"ws": u["ws"], "loan_id": {"$in": [x["id"] for x in loans]}, "date": {"$gte": s.isoformat(), "$lte": e.isoformat()}}, [("ts", 1)])
    by = {}
    for p in pays:
        by.setdefault((p["loan_id"], p["date"][:7]), []).append(p)
    months, m = [], s.replace(day=1)
    while m <= e:
        key = m.strftime("%Y-%m")
        nm = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
        rows = []
        for ln in loans:
            if ln["date"][:7] > key or (status == "aktif" and ln["status"] == "lunas" and (ln.get("lunas_at") or "")[:7] <= key):
                continue
            cells = [[] for _ in range(31)]
            for p in by.get((ln["id"], key), []):
                cells[int(p["date"][8:10]) - 1].append(p)
            rows.append({"loan_id": ln["id"], "date": ln["date"], "nasabah_id": ln["nasabah_id"], "nasabah_name": ln["nasabah_name"],
                         "petugas_id": ln["petugas_id"], "petugas_name": ln["petugas_name"], "wilayah": ln.get("wilayah", ""),
                         "kind": ln["kind"], "color": ln.get("color", ""), "lunas_via": ln.get("lunas_via", ""),
                         "pokok": ln["pokok"], "angsuran": ln["angsuran"], "saldo": ln["total_utang"],
                         "tenor": ln["tenor"], "sisa": ln["sisa"], "status": ln["status"], "total_utang": ln["total_utang"],
                         "ket": ln.get("buku_ket", ""), "cells": cells[:30], "extra": cells[30],
                         "jumlah": sum(p["amount"] for c in cells for p in c)})
        months.append({"month": key, "from": max(s, m).isoformat(), "to": min(e, nm - timedelta(days=1)).isoformat(), "rows": rows})
        m = nm
    return {"start": s.isoformat(), "end": e.isoformat(), "months": months}


@api.put("/buku-cicilan/{lid}/ket")
async def buku_ket(lid: str, body: KetIn, u=Depends(need("buku_cicilan", "pembayaran"))):
    ln = await scoped_loan(u, lid)
    await db.loans.update_one({"id": ln["id"], "ws": u["ws"]}, {"$set": {"buku_ket": body.ket.strip()[:200]}})
    return {"ok": True}


# ---------- savings ----------
@api.get("/savings")
async def savings(u=Depends(need("tabungan"))):
    nas = await find("nasabah", {"ws": u["ws"], **scope_q(u)}, [("created_at", 1)])
    return await nasabah_summary(u["ws"], nas)


@api.get("/savings/tx")
async def savings_tx(start: str, end: str, nasabah_id: Optional[str] = None, u=Depends(need("tabungan"))):
    check_range(start, end)
    q = {"ws": u["ws"], "date": {"$gte": start, "$lte": end}}
    if not is_root(u):
        ids = [n["id"] for n in await find("nasabah", {"ws": u["ws"], **scope_q(u)}, proj={"id": 1})]
        q["nasabah_id"] = {"$in": ids}
    if nasabah_id:
        q["nasabah_id"] = nasabah_id if is_root(u) or nasabah_id in q["nasabah_id"]["$in"] else "__none__"
    return await find("savings_tx", q, [("ts", 1)])


async def savings_move(u, body: SavingIn, typ):
    await check_op(u)
    n = await one("nasabah", {"id": body.nasabah_id, "ws": u["ws"], **scope_q(u)})
    if not n:
        raise HTTPException(404, "Nasabah tidak ditemukan")
    amt = round(body.amount)
    if amt <= 0:
        raise HTTPException(400, "Jumlah harus lebih dari 0")
    if typ == "tarik":
        if await db.loans.count_documents({"ws": u["ws"], "nasabah_id": n["id"], "status": "aktif"}):
            raise HTTPException(400, "Penarikan hanya dapat dilakukan setelah seluruh pinjaman lunas")
        if amt > n.get("savings", 0):
            raise HTTPException(400, "Saldo tabungan tidak mencukupi")
    t = tx_time(body.date)
    inc = amt if typ == "setor" else -amt
    await db.nasabah.update_one({"id": n["id"], "ws": u["ws"]}, {"$inc": {"savings": inc}})
    bal = n.get("savings", 0) + inc
    tid = nid()
    tx = {"id": tid, "ws": u["ws"], "receipt_no": f"TB-{t.strftime('%Y%m%d')}-{tid[:6].upper()}", "nasabah_id": n["id"],
          "nasabah_name": n["name"], "phone": n.get("phone", ""), "type": typ, "amount": amt, "balance": bal, "ref": tid,
          "note": body.note, "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(),
          "petugas_name": u["name"]}
    await db.savings_tx.insert_one(dict(tx))
    await post_ledger(u, "penarikan_tabungan" if typ == "tarik" else "tabungan_setor", "out" if typ == "tarik" else "in",
                      amt, f"{'Penarikan' if typ == 'tarik' else 'Setoran'} tabungan {tx['receipt_no']}", n, tid, petugas=owner_of(n))
    return tx


@api.post("/savings/withdraw")
async def withdraw(body: SavingIn, u=Depends(need("tabungan"))):
    return await savings_move(u, body, "tarik")


@api.post("/savings/deposit")
async def deposit(body: SavingIn, u=Depends(need("tabungan"))):
    return await savings_move(u, body, "setor")


class SavingEditIn(BaseModel):
    amount: float
    note: str = ""
    date: Optional[str] = None


async def recompute_savings(ws, nasabah_id):
    txs = await find("savings_tx", {"ws": ws, "nasabah_id": nasabah_id}, [("ts", 1)])
    bal, upd = 0, []
    for t in txs:
        bal += t["amount"] if t["type"] == "setor" else -t["amount"]
        if bal < 0:
            return None
        upd.append((t["id"], bal))
    for i, b in upd:
        await db.savings_tx.update_one({"id": i, "ws": ws}, {"$set": {"balance": b}})
    await db.nasabah.update_one({"id": nasabah_id, "ws": ws}, {"$set": {"savings": bal}})
    return bal


async def scoped_saving(u, tid):
    t = await one("savings_tx", {"id": tid, "ws": u["ws"]})
    if not t or not await one("nasabah", {"id": t["nasabah_id"], "ws": u["ws"], **scope_q(u)}):
        raise HTTPException(404, "Transaksi tabungan tidak ditemukan")
    if t.get("ref") != tid:
        raise HTTPException(400, "Potongan tabungan dari pencairan hanya bisa diubah lewat data pinjaman")
    return t


@api.put("/savings/tx/{tid}")
async def edit_saving(tid: str, body: SavingEditIn, u=Depends(need("tabungan"))):
    t = await scoped_saving(u, tid)
    await guard_archived(u["ws"], [tid])
    amt = round(body.amount)
    if amt <= 0:
        raise HTTPException(400, "Jumlah harus lebih dari 0")
    upd = {"amount": amt, "note": body.note}
    if body.date and body.date != t["date"]:
        t2 = tx_time(body.date)
        upd.update({"date": t2.date().isoformat(), "time": t2.strftime("%H:%M:%S"), "ts": t2.isoformat()})
    await db.savings_tx.update_one({"id": tid, "ws": u["ws"]}, {"$set": upd})
    if await recompute_savings(u["ws"], t["nasabah_id"]) is None:
        await db.savings_tx.update_one({"id": tid, "ws": u["ws"]}, {"$set": {k: t.get(k) for k in upd}})
        await recompute_savings(u["ws"], t["nasabah_id"])
        raise HTTPException(400, "Perubahan membuat saldo tabungan menjadi minus")
    await db.ledger.update_one({"ws": u["ws"], "ref": tid}, {"$set": {
        "amount": amt, **{k: upd[k] for k in ("date", "time", "ts") if k in upd}}})
    return {"ok": True}


@api.delete("/savings/tx/{tid}")
async def delete_saving(tid: str, u=Depends(need("tabungan"))):
    t = await scoped_saving(u, tid)
    await guard_archived(u["ws"], [tid])
    await db.savings_tx.delete_one({"id": tid, "ws": u["ws"]})
    if await recompute_savings(u["ws"], t["nasabah_id"]) is None:
        await db.savings_tx.insert_one(dict(t))
        await recompute_savings(u["ws"], t["nasabah_id"])
        raise HTTPException(400, "Menghapus transaksi ini membuat saldo tabungan menjadi minus")
    await db.ledger.delete_many({"ws": u["ws"], "ref": tid})
    return {"ok": True}


# ---------- bulk payment ----------
def due_in_period(ln, d1, d2):
    dues = schedule_dates(ln)
    a, total = ln["angsuran"], ln["total_utang"]
    before = min(sum(1 for x in dues if x < d1) * a, total)
    upto = min(sum(1 for x in dues if x <= d2) * a, total)
    amt = max(0, upto - max(ln["paid_total"], before))
    return min(amt, ln["sisa"]), sum(1 for x in dues if d1 <= x <= d2)


@api.get("/payments/bulk-preview")
async def bulk_preview(start: str, end: str, petugas_id: Optional[str] = None, u=Depends(need("pembayaran"))):
    check_range(start, end)
    d1, d2 = date.fromisoformat(start), date.fromisoformat(end)
    q = {"ws": u["ws"], "status": "aktif", **scope_q(u)}
    if petugas_id:
        q["petugas_id"] = petugas_id
    rows = []
    for ln in await find("loans", q, [("ts", 1)]):
        amt, cnt = due_in_period(ln, d1, d2)
        if amt > 0:
            rows.append({"id": ln["id"], "loan_id": ln["id"], "nasabah_name": ln["nasabah_name"], "wilayah": ln.get("wilayah", ""),
                         "petugas_name": ln["petugas_name"], "angsuran": ln["angsuran"], "count": cnt, "amount": amt,
                         "sisa": ln["sisa"], "frequency": ln["frequency"]})
    return rows


class BulkItem(BaseModel):
    loan_id: str
    amount: float


class BulkIn(BaseModel):
    items: List[BulkItem]
    date: Optional[str] = None
    note: str = ""


@api.post("/payments/bulk")
async def bulk_pay(body: BulkIn, u=Depends(need("pembayaran"))):
    if not is_root(u):
        await check_op(u)
    out, errors = [], []
    for it in body.items:
        try:
            ln = await scoped_loan(u, it.loan_id)
            if ln["status"] != "aktif":
                raise HTTPException(400, "Pinjaman tidak aktif")
            out.append(await record_payment(u, ln, min(round(it.amount), ln["sisa"]), 0, "angsuran",
                                            body.note or "Pembayaran massal", body.date))
        except HTTPException as e:
            errors.append({"loan_id": it.loan_id, "error": e.detail})
    return {"payments": out, "errors": errors}


# ---------- file storage (nasabah documents) ----------
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
APP_NAME = "koperasi"
ALLOWED_FILES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "pdf": "application/pdf"}
MAX_FILE = 10 * 1024 * 1024
_storage_key = None


def init_storage(force=False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": os.environ.get("EMERGENT_LLM_KEY")}, timeout=30)
    r.raise_for_status()
    _storage_key = r.json()["storage_key"]
    return _storage_key


def put_object(path, data, ctype):
    r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(), "Content-Type": ctype},
                     data=data, timeout=120)
    if r.status_code == 404:
        r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(True), "Content-Type": ctype},
                         data=data, timeout=120)
    r.raise_for_status()
    return r.json()


def get_object(path):
    r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage()}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


async def scoped_nasabah(u, nid_):
    n = await one("nasabah", {"id": nid_, "ws": u["ws"], **scope_q(u)})
    if not n:
        raise HTTPException(404, "Nasabah tidak ditemukan")
    return n


@api.post("/nasabah/{nid_}/files")
async def upload_nasabah_file(nid_: str, file: UploadFile = File(...), label: str = Form("Lainnya"), u=Depends(need("nasabah"))):
    n = await scoped_nasabah(u, nid_)
    ext = (file.filename or "").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ""
    if ext not in ALLOWED_FILES:
        raise HTTPException(400, "Format file harus JPG, PNG, WEBP atau PDF")
    data = await file.read()
    if len(data) > MAX_FILE:
        raise HTTPException(400, "Ukuran file maksimal 10 MB")
    path = f"{APP_NAME}/{u['ws']}/nasabah/{n['id']}/{uuid.uuid4().hex}.{ext}"
    try:
        res = await asyncio.to_thread(put_object, path, data, ALLOWED_FILES[ext])
    except Exception:
        raise HTTPException(502, "Gagal mengunggah file ke penyimpanan, coba lagi")
    doc = {"id": nid(), "ws": u["ws"], "nasabah_id": n["id"], "nasabah_name": n["name"], "label": label,
           "storage_path": res["path"], "original_filename": file.filename, "content_type": ALLOWED_FILES[ext],
           "size": res.get("size", len(data)), "is_deleted": False, "uploaded_by": u["name"], "created_at": now().isoformat()}
    await db.files.insert_one(dict(doc))
    return doc


@api.get("/nasabah/{nid_}/files")
async def list_nasabah_files(nid_: str, u=Depends(need("nasabah"))):
    await scoped_nasabah(u, nid_)
    return await find("files", {"ws": u["ws"], "nasabah_id": nid_, "is_deleted": False}, [("created_at", 1)])


@api.get("/files/{fid}")
async def download_file(fid: str, u=Depends(need("nasabah"))):
    f = await one("files", {"id": fid, "ws": u["ws"], "is_deleted": False})
    if not f:
        raise HTTPException(404, "File tidak ditemukan")
    await scoped_nasabah(u, f["nasabah_id"])
    try:
        data, _ = await asyncio.to_thread(get_object, f["storage_path"])
    except Exception:
        raise HTTPException(502, "Gagal mengambil file dari penyimpanan")
    return Response(content=data, media_type=f["content_type"])


@api.delete("/files/{fid}")
async def delete_file(fid: str, u=Depends(need("nasabah"))):
    f = await one("files", {"id": fid, "ws": u["ws"], "is_deleted": False})
    if not f:
        raise HTTPException(404, "File tidak ditemukan")
    await scoped_nasabah(u, f["nasabah_id"])
    await db.files.update_one({"id": fid, "ws": u["ws"]}, {"$set": {"is_deleted": True, "deleted_by": u["name"]}})
    return {"ok": True}


class OpsIn(BaseModel):
    petugas_id: Optional[str] = None
    wilayah: str = ""
    kategori: str = "Lainnya"
    amount: float
    date: Optional[str] = None
    note: str = ""


async def ops_post(u, body, doc_id):
    p = await resolve_petugas(u, body.petugas_id if is_root(u) else u["id"])
    if round(body.amount) <= 0:
        raise HTTPException(400, "Nominal harus lebih dari 0")
    t = tx_time(body.date)
    doc = {"id": doc_id, "ws": u["ws"], "petugas_id": p["id"], "petugas_name": p["name"], "wilayah": body.wilayah,
           "kategori": body.kategori.strip()[:60] or "Lainnya", "amount": round(body.amount), "note": body.note.strip()[:300],
           "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(), "input_by": u["name"], "input_by_id": u["id"]}
    await db.ledger.delete_many({"ws": u["ws"], "ref": doc_id, "type": "operasional"})
    await post_ledger(u, "operasional", "out", doc["amount"], f"Biaya operasional: {doc['kategori']}" + (f" — {doc['note']}" if doc["note"] else ""),
                      None, doc_id, petugas={**p, "wilayah": body.wilayah or p.get("wilayah", "")})
    return doc


async def ops_get(u, oid):
    o = await one("operasional", {"id": oid, "ws": u["ws"]})
    if not o or (not is_root(u) and o["petugas_id"] != u["id"] and o.get("input_by_id") != u["id"]):
        raise HTTPException(404, "Data operasional tidak ditemukan")
    if not is_root(u):
        await check_op(u)
    return o


@api.get("/operasional")
async def list_ops(start: str, end: str, petugas_id: Optional[str] = None, wilayah: Optional[str] = None, u=Depends(need("operasional"))):
    check_range(start, end)
    q = {"ws": u["ws"], "date": {"$gte": start, "$lte": end}}
    if not is_root(u):
        q["$or"] = [{"petugas_id": u["id"]}, {"input_by_id": u["id"]}]
    elif petugas_id:
        q["petugas_id"] = petugas_id
    if wilayah:
        q["wilayah"] = wilayah
    return await find("operasional", q, [("date", 1), ("ts", 1)])


@api.post("/operasional")
async def add_ops(body: OpsIn, u=Depends(need("operasional"))):
    if not is_root(u):
        await check_op(u)
    doc = await ops_post(u, body, nid())
    await db.operasional.insert_one(dict(doc))
    return doc


@api.put("/operasional/{oid}")
async def edit_ops(oid: str, body: OpsIn, u=Depends(need("operasional"))):
    old_ops = await ops_get(u, oid)
    arch = await guard_archived(u["ws"], [oid])
    doc = await ops_post(u, body, oid)
    if doc.get("petugas_id") == old_ops.get("petugas_id"):
        await restamp(u["ws"], oid, ["operasional"], arch)
    await db.operasional.replace_one({"id": oid, "ws": u["ws"]}, dict(doc))
    return doc


@api.delete("/operasional/{oid}")
async def del_ops(oid: str, u=Depends(need("operasional"))):
    await ops_get(u, oid)
    await guard_archived(u["ws"], [oid])
    await db.operasional.delete_one({"id": oid, "ws": u["ws"]})
    await db.ledger.delete_many({"ws": u["ws"], "ref": oid, "type": "operasional"})
    return {"ok": True}


CUR = {"direction": {"$in": ["in", "out"]}, "type": {"$ne": "modal"}, "archived": {"$ne": True}}


async def staff_balances(ws, only=None):
    users = await find("users", {"ws": ws, **({"id": only} if only else {})}, [("created_at", 1)], {"password_hash": 0, "menus": 0})
    led = await find("ledger", {"ws": ws, **CUR}, proj={"petugas_id": 1, "direction": 1, "amount": 1, "type": 1})
    modal = await find("staff_modal", {"ws": ws})
    nas = await find("nasabah", {"ws": ws}, proj={"petugas_id": 1, "wilayah": 1})
    for us in users:
        mine = [x for x in led if x["petugas_id"] == us["id"]]
        us["modal"] = sum(x["amount"] for x in mine if x["type"] == "cashbond_petugas")
        us["masuk"] = sum(x["amount"] for x in mine if x["direction"] == "in")
        us["keluar"] = sum(x["amount"] for x in mine if x["direction"] == "out")
        us["saldo"] = us["masuk"] - us["keluar"]
        us["total_nasabah"] = sum(1 for n in nas if n["petugas_id"] == us["id"])
        us["wilayahs"] = sorted({m.get("wilayah") for m in modal if m["petugas_id"] == us["id"] and m.get("wilayah")} |
                                {n.get("wilayah") for n in nas if n["petugas_id"] == us["id"] and n.get("wilayah")} |
                                ({us["wilayah"]} if us.get("wilayah") else set()))
    return users


@api.get("/staff-balances")
async def get_staff_balances(u=Depends(current_user)):
    return await staff_balances(u["ws"], None if is_root(u) else u["id"])


# ---------- cashbond petugas ----------
async def period_detail(ws, p, rows=True):
    q = {"ws": ws, "petugas_id": p["petugas_id"], **CUR} if p["status"] == "open" else \
        {"ws": ws, "archive_period_id": p["id"], "direction": {"$in": ["in", "out"]}}
    led = await find("ledger", q, [("ts", 1)])
    run = 0
    for r in led:
        run += r["amount"] if r["direction"] == "in" else -r["amount"]
        r["saldo"] = run
    p["masuk"] = sum(x["amount"] for x in led if x["direction"] == "in")
    p["keluar"] = sum(x["amount"] for x in led if x["direction"] == "out")
    p["saldo"] = p["masuk"] - p["keluar"]
    p["used"], p["sisa"] = p["keluar"], p["saldo"]
    p["rows"] = led if rows else []
    return p


@api.get("/cashbond/periods")
async def cb_periods(petugas_id: Optional[str] = None, u=Depends(need("cashbond_petugas", "pinjaman"))):
    q = {"ws": u["ws"]}
    if not is_root(u):
        q["petugas_id"] = u["id"]
    elif petugas_id:
        q["petugas_id"] = petugas_id
    out = []
    for p in await find("cashbond_periods", q, [("created_at", 1)]):
        out.append(await period_detail(u["ws"], p, False))
    return out


@api.get("/cashbond/periods/{pid}")
async def cb_period(pid: str, u=Depends(need("cashbond_petugas"))):
    p = await one("cashbond_periods", {"id": pid, "ws": u["ws"]})
    if not p or (not is_root(u) and p["petugas_id"] != u["id"]):
        raise HTTPException(404, "Periode tidak ditemukan")
    return await period_detail(u["ws"], await ensure_setoran_ids(u["ws"], p))


@api.post("/cashbond/setoran")
async def cb_setoran(body: CashbondIn, u=Depends(need("cashbond_petugas"))):
    if body.amount <= 0:
        raise HTTPException(400, "Jumlah harus lebih dari 0")
    p = await resolve_petugas(u, body.petugas_id if is_root(u) else u["id"])
    t = tx_time(body.date)
    per = await open_period(u["ws"], p["id"])
    entry = {"id": nid(), "amount": round(body.amount), "note": body.note, "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"),
             "input_by": u["name"]}
    if per:
        await db.cashbond_periods.update_one({"id": per["id"]}, {"$inc": {"modal": entry["amount"]}, "$push": {"setoran": entry}})
    else:
        n = await db.cashbond_periods.count_documents({"ws": u["ws"], "petugas_id": p["id"]})
        per = {"id": nid(), "ws": u["ws"], "petugas_id": p["id"], "petugas_name": p["name"], "period_no": n + 1,
               "modal": entry["amount"], "setoran": [entry], "status": "open", "created_at": t.isoformat(),
               "start_date": t.date().isoformat()}
        await db.cashbond_periods.insert_one(dict(per))
    await post_ledger(u, "cashbond_petugas", "in", entry["amount"],
                      f"Setoran cashbond periode #{per['period_no']} untuk {p['name']}", None, per["id"], petugas=p,
                      extra={"setoran_id": entry["id"]})
    return {"ok": True, "period_id": per["id"]}


async def ensure_setoran_ids(ws, p):
    if all(e.get("id") for e in p.get("setoran", [])):
        return p
    led = await find("ledger", {"ws": ws, "ref": p["id"], "type": "cashbond_petugas"}, [("ts", 1)])
    for i, e in enumerate(p.get("setoran", [])):
        if not e.get("id"):
            e["id"] = nid()
            if i < len(led) and not led[i].get("setoran_id"):
                await db.ledger.update_one({"id": led[i]["id"]}, {"$set": {"setoran_id": e["id"]}})
    await db.cashbond_periods.update_one({"id": p["id"]}, {"$set": {"setoran": p["setoran"]}})
    return p


async def editable_setoran(u, sid):
    p = await one("cashbond_periods", {"ws": u["ws"], "setoran.id": sid})
    if not p or (not is_root(u) and p["petugas_id"] != u["id"]):
        raise HTTPException(404, "Setoran tidak ditemukan")
    return p


@api.put("/cashbond/setoran/{sid}")
async def cb_setoran_edit(sid: str, body: CashbondIn, u=Depends(need("cashbond_petugas"))):
    if body.amount <= 0:
        raise HTTPException(400, "Jumlah harus lebih dari 0")
    p = await editable_setoran(u, sid)
    old = next(e for e in p["setoran"] if e["id"] == sid)
    led = await one("ledger", {"ws": u["ws"], "setoran_id": sid})
    if (not body.date or body.date == old["date"]) and led:
        t = datetime.fromisoformat(led["ts"])
    else:
        t = tx_time(body.date)
    for e in p["setoran"]:
        if e["id"] == sid:
            e.update({"amount": round(body.amount), "note": body.note, "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"),
                      "edited_by": u["name"]})
    modal = sum(e["amount"] for e in p["setoran"])
    start = min(e["date"] for e in p["setoran"])
    await db.cashbond_periods.update_one({"id": p["id"]}, {"$set": {"setoran": p["setoran"], "modal": modal, "start_date": start}})
    await db.ledger.update_one({"ws": u["ws"], "setoran_id": sid}, {"$set": {
        "amount": round(body.amount), "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"), "ts": t.isoformat(), "edited_by": u["name"]}})
    return {"ok": True}


@api.delete("/cashbond/setoran/{sid}")
async def cb_setoran_delete(sid: str, u=Depends(need("cashbond_petugas"))):
    p = await editable_setoran(u, sid)
    rest = [e for e in p["setoran"] if e["id"] != sid]
    await db.ledger.delete_one({"ws": u["ws"], "setoran_id": sid})
    if p["status"] == "open" and not rest and not await db.ledger.count_documents({"ws": u["ws"], "petugas_id": p["petugas_id"], **CUR}):
        await db.cashbond_periods.delete_one({"id": p["id"]})
        return {"ok": True, "period_deleted": True}
    upd = {"setoran": rest, "modal": sum(e["amount"] for e in rest)}
    if rest:
        upd["start_date"] = min(e["date"] for e in rest)
    await db.cashbond_periods.update_one({"id": p["id"]}, {"$set": upd})
    return {"ok": True, "period_deleted": False}


@api.get("/cashbond/mutasi")
async def cb_mutasi(start: str, end: str, petugas_id: Optional[str] = None, wilayah: Optional[str] = None,
                    u=Depends(need("cashbond_petugas"))):
    if not is_root(u):
        petugas_id = u["id"]
    return await ledger_report(u["ws"], start, end, None, petugas_id, None, None, wilayah)


@api.post("/cashbond/periods/{pid}/confirm")
async def cb_confirm(pid: str, u=Depends(need("cashbond_petugas"))):
    p = await one("cashbond_periods", {"id": pid, "ws": u["ws"]})
    if not p or (not is_root(u) and p["petugas_id"] != u["id"]):
        raise HTTPException(404, "Periode tidak ditemukan")
    if p["status"] != "open":
        raise HTTPException(400, "Periode sudah dikonfirmasi")
    p = await period_detail(u["ws"], p, False)
    t = now()
    await db.ledger.update_many({"ws": u["ws"], "petugas_id": p["petugas_id"], **CUR},
                                {"$set": {"archived": True, "archive_period_id": pid}})
    await db.cashbond_periods.update_one({"id": pid}, {"$set": {"status": "confirmed", "confirmed_at": t.isoformat(), "end_date": t.date().isoformat(),
                                                                "confirmed_by": u["name"], "final_masuk": p["masuk"], "final_keluar": p["keluar"],
                                                                "final_saldo": p["saldo"]}})
    pet = await one("users", {"id": p["petugas_id"], "ws": u["ws"]}) or {"id": p["petugas_id"], "name": p["petugas_name"]}
    await post_ledger(u, "cashbond_konfirmasi", "info", p["saldo"],
                      f"Konfirmasi cashbond periode #{p['period_no']} — periode ditutup & diarsipkan, saldo akhir Rp {p['saldo']:,.0f}".replace(",", "."),
                      None, pid, petugas=pet, extra={"archived": True, "archive_period_id": pid})
    return {"ok": True}


# ---------- reports ----------
PROFIT_TYPES = ["adm", "denda", "angsuran", "pelunasan_cepat", "pelunasan_topup"]
PAY_TYPES = ("angsuran", "pelunasan_cepat", "pelunasan_topup")


def to_profit(r):
    if r["type"] in PAY_TYPES:
        r["description"] = f"Bunga dari {r['type_label']} Rp {r['amount']:,.0f}".replace(",", ".") + f" — {r['description']}"
        r["type_label"] = "Bunga (Profit)"
        r["amount"] = r.get("bunga_part", 0)
    return r


async def ledger_report(ws, start, end, types=None, petugas_id=None, q=None, scope=None, wilayah=None):
    check_range(start, end)
    base = {"ws": ws, **(scope or {})}
    tlist = [x for x in (types or "").split(",") if x]
    profit = "profit" in tlist
    explicit = set(tlist) - {"profit"}
    if profit:
        base["type"] = {"$in": list(set(PROFIT_TYPES) | explicit)}
    elif tlist:
        base["type"] = {"$in": [t for t in tlist if t != "modal"]}
    else:
        base["type"] = {"$ne": "modal"}
    if wilayah:
        base["wilayah"] = wilayah
    if petugas_id:
        base["petugas_id"] = petugas_id
    if q:
        base["nasabah_name"] = {"$regex": q, "$options": "i"}
    before = await find("ledger", {**base, "date": {"$lt": start}},
                        proj={"direction": 1, "amount": 1, "type": 1, "type_label": 1, "bunga_part": 1, "description": 1})
    rows = await find("ledger", {**base, "date": {"$gte": start, "$lte": end}}, [("ts", 1)])
    if profit:
        conv = lambda x: x if x["type"] in explicit else to_profit(x)
        before = [conv(x) for x in before]
        rows = [r for r in (conv(x) for x in rows) if r["amount"] > 0]
    saldo_awal = sum(x["amount"] if x["direction"] == "in" else -x["amount"] if x["direction"] == "out" else 0 for x in before)
    run = saldo_awal
    tin = tout = 0
    for r in rows:
        if r["direction"] == "in":
            run += r["amount"]
            tin += r["amount"]
        elif r["direction"] == "out":
            run -= r["amount"]
            tout += r["amount"]
        r["saldo"] = run
    return {"saldo_awal": saldo_awal, "rows": rows, "total_masuk": tin, "total_keluar": tout, "saldo_akhir": run,
            "types": TYPE_LABEL}


@api.get("/ledger")
async def ledger(start: str, end: str, type: Optional[str] = None, petugas_id: Optional[str] = None, q: Optional[str] = None,
                 wilayah: Optional[str] = None, u=Depends(need("laporan_keuangan", "dasbor"))):
    if "profit" in (type or "").split(",") and not is_root(u):
        raise HTTPException(403, "Laporan profit hanya untuk Admin Utama")
    return await ledger_report(u["ws"], start, end, type, petugas_id, q, ledger_scope(u), wilayah)


@api.get("/wilayah")
async def wilayah_list(u=Depends(current_user)):
    if not is_root(u):
        return u["wilayahs"]
    ws = {"ws": u["ws"]}
    vals = set(await db.users.distinct("wilayah", ws)) | set(await db.staff_modal.distinct("wilayah", ws)) | \
        set(await db.nasabah.distinct("wilayah", ws))
    return sorted(v for v in vals if v)


async def wilayah_breakdown(u):
    ws = u["ws"]
    led = await find("ledger", {"ws": ws, **CUR, **ledger_scope(u)},
                     proj={"petugas_id": 1, "petugas_name": 1, "wilayah": 1, "direction": 1, "amount": 1, "type": 1})
    rows = {}

    def key(pid, pname, w):
        k = (pid, w or "-")
        if k not in rows:
            rows[k] = {"id": f"{pid}-{w}", "petugas_id": pid, "petugas_name": pname, "wilayah": w or "-", "modal": 0, "masuk": 0, "keluar": 0}
        return rows[k]
    for x in led:
        r = key(x["petugas_id"], x["petugas_name"], x.get("wilayah"))
        r["masuk" if x["direction"] == "in" else "keluar"] += x["amount"]
        if x["type"] == "cashbond_petugas":
            r["modal"] += x["amount"]
    out = sorted(rows.values(), key=lambda r: (r["petugas_name"], r["wilayah"]))
    for r in out:
        r["saldo"] = r["masuk"] - r["keluar"]
    return out


@api.get("/reports/adm")
async def report_adm(start: str, end: str, u=Depends(need("adm"))):
    check_range(start, end)
    rows = await find("ledger", {"ws": u["ws"], "type": "adm", "date": {"$gte": start, "$lte": end}, **ledger_scope(u)},
                      [("ts", 1)])
    run = 0
    for r in rows:
        run += r["amount"]
        r["saldo"] = run
    return {"rows": rows, "total": run}


@api.get("/reports/petugas")
async def report_petugas(start: str, end: str, petugas_id: Optional[str] = None, wilayah: Optional[str] = None,
                         u=Depends(need("laporan_petugas"))):
    check_range(start, end)
    if not is_root(u):
        petugas_id = u["id"]
    users = await staff_balances(u["ws"], None if is_root(u) else u["id"])
    if wilayah:
        users = [x for x in users if wilayah in x["wilayahs"]]
        wb = {r["petugas_id"]: r for r in await wilayah_breakdown(u) if r["wilayah"] == wilayah}
        nasw = await find("nasabah", {"ws": u["ws"], "wilayah": wilayah}, proj={"petugas_id": 1})
        for us in users:
            r = wb.get(us["id"], {})
            for k in ("modal", "masuk", "keluar", "saldo"):
                us[k] = r.get(k, 0)
            us["total_nasabah"] = sum(1 for n in nasw if n["petugas_id"] == us["id"])
    led = await find("ledger", {"ws": u["ws"], "date": {"$gte": start, "$lte": end}, **({"wilayah": wilayah} if wilayah else {})},
                     proj={"petugas_id": 1, "direction": 1, "amount": 1})
    for us in users:
        mine = [x for x in led if x["petugas_id"] == us["id"]]
        us["periode_masuk"] = sum(x["amount"] for x in mine if x["direction"] == "in")
        us["periode_keluar"] = sum(x["amount"] for x in mine if x["direction"] == "out")
        us["periode_transaksi"] = len(mine)
    detail = await ledger_report(u["ws"], start, end, None, petugas_id if is_root(u) else None, None, ledger_scope(u),
                                 wilayah) if petugas_id else None
    return {"summary": users, "detail": detail}


class StortingManualIn(BaseModel):
    petugas_id: str
    wilayah: str = ""
    date: str
    tunai: float = 0
    tf: float = 0


@api.get("/reports/storting")
async def report_storting(month: Optional[str] = None, petugas_id: Optional[str] = None, wilayah: Optional[str] = None,
                          u=Depends(need("storting"))):
    ws = u["ws"]
    month = month or datetime.now(TZ).strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(400, "Format bulan tidak valid")
    if not is_root(u):
        petugas_id = u["id"]
    first = date.fromisoformat(f"{month}-01")
    last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    s, e = first.isoformat(), last.isoformat()
    pq = {"petugas_id": petugas_id} if petugas_id else {}
    wq = {"wilayah": wilayah} if wilayah else {}
    rng = {"$gte": s, "$lte": e}
    loans = await find("loans", {"ws": ws, **pq, **wq})
    pays = await find("payments", {"ws": ws, "loan_id": {"$in": [x["id"] for x in loans]}, "date": rng}, proj={"amount": 1, "date": 1})
    tarik = await find("ledger", {"ws": ws, **pq, **wq, "type": "penarikan_tabungan", "date": rng}, proj={"amount": 1, "date": 1})
    setor = await find("ledger", {"ws": ws, **pq, **wq, "type": "tabungan_setor", "date": rng}, proj={"amount": 1, "date": 1})
    kas = await find("ledger", {"ws": ws, **pq, "type": "cashbond_petugas", "date": rng}, proj={"amount": 1, "date": 1})
    man = await find("storting_manual", {"ws": ws, **pq, "date": rng})
    paid_upto = await find("payments", {"ws": ws, "loan_id": {"$in": [x["id"] for x in loans]}, "date": {"$lte": e}}, proj={"loan_id": 1, "amount": 1})
    paid = {}
    for p in paid_upto:
        paid[p["loan_id"]] = paid.get(p["loan_id"], 0) + p["amount"]
    saldo = sum(0 if ln["status"] == "lunas" and (ln.get("lunas_at") or "")[:10] <= e else max(0, ln["total_utang"] - paid.get(ln["id"], 0))
                for ln in loans if ln["date"][:10] <= e)
    nama = "Semua Petugas"
    if petugas_id:
        pu = await one("users", {"id": petugas_id, "ws": ws})
        nama = pu["name"] if pu else "-"
    today = datetime.now(TZ).date()

    def lun(ln):
        return (ln.get("lunas_at") or "")[:10] if ln["status"] == "lunas" else ""

    def by(arr, k):
        return sum(x["amount"] for x in arr if x["date"] == k)

    rows, acc = [], {"drop": 0, "adm": 0, "tab": 0, "tabm": 0, "st": 0}
    d = first
    while d <= last:
        k = d.isoformat()
        new = [ln for ln in loans if ln["date"][:10] == k]
        done = [ln for ln in loans if lun(ln) == k]
        act = [ln for ln in loans if ln["date"][:10] <= k and not (lun(ln) and lun(ln) <= k)]
        mrow = [m for m in man if m["date"] == k]
        drop = sum(ln["pokok"] for ln in new)
        h = {"drop": drop, "adm": round(drop * 0.10), "tab": by(tarik, k), "tabm": by(setor, k),
             "st": by(pays, k) + sum(ln.get("sisa_lama", 0) for ln in new if ln["kind"] == "topup")}
        kb = by(kas, k)
        for x in acc:
            acc[x] += h[x]
        rows.append({"date": k, "day": d.day, "future": d > today, "libur": k in (HOLIDAYS.get(ws) or set()),
                     "ang_m": sum(1 for ln in new if ln["kind"] != "topup"), "ang_k": sum(1 for ln in done if ln.get("lunas_via") != "topup"),
                     "ang_j": len(act), "tg_m": sum(ln["angsuran"] for ln in new), "tg_k": sum(ln["angsuran"] for ln in done),
                     "tg_j": sum(ln["angsuran"] for ln in act), "drop_h": h["drop"], "drop_j": acc["drop"], "adm_h": h["adm"],
                     "adm_j": acc["adm"], "tab_m": h["tabm"], "tab_k": h["tab"], "tab_j": acc["tab"], "st_h": h["st"], "st_j": acc["st"],
                     "kasbon": kb, "tunai": kb + h["st"] + h["adm"] + h["tabm"] - h["drop"] - h["tab"], "tf": sum(m["tf"] for m in mrow)})
        d += timedelta(days=1)
    return {"month": month, "nama": nama, "wilayah": wilayah or "", "saldo": round(saldo), "editable": bool(petugas_id), "rows": rows}


@api.put("/reports/storting/manual")
async def storting_manual(body: StortingManualIn, u=Depends(need("storting"))):
    if not is_root(u) and body.petugas_id != u["id"]:
        raise HTTPException(403, "Hanya untuk data Anda sendiri")
    try:
        date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(400, "Format tanggal tidak valid")
    if body.tunai < 0 or body.tf < 0:
        raise HTTPException(400, "Nominal tidak boleh negatif")
    if not await one("users", {"id": body.petugas_id, "ws": u["ws"]}):
        raise HTTPException(404, "Petugas tidak ditemukan")
    key = {"ws": u["ws"], "petugas_id": body.petugas_id, "date": body.date}
    await db.storting_manual.update_one(key, {"$set": {**key, "tunai": round(body.tunai), "tf": round(body.tf),
                                                       "input_by": u["name"], "ts": now().isoformat()}}, upsert=True)
    return {"ok": True}


@api.get("/dashboard")
async def dashboard(u=Depends(need("dasbor"))):
    ws = u["ws"]
    root = is_root(u)
    led = await find("ledger", {"ws": ws, "type": {"$ne": "modal"}, **ledger_scope(u)}, proj={"type": 1, "direction": 1, "amount": 1, "bunga_part": 1})
    s = lambda t: sum(x["amount"] for x in led if x["type"] == t)
    modal = 0
    cur = await find("ledger", {"ws": ws, **CUR, **ledger_scope(u)}, proj={"type": 1, "direction": 1, "amount": 1})
    kas = sum(x["amount"] if x["direction"] == "in" else -x["amount"] for x in cur)
    loans = await find("loans", {"ws": ws, **scope_q(u)}, proj={"kind": 1, "status": 1, "sisa": 1, "pokok": 1, "cair": 1})
    act = [x for x in loans if x["status"] == "aktif"]
    nas = await find("nasabah", {"ws": ws, **scope_q(u)}, proj={"savings": 1})
    bunga = sum(x.get("bunga_part", 0) for x in led if x["type"] in ("angsuran", "pelunasan_cepat", "pelunasan_topup"))
    adm, denda = s("adm"), s("denda")
    masuk = sum(x["amount"] for x in cur if x["direction"] == "in")
    keluar = sum(x["amount"] for x in cur if x["direction"] == "out")
    return {"modal_awal": modal, "saldo_kas": kas, "sisa_piutang": sum(x["sisa"] for x in act), "biaya_adm": adm,
            "tabungan": sum(n.get("savings", 0) for n in nas), "tabungan_setor": s("tabungan_setor"),
            "tabungan_tarik": s("penarikan_tabungan"),
            "cashbond_petugas_modal": sum(x["amount"] for x in cur if x["type"] == "cashbond_petugas"), "cashbond_saldo": kas,
            "bunga": bunga if root else 0, "denda": denda if root else 0, "profit": adm + bunga + denda if root else 0,
            "can_profit": root, "arus_masuk": masuk, "arus_keluar": keluar,
            "pinjaman_aktif": len(act), "total_nasabah": len(nas), "scope": "all" if root else "own",
            "staff": await staff_balances(ws, None if root else u["id"]), "wilayah": await wilayah_breakdown(u)}


@api.get("/owner")
async def owner(u=Depends(need("owner"))):
    nas = await nasabah_summary(u["ws"], await find("nasabah", {"ws": u["ws"], **scope_q(u)}, [("created_at", 1)]))
    c = lambda st: sum(1 for n in nas if n["status"] == st)
    return {"aktif": c("aktif"), "lunas": c("lunas"), "macet": c("macet"), "nonaktif": c("nonaktif"), "baru": c("baru"),
            "cashbond": sum(1 for n in nas if n["has_cashbond"]), "topup": sum(1 for n in nas if n["has_topup"]),
            "pelunasan_cepat": sum(1 for n in nas if n["has_pelunasan_cepat"]), "nasabah_baru": sum(1 for n in nas if n["is_new"]),
            "total": len(nas), "nasabah": nas, "updated_at": now().isoformat()}


# ---------- settings ----------
@api.get("/settings")
async def read_settings(u=Depends(current_user)):
    return await get_settings(u["ws"])


@api.put("/settings")
async def write_settings(body: SettingsIn, u=Depends(need("pengaturan"))):
    root_only(u)
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    for m in ("def_adm_mode", "def_tab_mode"):
        if m in upd and upd[m] not in ("persen", "nominal"):
            raise HTTPException(400, "Mode biaya tidak valid")
    if upd.get("def_bunga_pct", 0) > 100:
        raise HTTPException(400, "Bunga standar maksimal 100%")
    for v in ("def_adm_value", "def_tab_value", "def_bunga_pct"):
        if v in upd and upd[v] < 0:
            raise HTTPException(400, "Nilai default tidak boleh negatif")
    if "kode_pos" in upd and not re.fullmatch(r"\d{0,10}", upd["kode_pos"]):
        raise HTTPException(400, "Kode pos hanya boleh berisi angka")
    if "holidays" in upd:
        try:
            upd["holidays"] = sorted({date.fromisoformat(x).isoformat() for x in upd["holidays"]})
        except ValueError:
            raise HTTPException(400, "Format tanggal libur tidak valid")
    if upd.get("logo") and len(upd["logo"]) > 1_500_000:
        raise HTTPException(400, "Ukuran logo terlalu besar (maks 1 MB)")
    await get_settings(u["ws"])
    await db.settings.update_one({"ws": u["ws"]}, {"$set": upd})
    await get_settings(u["ws"])
    return await get_settings(u["ws"])


@api.post("/settings/reset")
async def reset_all(body: ConfirmIn, u=Depends(need("pengaturan"))):
    root_only(u)
    if body.confirm != "RESET":
        raise HTTPException(400, "Ketik RESET untuk konfirmasi")
    for c in DATA_COLS:
        await db[c].delete_many({"ws": u["ws"]})
    await db.login_history.delete_many({"ws": u["ws"]})
    await db.settings.update_one({"ws": u["ws"]}, {"$set": DEFAULT_SETTINGS})
    await get_settings(u["ws"])
    return {"ok": True}


class ResetUserIn(BaseModel):
    user_id: str
    confirm: str


@api.post("/settings/reset-user")
async def reset_user(body: ResetUserIn, u=Depends(need("pengaturan"))):
    if body.confirm != "HAPUS":
        raise HTTPException(400, "Ketik HAPUS untuk konfirmasi")
    if not is_root(u) and body.user_id != u["id"]:
        raise HTTPException(403, "Anda hanya dapat menghapus data milik Anda sendiri")
    t = await one("users", {"id": body.user_id, "ws": u["ws"]})
    if not t:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    ws = u["ws"]
    nas = [x["id"] for x in await find("nasabah", {"ws": ws, "petugas_id": t["id"]}, proj={"id": 1})]
    loans = [x["id"] for x in await find("loans", {"ws": ws, "$or": [{"petugas_id": t["id"]}, {"nasabah_id": {"$in": nas}}]}, proj={"id": 1})]
    q = {"ws": ws, "$or": [{"petugas_id": t["id"]}, {"nasabah_id": {"$in": nas}}, {"loan_id": {"$in": loans}}]}
    pays = [x["id"] for x in await find("payments", {"ws": ws, "loan_id": {"$in": loans}}, proj={"id": 1})]
    await db.ledger.delete_many({"ws": ws, "ref": {"$in": loans + pays}})
    out = {}
    for c in DATA_COLS:
        out[c] = (await db[c].delete_many(q)).deleted_count
    await db.login_history.delete_many({"ws": ws, "user_id": t["id"]})
    return {"ok": True, "user": t["name"], "deleted": out}


# ---------- workspaces (salinan proyek) ----------
@api.get("/workspaces")
async def list_ws(u=Depends(main_root)):
    rows = await find("workspaces", {"parent_ws": u["ws"]}, [("created_at", 1)])
    for w in rows:
        w["users"] = await db.users.count_documents({"ws": w["id"]})
        w["nasabah"] = await db.nasabah.count_documents({"ws": w["id"]})
        w["loans"] = await db.loans.count_documents({"ws": w["id"]})
    return rows


@api.post("/workspaces")
async def create_ws(body: WorkspaceIn, u=Depends(main_root)):
    root_only(u)
    code = body.access_code.strip()
    if len(code) < 4:
        raise HTTPException(400, "Kode akses minimal 4 karakter")
    if await one("workspaces", {"access_code": code}):
        raise HTTPException(400, "Kode akses sudah dipakai salinan lain")
    if len(body.admin_password) < 6:
        raise HTTPException(400, "Sandi admin minimal 6 karakter")
    wid = "ws_" + nid()
    t = now()
    w = {"id": wid, "name": body.name, "access_code": code, "parent_ws": u["ws"], "created_by": u["name"],
         "created_at": t.isoformat(), "copy_data": body.copy_data}
    await db.workspaces.insert_one(dict(w))
    src_settings = await get_settings(u["ws"])
    await db.settings.insert_one({**{k: v for k, v in src_settings.items() if k != "ws"}, "ws": wid,
                                  "nama_koperasi": src_settings["nama_koperasi"] if body.copy_data else body.name})
    await get_settings(wid)
    if body.copy_data:
        for c in DATA_COLS + ["users"]:
            docs = await find(c, {"ws": u["ws"]})
            if docs:
                await db[c].insert_many([{**d, "ws": wid} for d in docs])
    email = body.admin_email.strip().lower()
    ex = await one("users", {"ws": wid, "email": email})
    if ex:
        await db.users.update_one({"ws": wid, "id": ex["id"]}, {"$set": {
            "role": "admin_utama", "password_hash": hash_pw(body.admin_password), "active": True}})
    else:
        if await db.users.count_documents({"ws": wid}) >= MAX_USERS:
            await db.users.delete_one({"ws": wid, "role": {"$ne": "admin_utama"}})
        await db.users.insert_one({"id": nid(), "ws": wid, "name": body.admin_name, "email": email,
                                   "password_hash": hash_pw(body.admin_password), "role": "admin_utama", "wilayah": "",
                                   "menus": MENUS, "active": True, "created_at": t.isoformat()})
    return w


@api.put("/workspaces/{wid}")
async def update_ws(wid: str, body: CodeIn, u=Depends(current_user)):
    root_only(u)
    w = await one("workspaces", {"id": wid})
    if not w or (w["parent_ws"] != u["ws"] and w["id"] != u["ws"]):
        raise HTTPException(404, "Salinan tidak ditemukan")
    code = body.access_code.strip()
    if len(code) < 4:
        raise HTTPException(400, "Kode akses minimal 4 karakter")
    if await one("workspaces", {"access_code": code, "id": {"$ne": wid}}):
        raise HTTPException(400, "Kode akses sudah dipakai salinan lain")
    await db.workspaces.update_one({"id": wid}, {"$set": {"access_code": code, **({"name": body.name} if body.name else {})}})
    return {"ok": True}


@api.delete("/workspaces/{wid}")
async def delete_ws(wid: str, u=Depends(main_root)):
    root_only(u)
    w = await one("workspaces", {"id": wid, "parent_ws": u["ws"]})
    if not w:
        raise HTTPException(404, "Salinan tidak ditemukan")
    for c in DATA_COLS + ["users", "settings", "login_history"]:
        await db[c].delete_many({"ws": wid})
    HOLIDAYS.pop(wid, None)
    await db.workspaces.delete_one({"id": wid})
    return {"ok": True}


@api.get("/")
async def root():
    return {"app": "koperasi", "ok": True}


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=False, allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
                   allow_methods=["*"], allow_headers=["*"])
logging.basicConfig(level=logging.INFO)


@app.on_event("startup")
async def startup():
    await db.users.create_index([("ws", 1), ("email", 1)], unique=True)
    await db.ledger.create_index([("ws", 1), ("ts", 1)])
    await db.loans.create_index([("ws", 1), ("id", 1)])
    await db.login_attempts.create_index("identifier")
    await db.ledger.update_many({"type": "cashbond_petugas", "direction": "info"}, {"$set": {"direction": "in"}})
    email = os.environ["ADMIN_EMAIL"].lower()
    if not await one("users", {"ws": MAIN, "email": email}):
        await db.users.insert_one({"id": nid(), "ws": MAIN, "name": os.environ.get("ADMIN_NAME", "Admin Utama"), "email": email,
                                   "password_hash": hash_pw(os.environ["ADMIN_PASSWORD"]), "role": "admin_utama",
                                   "wilayah": "", "menus": MENUS, "active": True, "created_at": now().isoformat()})
    await get_settings(MAIN)
    async for s in db.settings.find({}, {"ws": 1, "holidays": 1}):
        HOLIDAYS[s["ws"]] = set(s.get("holidays") or [])
    try:
        await asyncio.to_thread(init_storage)
    except Exception as e:
        logging.error(f"Storage init failed: {e}")


@app.on_event("shutdown")
async def shutdown():
    client.close()
