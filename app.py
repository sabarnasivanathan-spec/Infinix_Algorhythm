import streamlit as st
import sqlite3
import hashlib
import hmac
import os
import re
import json
import shutil
import secrets
import datetime
import time
import html
import pandas as pd

try:  # optional: loads API keys from a .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ------------------------------------------------------------------ CONFIG
PORTAL_NAME = "ScholarBridge"
DB = os.getenv("SCHOLAR_DB", "scholarship.db")
UPLOAD_DIR = os.getenv("SCHOLAR_UPLOADS", "uploads")
# DEMO_MODE=1 (default): sample scholarships, demo admin login hint and on-screen reset codes.
# For real use set DEMO_MODE=0, ADMIN_EMAIL, ADMIN_PASSWORD and the SMTP_* values in .env
DEMO_MODE = os.getenv("DEMO_MODE", "1") == "1"
os.makedirs(UPLOAD_DIR, exist_ok=True)

CATS = ["General", "OBC", "SC", "ST", "EWS"]
COURSES = ["Any", "B.Tech", "B.E", "B.Sc", "B.Com", "M.Tech", "M.Sc", "MBA", "Other"]
PROFILE_COURSES = [c for c in COURSES if c != "Any"]
# programme length (years) per course: drives the "Year" options everywhere
COURSE_YEARS = {"B.Tech": 4, "B.E": 4, "B.Sc": 3, "B.Com": 3, "M.Tech": 2, "M.Sc": 2, "MBA": 2, "Other": 4}
SETUP_STEPS = ["Personal & Academic", "Documents", "Bank Details"]
EDU_LEVELS = ["Undergraduate", "Postgraduate", "Diploma", "Other"]
GENDERS = ["Male", "Female", "Other"]
DISABILITY = ["None", "Locomotor", "Visual", "Hearing", "Intellectual", "Other"]
SCH_TYPES = ["Merit", "Need-based", "Merit-cum-Means", "Category-based", "Research", "Other"]
VERIF = ["Verified", "Pending Verification", "Unverified"]
GENDER_RULES = ["Any", "Male", "Female", "Other"]
DISABILITY_RULES = ["Any", "Persons with disability only"]
STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
          "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
          "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
          "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
          "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
          "Puducherry"]
WITHDRAWABLE = ("Submitted", "Under Review", "Documents Required")
REAPPLY = ("Rejected", "Withdrawn")
EMAIL_KINDS = ("application", "status", "document", "decision", "announcement")
FILE_TYPES = ["pdf", "png", "jpg", "jpeg"]
MAX_FILE_MB = 5
STATUSES = ["Draft", "Submitted", "Under Review", "Documents Required", "Approved", "Rejected", "Withdrawn"]
STATUS_ICON = {"Draft": "⚪ Draft", "Submitted": "🔵 Submitted", "Under Review": "🟣 Under Review",
               "Documents Required": "🟠 Documents Required", "Approved": "🟢 Approved",
               "Rejected": "🔴 Rejected", "Withdrawn": "⚫ Withdrawn", "Pending": "🟡 Pending"}
ELIG_ICON = {"Eligible": "🟢 Eligible", "Potentially Eligible": "🟡 Potentially Eligible",
             "Ineligible": "🔴 Ineligible"}

DOCS = {  # doc type -> (icon, kind of detail we ask for)
    "Aadhaar Card": ("🪪", "aadhaar"),
    "Income Certificate": ("💰", "income"),
    "Community Certificate": ("📜", "category"),
    "Birth Certificate": ("🎂", "dob"),
    "Marksheet": ("📝", "cgpa"),
    "Bonafide Certificate": ("🏫", "text"),
    "Domicile Certificate": ("🏠", "text"),
    "Other Document": ("📁", "text"),
}
DOC_LABEL = {"Aadhaar Card": "Identity Proof (Aadhaar Card)"}
EXPIRY_DOCS = {"Income Certificate", "Community Certificate", "Domicile Certificate", "Bonafide Certificate"}
REQ_DOC_OPTIONS = [d for d in DOCS if d != "Other Document"]
CORE_DOCS = ["Aadhaar Card", "Income Certificate", "Community Certificate", "Marksheet"]
DOC_BADGE = {"Missing": "⚪ Missing", "Verification Pending": "🟡 Uploaded · Verification Pending",
             "Verified": "🟢 Uploaded · Verified", "Expired": "🔴 Expired",
             "Rejected": "🔴 Rejected - please upload again"}
DOC_KEYWORDS = {
    "Income Certificate": ["income certificate", "annual income", "family income"],
    "Community Certificate": ["community certificate", "caste certificate", "community"],
    "Birth Certificate": ["birth certificate", "date of birth", "born on"],
    "Aadhaar Card": ["aadhaar", "unique identification", "uidai"],
    "Marksheet": ["marksheet", "statement of marks", "grade card", "cgpa", "semester"],
    "Bonafide Certificate": ["bonafide", "bona fide"],
    "Domicile Certificate": ["domicile", "resident of", "nativity"],
}

ALL = "General,OBC,SC,ST,EWS"
SAMPLES = [  # name, provider, amount, min_cgpa, max_income, categories, course, deadline, required docs
    ("Merit Excellence Scholarship", "State Education Dept", 50000, 8.5, 800000, ALL, "Any", "2027-03-31", "Income Certificate,Aadhaar Card"),
    ("Low Income Support Grant", "Tamil Nadu Govt", 30000, 6.0, 250000, ALL, "Any", "2027-02-28", "Income Certificate,Aadhaar Card"),
    ("SC/ST Post-Matric Scholarship", "Ministry of Social Justice", 40000, 5.5, 450000, "SC,ST", "Any", "2027-03-15", "Income Certificate,Community Certificate"),
    ("OBC Higher Education Aid", "Backward Classes Welfare", 35000, 6.5, 300000, "OBC", "Any", "2027-03-10", "Income Certificate,Community Certificate"),
    ("Engineering Talent Scholarship", "Tech Foundation", 60000, 8.0, 600000, ALL, "B.Tech", "2027-01-31", "Aadhaar Card,Birth Certificate"),
    ("EWS Merit-cum-Means", "Central Govt", 25000, 7.0, 400000, "EWS", "Any", "2027-04-05", "Income Certificate,Community Certificate"),
    ("Tech Innovators Scholarship", "Innovation Trust", 45000, 7.5, 500000, ALL, "B.Tech", "2027-02-20", "Aadhaar Card"),
    ("Commerce Achiever Award", "Business Council", 20000, 7.0, 500000, ALL, "B.Com", "2027-03-01", "Income Certificate"),
    ("Need-Based Tuition Waiver", "College Trust", 15000, 5.0, 200000, ALL, "Any", "2027-05-01", "Income Certificate,Birth Certificate"),
    ("Science Research Fellowship", "Science Board", 55000, 8.2, 700000, ALL, "B.Sc", "2027-04-15", "Aadhaar Card"),
]
# DEMO DATA ONLY: type, education level, official link, verification label, bank details needed.
# Replace these with real, verified scholarships (and real links) from the Admin portal.
EXTRAS = {
    "Merit Excellence Scholarship": ("Merit", "Any", "", "Pending Verification", 1),
    "Low Income Support Grant": ("Need-based", "Any", "", "Pending Verification", 1),
    "SC/ST Post-Matric Scholarship": ("Category-based", "Any", "https://scholarships.gov.in", "Verified", 1),
    "OBC Higher Education Aid": ("Category-based", "Any", "https://scholarships.gov.in", "Verified", 0),
    "Engineering Talent Scholarship": ("Merit", "Undergraduate", "", "Pending Verification", 0),
    "EWS Merit-cum-Means": ("Merit-cum-Means", "Any", "https://scholarships.gov.in", "Verified", 0),
    "Tech Innovators Scholarship": ("Merit", "Undergraduate", "", "Unverified", 0),
    "Commerce Achiever Award": ("Merit", "Any", "", "Pending Verification", 0),
    "Need-Based Tuition Waiver": ("Need-based", "Any", "", "Verified", 0),
    "Science Research Fellowship": ("Research", "Any", "", "Unverified", 0),
}
SCH_FIELDS = ["name", "provider", "sch_type", "amount", "min_cgpa", "max_income", "categories", "course",
              "edu_level", "deadline", "required_docs", "link", "verification", "needs_bank", "description"]

# ------------------------------------------------------------------ STYLE
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Merriweather:wght@700&family=Source+Sans+3:wght@400;600;700&display=swap');
html, body, [class*="css"] {font-family:'Source Sans 3','Segoe UI',sans-serif;}
#MainMenu, footer, .stDeployButton {visibility:hidden; display:none;}
.block-container {padding-top:3.2rem; max-width:1150px;}
.topbar {background:#0b2545; color:#fff; padding:8px 20px; border-radius:10px 10px 0 0; font-size:.85rem; letter-spacing:.5px;}
.hero {background:linear-gradient(135deg,#0b2545,#13315c 60%,#1d4e89); color:#fff; padding:26px 34px;
       border-radius:0 0 14px 14px; border-bottom:4px solid #c9a227; margin-bottom:22px;}
.hero h1 {font-family:'Merriweather',Georgia,serif; color:#fff !important; margin:0; font-size:1.8rem;}
.hero p {margin:6px 0 0; color:#dbe4f0 !important;}
.role-card {background:#fff; border:1px solid #e3e8ef; border-top:4px solid #c9a227; border-radius:12px;
            padding:24px; text-align:center; box-shadow:0 2px 10px rgba(11,37,69,.08); margin-bottom:10px; min-height:210px;}
.role-card h3 {color:#0b2545 !important; font-family:'Merriweather',Georgia,serif;}
.role-card p {color:#4a5568 !important;}
.chip {display:inline-block; padding:3px 10px; margin:2px 4px 2px 0; border-radius:14px; font-size:.78rem;
       background:#eef2f9; color:#0b2545; border:1px solid #d5deee;}
.chip.ok {background:#e6f6ec; color:#17653a; border-color:#bfe6cc;}
.chip.no {background:#fdecec; color:#a12626; border-color:#f3c4c4;}
.chip.warn {background:#fff6e0; color:#8a5a00; border-color:#f0dcaa;}
.amount {text-align:right; font-size:1.5rem; font-weight:700; color:#0b2545; font-family:'Merriweather',Georgia,serif;}
.notif {border-left:4px solid #d5deee; background:#fff; color:#0b2545; padding:8px 14px; border-radius:8px; margin-bottom:4px;}
.notif.unread {border-left-color:#c9a227; background:#fff9e6;}
.notif small {color:#6b7280;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#0b2545,#13315c);}
[data-testid="stSidebar"] * {color:#fff !important;}
[data-testid="stSidebar"] .stButton > button {background:#c9a227; border:none; font-weight:600;}
[data-testid="stSidebar"] .stButton > button * {color:#0b2545 !important;}
[data-testid="stMetric"] {background:#fff; border:1px solid #e3e8ef; border-left:4px solid #c9a227; padding:12px 16px; border-radius:10px;}
[data-testid="stMetric"] * {color:#0b2545 !important;}
.stButton > button[kind="primary"] {background:#0b2545; border:1px solid #c9a227; color:#fff;}
.stButton > button[kind="primary"]:hover {background:#c9a227; color:#0b2545; border-color:#0b2545;}

/* consistent headings, controls and tables in both portals */
.block-container h3 {font-size:1.2rem; margin:1.1rem 0 .5rem;}
.block-container h5 {font-size:1rem; margin:1.3rem 0 .5rem; padding-bottom:4px; border-bottom:2px solid #eef2f9;}
[data-testid="stMetric"] {min-height:92px;}
[data-testid="stTabs"] button[role="tab"] {font-weight:600;}
[data-testid="stDataFrame"] {border:1px solid #e3e8ef; border-radius:10px; overflow:hidden;}
.stButton > button, .stDownloadButton > button {border-radius:8px; font-weight:600;}

/* sidebar: brand + clickable name/avatar card that opens the profile */
[data-testid="stSidebar"] .sb-brand {font-family:'Merriweather',Georgia,serif; font-size:1.1rem; text-align:center; margin:2px 0 14px;}
.st-key-profile_card {position:relative; border-radius:12px; margin-bottom:10px; transition:background .15s;}
.st-key-profile_card:hover {background:rgba(255,255,255,.10);}
.st-key-profile_card [data-testid="stElementContainer"]:has(button) {position:absolute; inset:0; z-index:2; margin:0; width:100% !important; height:100% !important;}
.st-key-profile_card .stButton, .st-key-profile_card .stButton > button {width:100%; height:100%;}
.st-key-profile_card .stButton > button {opacity:0; cursor:pointer;}
[data-testid="stSidebar"] .pcard {text-align:center; padding:10px 6px 12px;}
[data-testid="stSidebar"] .avatar {width:66px; height:66px; border-radius:50%; margin:0 auto 8px; background:#c9a227; color:#0b2545 !important;
    display:flex; align-items:center; justify-content:center; font-size:1.5rem; font-weight:700; border:3px solid rgba(255,255,255,.35);}
[data-testid="stSidebar"] .pname {font-size:1.05rem; font-weight:700; line-height:1.25; word-break:break-word;}
[data-testid="stSidebar"] .prole {font-size:.78rem; opacity:.8;}

/* profile set-up stepper */
.stepper {display:flex; align-items:center; gap:10px; margin:4px 0 14px;}
.stepper .step {display:flex; align-items:center; gap:8px; font-weight:600; color:#6b7280; white-space:nowrap;}
.stepper .dot {width:32px; height:32px; border-radius:50%; border:2px solid #d5deee; background:#fff; color:#6b7280;
    display:inline-flex; align-items:center; justify-content:center; font-weight:700;}
.stepper .step.active {color:#0b2545;}
.stepper .step.active .dot {background:#0b2545; border-color:#c9a227; color:#fff;}
.stepper .step.done .dot {background:#17653a; border-color:#17653a; color:#fff;}
.stepper .bar {flex:1; height:2px; background:#d5deee; min-width:16px;}

@media (max-width: 768px) {
  .block-container {padding:1rem .8rem;}
  .hero {padding:18px;} .hero h1 {font-size:1.35rem;}
  .topbar {font-size:.75rem; padding:8px 14px;}
  .amount {text-align:left; font-size:1.25rem;}
  .stepper .step .lbl {display:none;} .stepper .step.active .lbl {display:inline;}
}
</style>"""


def esc(x):
    return html.escape("" if x is None else str(x))


def hero(title, sub="", bell=None):
    b = f'<span style="float:right">🔔 {bell} unread</span>' if bell is not None else ""
    st.markdown(f'<div class="topbar">🏛️ {esc(PORTAL_NAME.upper())} &nbsp;|&nbsp; OFFICE OF STUDENT WELFARE{b}</div>'
                f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(sub)}</p></div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ small helpers
def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def today():
    return datetime.date.today()


def parse_date(x):
    try:
        return datetime.date.fromisoformat(str(x)[:10])
    except (ValueError, TypeError):
        return None


def days_left(dl):
    d = parse_date(dl)
    return (d - today()).days if d else None


def idx(options, value, default=0):
    return options.index(value) if value in options else default


def year_options(course):
    """Years of study offered for a course, e.g. B.Tech -> [1, 2, 3, 4], MBA -> [1, 2]."""
    return list(range(1, COURSE_YEARS.get(course, 4) + 1))


def initials(name):
    return "".join(w[0] for w in (name or "").split()[:2]).upper() or "?"


def valid_email(e):
    return bool(re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", e or ""))


def valid_phone(p):
    return bool(re.fullmatch(r"[6-9]\d{9}", p or ""))


def pw_problem(pw):
    if len(pw) < 8:
        return "Password must be at least 8 characters"
    if not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        return "Password must contain both letters and numbers"
    return None


def required_list(s):
    return [d for d in (s.get("required_docs") or "").split(",") if d]


# ------------------------------------------------------------------ DB
def conn():
    c = sqlite3.connect(DB, timeout=30)  # wait instead of failing when another session is writing
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        c.execute("PRAGMA journal_mode=WAL")  # readers do not block the writer
    except sqlite3.DatabaseError:
        pass
    return c


def run(sql, params=(), fetch=None):
    c = conn()
    cur = c.execute(sql, params)
    if fetch == "all":
        res = [dict(r) for r in cur.fetchall()]
    elif fetch == "one":
        r = cur.fetchone()
        res = dict(r) if r else None
    else:
        c.commit()
        res = cur.lastrowid
    c.close()
    return res


# ------------------------------------------------------------------ security
def hash_pw(p, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(salt), 120_000).hex()
    return f"pbkdf2${salt}${h}"


def verify_pw(p, stored):
    stored = stored or ""
    if stored.startswith("pbkdf2$"):
        salt = stored.split("$")[1]
        return hmac.compare_digest(hash_pw(p, salt), stored)
    return hmac.compare_digest(hashlib.sha256(p.encode()).hexdigest(), stored)  # legacy hashes


SECRET_FILE = ".app_secret"


def app_secret():
    """Server-side secret (env APP_SECRET_KEY, or an auto-generated key file). Never stored in the database."""
    env = os.getenv("APP_SECRET_KEY")
    if env:
        return hashlib.sha256(env.encode()).digest()
    if not os.path.exists(SECRET_FILE):
        try:
            fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
    with open(SECRET_FILE, "rb") as fh:
        return fh.read()


def _subkeys():
    root = app_secret()
    return (hmac.new(root, b"enc-key", hashlib.sha256).digest(), hmac.new(root, b"mac-key", hashlib.sha256).digest())


def _keystream(key, nonce, n):
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(key, b"ctr" + nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def enc_secret(plain):
    """Encrypt-then-MAC (HMAC-SHA256 counter keystream) so sensitive values are not readable in the database file."""
    ek, mk = _subkeys()
    nonce, data = secrets.token_bytes(16), str(plain).encode()
    ct = bytes(a ^ b for a, b in zip(data, _keystream(ek, nonce, len(data))))
    tag = hmac.new(mk, nonce + ct, hashlib.sha256).digest()
    return f"enc1${nonce.hex()}${ct.hex()}${tag.hex()}"


def dec_secret(token):
    token = token or ""
    if not token.startswith("enc1$"):
        return token  # value stored before encryption was added
    try:
        _, n, c, t = token.split("$")
        nonce, ct, tag = bytes.fromhex(n), bytes.fromhex(c), bytes.fromhex(t)
        ek, mk = _subkeys()
        if not hmac.compare_digest(hmac.new(mk, nonce + ct, hashlib.sha256).digest(), tag):
            return ""
        return bytes(a ^ b for a, b in zip(ct, _keystream(ek, nonce, len(ct)))).decode()
    except Exception:
        return ""


def create_user(name, email, pw, role="student"):
    return run("INSERT INTO users(name,email,password_hash,role,created_on) VALUES(?,?,?,?,?)",
               (name.strip(), email.strip().lower(), hash_pw(pw), role, now()))


LOGIN_MAX_FAILS = 5
LOGIN_LOCK_SECONDS = 300


def login_locked(key):
    """Seconds left on a lock for this account (kept in the database, so a new browser session does not reset it)."""
    r = run("SELECT locked_until FROM login_attempts WHERE email=?", (key,), "one")
    return max(0, int(r["locked_until"] - time.time())) if r else 0


def login_failed(key):
    r = run("SELECT fails FROM login_attempts WHERE email=?", (key,), "one")
    fails = (r["fails"] if r else 0) + 1
    locked = time.time() + LOGIN_LOCK_SECONDS if fails >= LOGIN_MAX_FAILS else 0
    run("INSERT OR REPLACE INTO login_attempts(email,fails,locked_until) VALUES(?,?,?)",
        (key, 0 if locked else fails, locked))


def login_ok(key):
    run("DELETE FROM login_attempts WHERE email=?", (key,))


def require(role):
    u = st.session_state.get("user")
    if not u or u["role"] != role:
        st.error("You do not have access to this page.")
        st.stop()


def add_col(c, table, col, ddl):
    cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})")]
    if col in cols:
        return False
    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    return True


MIGRATIONS = [
    ("users", "created_on", "TEXT"), ("users", "active", "INTEGER DEFAULT 1"),
    ("profiles", "phone", "TEXT"), ("profiles", "dob", "TEXT"), ("profiles", "address", "TEXT"),
    ("profiles", "institution", "TEXT"), ("profiles", "edu_level", "TEXT"), ("profiles", "domicile", "TEXT"),
    ("profiles", "disability", "TEXT"), ("profiles", "updated_on", "TEXT"),
    ("applications", "reference_no", "TEXT"), ("applications", "form_data", "TEXT"),
    ("applications", "snapshot", "TEXT"), ("applications", "submitted_on", "TEXT"),
    ("applications", "updated_on", "TEXT"), ("applications", "decision_reason", "TEXT"),
    ("documents", "expiry_date", "TEXT"), ("documents", "status", "TEXT DEFAULT 'Verification Pending'"),
    ("documents", "verify_remarks", "TEXT"), ("documents", "verified_on", "TEXT"),
]
SCH_MIGRATIONS = [
    ("sch_type", "TEXT DEFAULT 'Merit'"), ("edu_level", "TEXT DEFAULT 'Any'"), ("link", "TEXT DEFAULT ''"),
    ("verification", "TEXT DEFAULT 'Pending Verification'"), ("active", "INTEGER DEFAULT 1"),
    ("needs_bank", "INTEGER DEFAULT 0"), ("description", "TEXT DEFAULT ''"),
]
# extra eligibility rules (kept separate so adding them never re-seeds the demo scholarships)
RESTRICT_MIGRATIONS = [("gender_req", "TEXT DEFAULT 'Any'"), ("disability_req", "TEXT DEFAULT 'Any'"),
                       ("states", "TEXT DEFAULT ''")]


def init_db():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT UNIQUE,
        password_hash TEXT, role TEXT DEFAULT 'student');
    CREATE TABLE IF NOT EXISTS profiles(user_id INTEGER PRIMARY KEY, cgpa REAL, income INTEGER, category TEXT,
        course TEXT, year INTEGER, gender TEXT);
    CREATE TABLE IF NOT EXISTS scholarships(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, provider TEXT,
        amount INTEGER, min_cgpa REAL, max_income INTEGER, categories TEXT, course TEXT, deadline TEXT);
    CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        scholarship_id INTEGER, status TEXT DEFAULT 'Pending', remarks TEXT, document_path TEXT,
        applied_on TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS documents(user_id INTEGER, doc_type TEXT, file_path TEXT, detail TEXT,
        uploaded_on TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id, doc_type));
    CREATE TABLE IF NOT EXISTS bank_details(user_id INTEGER PRIMARY KEY, bank_name TEXT, holder TEXT,
        account_no TEXT, ifsc TEXT, updated_on TEXT);
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT,
        message TEXT, kind TEXT, is_read INTEGER DEFAULT 0, created_on TEXT, ref_key TEXT,
        UNIQUE(user_id, ref_key));
    CREATE TABLE IF NOT EXISTS notif_prefs(user_id INTEGER PRIMARY KEY, matches INTEGER DEFAULT 1,
        deadlines INTEGER DEFAULT 1, applications INTEGER DEFAULT 1, announcements INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS app_history(id INTEGER PRIMARY KEY AUTOINCREMENT, app_id INTEGER, status TEXT,
        remarks TEXT, actor TEXT, at TEXT);
    CREATE TABLE IF NOT EXISTS activity_log(id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT, action TEXT,
        detail TEXT, at TEXT);
    CREATE TABLE IF NOT EXISTS password_resets(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, code_hash TEXT,
        expires_at REAL, attempts INTEGER DEFAULT 0, used INTEGER DEFAULT 0, created_at REAL);
    """)
    for t, col, ddl in MIGRATIONS:
        add_col(c, t, col, ddl)
    add_col(c, "profiles", "setup_step", "INTEGER DEFAULT 1")  # guided profile set-up progress (1-3)
    if add_col(c, "profiles", "setup_done", "INTEGER DEFAULT 0"):  # students who already have a CGPA are set up
        c.execute("UPDATE profiles SET setup_done=1 WHERE COALESCE(cgpa,0)>0")
    for uid_, acc_ in c.execute("SELECT user_id, account_no FROM bank_details").fetchall():  # encrypt older plain values
        if acc_ and not str(acc_).startswith("enc1$"):
            c.execute("UPDATE bank_details SET account_no=? WHERE user_id=?", (enc_secret(acc_), uid_))
    if add_col(c, "scholarships", "required_docs", "TEXT DEFAULT ''"):  # older databases
        c.execute("UPDATE scholarships SET required_docs='Income Certificate,Aadhaar Card'")
    new_cols = False
    for col, ddl in SCH_MIGRATIONS:
        new_cols = add_col(c, "scholarships", col, ddl) or new_cols
    for col, ddl in RESTRICT_MIGRATIONS:
        add_col(c, "scholarships", col, ddl)
    c.execute("CREATE TABLE IF NOT EXISTS login_attempts(email TEXT PRIMARY KEY, fails INTEGER DEFAULT 0, "
              "locked_until REAL DEFAULT 0)")
    c.execute("UPDATE users SET created_on=datetime('now') WHERE created_on IS NULL")
    c.execute("UPDATE applications SET status='Submitted' WHERE status='Pending'")  # legacy status
    c.execute("UPDATE applications SET reference_no='SB-'||printf('%05d', id) "
              "WHERE reference_no IS NULL AND status!='Draft'")
    c.execute("INSERT INTO app_history(app_id,status,remarks,actor,at) "
              "SELECT id,status,remarks,'System',applied_on FROM applications "
              "WHERE id NOT IN (SELECT app_id FROM app_history)")
    if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        a_email = (os.getenv("ADMIN_EMAIL") or "admin@demo.com").strip().lower()
        a_pw = os.getenv("ADMIN_PASSWORD")
        if not a_pw:
            if DEMO_MODE:
                a_pw = "admin123"
            else:  # never ship a known password: generate one and tell the operator once
                a_pw = secrets.token_urlsafe(9) + "a1"
                with open(".first_admin_password.txt", "w") as fh:
                    fh.write(f"{a_email}\n{a_pw}\nDelete this file after the first login.\n")
                print(f"[ScholarBridge] First admin: {a_email} / {a_pw}  (also saved in .first_admin_password.txt)")
        c.execute("INSERT INTO users(name,email,password_hash,role,created_on) VALUES(?,?,?,?,?)",
                  ("Admin", a_email, hash_pw(a_pw), "admin", now()))
    if DEMO_MODE and c.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0] == 0:
        c.executemany("INSERT INTO scholarships(name,provider,amount,min_cgpa,max_income,categories,course,"
                      "deadline,required_docs) VALUES(?,?,?,?,?,?,?,?,?)", SAMPLES)
    if new_cols:  # first run after upgrade: fill the new columns for the demo scholarships
        for name, (typ, lvl, link, ver, bank) in EXTRAS.items():
            c.execute("UPDATE scholarships SET sch_type=?, edu_level=?, link=?, verification=?, needs_bank=? "
                      "WHERE name=?", (typ, lvl, link, ver, bank, name))
    c.commit()
    c.close()


# ------------------------------------------------------------------ logs + notifications
def log_activity(actor, action, detail=""):
    run("INSERT INTO activity_log(actor,action,detail,at) VALUES(?,?,?,?)", (actor, action, detail, now()))


KIND_PREF = {"match": "matches", "deadline": "deadlines", "announcement": "announcements"}
KIND_ICON = {"match": "🎯", "deadline": "⏰", "application": "📨", "status": "🔄", "document": "📎",
             "decision": "🏁", "announcement": "📢"}


def notify(uid, title, msg, kind="application", ref=None):
    """Create one notification. `ref` de-duplicates automatic notifications."""
    pref = KIND_PREF.get(kind, "applications")
    pr = run("SELECT * FROM notif_prefs WHERE user_id=?", (uid,), "one")
    if pr and not pr[pref]:
        return
    run("INSERT OR IGNORE INTO notifications(user_id,title,message,kind,created_on,ref_key) VALUES(?,?,?,?,?,?)",
        (uid, title, msg, kind, now(), ref))
    if ref is None and kind in EMAIL_KINDS and smtp_configured():  # also e-mail the important ones (best effort)
        u = run("SELECT email FROM users WHERE id=?", (uid,), "one")
        if u:
            send_email(u["email"], f"{PORTAL_NAME}: {title}", msg)


def unread_count(uid):
    return run("SELECT COUNT(*) AS n FROM notifications WHERE user_id=? AND is_read=0", (uid,), "one")["n"]


# ------------------------------------------------------------------ Eligibility (deterministic rules)
def active_schols():
    return run("SELECT * FROM scholarships WHERE active=1 ORDER BY id", fetch="all")


def doc_state(d):
    if not d:
        return "Missing"
    e = parse_date(d.get("expiry_date"))
    if e and e < today():
        return "Expired"
    return d.get("status") or "Verification Pending"


def doc_ok(d):
    return doc_state(d) in ("Verification Pending", "Verified")


def evaluate(p, s, docs=None):
    """Compare a profile with one scholarship. Returns status + met / unmet / missing lists."""
    p = p or {}
    met, unmet, missing = [], [], []
    cg = float(p.get("cgpa") or 0)
    if cg <= 0:
        missing.append("Your CGPA is not in your profile yet")
    elif cg < s["min_cgpa"]:
        unmet.append(f"CGPA {cg} is below the required {s['min_cgpa']}")
    else:
        met.append(f"CGPA {cg} meets the minimum {s['min_cgpa']}")
    inc = p.get("income")
    if inc is None:
        missing.append("Family income is not in your profile yet")
    elif inc > s["max_income"]:
        unmet.append(f"Family income ₹{inc:,} is above the limit ₹{s['max_income']:,}")
    else:
        met.append(f"Family income ₹{inc:,} is within the limit ₹{s['max_income']:,}")
    cat = p.get("category") or "General"
    allowed = s["categories"].split(",")
    if cat not in allowed:
        unmet.append(f"Category {cat} is not eligible (open to: {s['categories'].replace(',', ', ')})")
    else:
        met.append(f"Category {cat} is eligible")
    if s["course"] != "Any":
        if not p.get("course"):
            missing.append("Your course is not in your profile yet")
        elif s["course"] != p["course"]:
            unmet.append(f"Only for {s['course']} students (you are in {p['course']})")
        else:
            met.append(f"Course {p['course']} matches")
    lvl = s.get("edu_level") or "Any"
    if lvl != "Any":
        if not p.get("edu_level"):
            missing.append("Your education level is not in your profile yet")
        elif p["edu_level"] != lvl:
            unmet.append(f"Only for {lvl} students (you are {p['edu_level']})")
        else:
            met.append(f"Education level {lvl} matches")
    g_req = s.get("gender_req") or "Any"
    if g_req != "Any":
        if not p.get("gender"):
            missing.append("Your gender is not in your profile yet")
        elif p["gender"] != g_req:
            unmet.append(f"Only open to {g_req} students")
        else:
            met.append(f"Gender {g_req} matches")
    if (s.get("disability_req") or "Any") != "Any":
        dis = p.get("disability")
        if not dis:
            missing.append("Your disability status is not in your profile yet")
        elif dis == "None":
            unmet.append("Only for students with a disability")
        else:
            met.append(f"Disability status ({dis}) matches")
    states = [x for x in (s.get("states") or "").split(",") if x]
    if states:
        if not p.get("domicile"):
            missing.append("Your state of domicile is not in your profile yet")
        elif p["domicile"] not in states:
            unmet.append(f"Only for residents of: {', '.join(states)} (you: {p['domicile']})")
        else:
            met.append(f"State {p['domicile']} is eligible")
    dl = days_left(s["deadline"])
    if dl is not None and dl < 0:
        unmet.append("Application deadline has passed")
    elif dl is not None:
        met.append(f"Deadline {s['deadline']} ({dl} days left)")
    if docs is not None:
        for name in required_list(s):
            stt = doc_state(docs.get(name))
            if stt == "Missing":
                missing.append(f"Document needed: {name}")
            elif stt == "Rejected":
                missing.append(f"Document rejected, upload again: {name}")
            elif stt == "Expired":
                missing.append(f"Document expired: {name}")
            else:
                met.append(f"Document ready: {name} ({stt})")
    status = "Ineligible" if unmet else ("Potentially Eligible" if missing else "Eligible")
    return {"status": status, "met": met, "unmet": unmet, "missing": missing}


def check_eligibility(p, s):  # kept for compatibility: (meets all hard criteria?, reasons it does not)
    r = evaluate(p, s)
    return len(r["unmet"]) == 0, r["unmet"]


# ------------------------------------------------------------------ Profile / documents / bank
def get_profile(uid):
    return run("SELECT * FROM profiles WHERE user_id=?", (uid,), "one")


def save_profile(uid, **f):
    if not get_profile(uid):
        run("INSERT INTO profiles(user_id,cgpa,income,category,course,year,gender) VALUES(?,?,?,?,?,?,?)",
            (uid, 0.0, 0, "General", "B.Tech", 1, "Male"))
    if f:
        f["updated_on"] = now()
        run(f"UPDATE profiles SET {','.join(k + '=?' for k in f)} WHERE user_id=?", (*f.values(), uid))


def get_setup(uid):
    """(current guided-setup step 1-3, setup finished?)"""
    p = get_profile(uid)
    if not p:
        return 1, False
    return max(1, min(3, int(p.get("setup_step") or 1))), bool(p.get("setup_done"))


def set_setup(uid, **kw):
    save_profile(uid)  # makes sure the profile row exists
    run(f"UPDATE profiles SET {','.join(k + '=?' for k in kw)} WHERE user_id=?", (*kw.values(), uid))


PROFILE_REQUIRED = [("phone", "Phone number"), ("dob", "Date of birth"), ("address", "Address"),
                    ("institution", "Institution"), ("course", "Course"), ("edu_level", "Education level"),
                    ("year", "Year"), ("cgpa", "CGPA"), ("income", "Family income"),
                    ("category", "Community")]


def field_filled(p, key):
    if key == "income":
        return p.get("income") is not None and bool(p.get("updated_on"))
    if key == "cgpa":
        return float(p.get("cgpa") or 0) > 0
    return bool(p.get(key))


def profile_completion(uid):
    p = get_profile(uid) or {}
    docs = get_docs(uid)
    miss = [label for k, label in PROFILE_REQUIRED if not field_filled(p, k)]
    pf = 1 - len(miss) / len(PROFILE_REQUIRED)
    core = sum(1 for d in CORE_DOCS if doc_ok(docs.get(d))) / len(CORE_DOCS)
    return int(round(pf * 70 + core * 30)), miss


def get_docs(uid):
    return {d["doc_type"]: d for d in run("SELECT * FROM documents WHERE user_id=?", (uid,), "all")}


def _safe_name(name):
    return re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(name))


def save_doc(uid, dtype, f, detail="", expiry=None):
    """Store/replace one document. `f` is an uploaded file (or None to only update the details)."""
    old = run("SELECT * FROM documents WHERE user_id=? AND doc_type=?", (uid, dtype), "one")
    if f is None:
        if old:
            run("UPDATE documents SET detail=?, expiry_date=? WHERE user_id=? AND doc_type=?",
                (str(detail), str(expiry) if expiry else None, uid, dtype))
        return
    ext = f.name.rsplit(".", 1)[-1].lower()
    if ext not in FILE_TYPES:
        raise ValueError("Unsupported file type")
    if f.size > MAX_FILE_MB * 1024 * 1024:
        raise ValueError(f"File is larger than {MAX_FILE_MB} MB")
    sigs = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
    if not bytes(f.getbuffer()[:8]).startswith(sigs[ext]):  # the content must match the extension
        raise ValueError("The file content does not match its type. Upload a genuine PDF, PNG or JPG file")
    slug = dtype.lower().replace(" ", "_")
    path = os.path.join(UPLOAD_DIR, f"{uid}_{slug}_{secrets.token_hex(3)}_{_safe_name(f.name)}")
    with open(path, "wb") as out:
        out.write(f.getbuffer())
    if old and old["file_path"] and os.path.exists(old["file_path"]):
        os.remove(old["file_path"])
    run("INSERT OR REPLACE INTO documents(user_id,doc_type,file_path,detail,expiry_date,status,uploaded_on) "
        "VALUES(?,?,?,?,?,'Verification Pending',?)",
        (uid, dtype, path, str(detail), str(expiry) if expiry else None, now()))


def delete_doc(uid, dtype):
    d = run("SELECT * FROM documents WHERE user_id=? AND doc_type=?", (uid, dtype), "one")
    if d and d["file_path"] and os.path.exists(d["file_path"]):
        os.remove(d["file_path"])
    run("DELETE FROM documents WHERE user_id=? AND doc_type=?", (uid, dtype))


def autofill_profile(uid):
    docs = get_docs(uid)
    save_profile(uid)
    changed, upd = [], {}
    d = docs.get("Income Certificate")
    if d and d["detail"] and float(d["detail"]) > 0:
        upd["income"] = int(float(d["detail"]))
        changed.append("family income")
    d = docs.get("Community Certificate")
    if d and d["detail"] in CATS:
        upd["category"] = d["detail"]
        changed.append("category")
    d = docs.get("Marksheet")
    if d and d["detail"] and float(d["detail"]) > 0:
        upd["cgpa"] = float(d["detail"])
        changed.append("CGPA")
    d = docs.get("Birth Certificate")
    if d and parse_date(d["detail"]):
        upd["dob"] = d["detail"]
        changed.append("date of birth")
    d = docs.get("Bonafide Certificate")
    if d and d["detail"]:
        upd["institution"] = d["detail"]
        changed.append("institution")
    if upd:
        save_profile(uid, **upd)
    return changed


def verify_document(uid, dtype, ok, remarks, actor):
    run("UPDATE documents SET status=?, verify_remarks=?, verified_on=? WHERE user_id=? AND doc_type=?",
        ("Verified" if ok else "Rejected", remarks, now(), uid, dtype))
    if ok:
        notify(uid, "Document verified", f"Your {dtype} has been verified.", "document")
    else:
        notify(uid, "Document rejected", f"Your {dtype} was rejected: {remarks}. Please upload it again.", "document")
    log_activity(actor, "Document " + ("verified" if ok else "rejected"), f"{dtype} (student #{uid})")


def get_bank(uid):
    b = run("SELECT * FROM bank_details WHERE user_id=?", (uid,), "one")
    if b:
        b["account_no"] = dec_secret(b["account_no"])  # stored encrypted; only ever displayed masked
    return b


def mask_acc(a):
    a = str(a or "")
    return "X" * max(len(a) - 4, 0) + a[-4:]


def bank_problem(name, holder, acc, ifsc):
    if not (name.strip() and holder.strip()):
        return "Bank name and account holder name are required"
    if not re.fullmatch(r"\d{9,18}", acc or ""):
        return "Account number must be 9 to 18 digits"
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", (ifsc or "").upper()):
        return "IFSC code looks invalid (example: SBIN0001234)"
    return None


def save_bank(uid, name, holder, acc, ifsc):
    run("INSERT OR REPLACE INTO bank_details VALUES(?,?,?,?,?,?)",
        (uid, name.strip(), holder.strip(), enc_secret(acc), ifsc.upper(), now()))


# ------------------------------------------------------------------ automatic notifications
def sync_notifications(uid):
    """Matching-scholarship and deadline notifications (each is created only once)."""
    p = get_profile(uid)
    if not p or float(p.get("cgpa") or 0) <= 0:
        return
    docs = get_docs(uid)
    apps = {a["scholarship_id"]: a["status"] for a in
            run("SELECT scholarship_id, status FROM applications WHERE user_id=?", (uid,), "all")}
    for s in active_schols():
        r = evaluate(p, s, docs)
        if r["status"] == "Ineligible":
            continue
        stt = apps.get(s["id"])
        if stt is None:
            notify(uid, "New matching scholarship",
                   f"{s['name']} (₹{s['amount']:,}) matches your profile: {r['status']}.", "match", f"match:{s['id']}")
        if stt in (None, "Draft", "Documents Required"):
            dl = days_left(s["deadline"])
            if dl is not None and 0 <= dl <= 7:
                notify(uid, "Deadline approaching",
                       f"{s['name']} closes on {s['deadline']} ({dl} days left).", "deadline",
                       f"deadline:{s['id']}:{s['deadline']}")


# ------------------------------------------------------------------ Optional LLM helper (admin AI narrative)
def llm_complete(system, user, max_tokens=700):
    """Returns text from an LLM if an API key is configured, otherwise None."""
    try:
        import requests
        if os.getenv("ANTHROPIC_API_KEY"):
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=30, json={
                "model": os.getenv("AI_MODEL", "claude-sonnet-5-5"), "max_tokens": max_tokens,
                "system": system, "messages": [{"role": "user", "content": user}]},
                headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                         "content-type": "application/json"})
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"]).strip() or None
        if os.getenv("GEMINI_API_KEY"):
            model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": os.environ["GEMINI_API_KEY"]}, timeout=30, json={
                                  "system_instruction": {"parts": [{"text": system}]},
                                  "contents": [{"parts": [{"text": user}]}]})
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip() or None
    except Exception:
        return None
    return None


def llm_available():
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("GEMINI_API_KEY"))


# ------------------------------------------------------------------ navigation callbacks
def open_me():
    """Open the signed-in person's own page: the editable profile (student) or account settings (admin)."""
    st.session_state.show_me = True
    st.session_state.show_notif = False
    st.session_state.apply_for = None
    st.session_state.nav = None


def goto(page):
    st.session_state.apply_for = None
    if page == "Profile":
        open_me()
    elif page == "Notifications":  # opened from the bell / dashboard, not from the menu list
        st.session_state.show_me = False
        st.session_state.show_notif = True
        st.session_state.nav = None
    else:
        st.session_state.show_me = False
        st.session_state.show_notif = False
        st.session_state.nav = page


def start_apply(sid):
    st.session_state.show_me = False
    st.session_state.show_notif = False
    st.session_state.apply_for = sid


def clear_apply():
    st.session_state.apply_for = None
    st.session_state.show_me = False
    st.session_state.show_notif = False


# ------------------------------------------------------------------ Password reset (one-time code, 15 min, 5 tries)
RESET_TTL = 15 * 60
RESET_MAX_TRIES = 5
RESET_COOLDOWN = 60


def _reset_hash(uid, code):
    return hmac.new(app_secret(), f"reset:{uid}:{code}".encode(), hashlib.sha256).hexdigest()


def smtp_configured():
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))


def send_email(to, subject, body):
    """Plain SMTP (env: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM). Returns True on success."""
    try:
        import smtplib
        from email.message import EmailMessage
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = os.environ["SMTP_FROM"], to, subject
        msg.set_content(body)
        host, port = os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587"))
        srv = smtplib.SMTP_SSL(host, port, timeout=20) if port == 465 else smtplib.SMTP(host, port, timeout=20)
        with srv:
            if port != 465:
                srv.starttls()
            if os.getenv("SMTP_USER"):
                srv.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            srv.send_message(msg)
        return True
    except Exception:
        return False


def start_password_reset(email, role):
    """Create a one-time reset code. Returns (state, demo_code): state is 'none' (no such account), 'wait'
    (asked again too soon) or 'sent'. demo_code is only returned when e-mail (SMTP) is not configured."""
    u = run("SELECT id,name,email FROM users WHERE email=? AND role=? AND active=1", (email.strip().lower(), role), "one")
    if not u:
        return "none", None
    last = run("SELECT created_at FROM password_resets WHERE user_id=? ORDER BY id DESC LIMIT 1", (u["id"],), "one")
    if last and time.time() - last["created_at"] < RESET_COOLDOWN:
        return "wait", None
    code = f"{secrets.randbelow(10 ** 6):06d}"
    run("UPDATE password_resets SET used=1 WHERE user_id=?", (u["id"],))  # older codes stop working
    run("INSERT INTO password_resets(user_id,code_hash,expires_at,created_at) VALUES(?,?,?,?)",
        (u["id"], _reset_hash(u["id"], code), time.time() + RESET_TTL, time.time()))
    if smtp_configured():
        ok = send_email(u["email"], f"{PORTAL_NAME} password reset code",
                        f"Hello {u['name']},\n\nYour {PORTAL_NAME} password reset code is {code}.\n"
                        f"It is valid for {RESET_TTL // 60} minutes and can be used once.\n\n"
                        "If you did not ask for this, you can ignore this email: your password has not changed.\n")
        if not ok:
            log_activity("System", "Password reset e-mail failed", u["email"])
        return "sent", None
    return "sent", (code if DEMO_MODE else None)


def finish_password_reset(email, role, code, new_pw):
    """Returns None on success, otherwise an error message (deliberately vague)."""
    bad = "Invalid or expired code. Please request a new one."
    u = run("SELECT id,name FROM users WHERE email=? AND role=? AND active=1", (email.strip().lower(), role), "one")
    if not u:
        return bad
    r = run("SELECT * FROM password_resets WHERE user_id=? AND used=0 ORDER BY id DESC LIMIT 1", (u["id"],), "one")
    if not r or r["expires_at"] < time.time() or r["attempts"] >= RESET_MAX_TRIES:
        return bad
    if not hmac.compare_digest(r["code_hash"], _reset_hash(u["id"], code)):
        run("UPDATE password_resets SET attempts=attempts+1 WHERE id=?", (r["id"],))
        return bad
    run("UPDATE users SET password_hash=? WHERE id=?", (hash_pw(new_pw), u["id"]))
    run("UPDATE password_resets SET used=1 WHERE user_id=?", (u["id"],))
    log_activity(u["name"], "Password reset", email.strip().lower())
    return None


# ------------------------------------------------------------------ Landing + auth
def landing():
    hero(PORTAL_NAME, "Discover scholarships you qualify for, apply online and track every application in one place.")
    st.subheader("Select your portal")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="role-card"><div style="font-size:2.6rem">🎓</div><h3>Student Portal</h3>'
                    '<p>Create your profile, check eligibility, get recommendations, apply online '
                    'and track your applications.</p></div>', unsafe_allow_html=True)
        if st.button("Continue as Student", key="p_s", type="primary", width="stretch"):
            st.session_state.portal = "student"
            st.rerun()
    with c2:
        st.markdown('<div class="role-card"><div style="font-size:2.6rem">🛡️</div><h3>Administrator Portal</h3>'
                    '<p>Manage scholarship schemes, review applications, verify documents '
                    'and decide. Admin accounts are created by an existing administrator.</p></div>',
                    unsafe_allow_html=True)
        if st.button("Continue as Administrator", key="p_a", type="primary", width="stretch"):
            st.session_state.portal = "admin"
            st.rerun()
    if DEMO_MODE:
        st.caption("Demo admin: admin@demo.com / admin123  (set DEMO_MODE=0 and ADMIN_* in .env before real use)")


def open_forgot(role):
    st.session_state.forgot = role
    st.session_state.reset_stage = 1
    for k in ("reset_email", "reset_demo_code"):
        st.session_state.pop(k, None)


def close_forgot():
    for k in ("forgot", "reset_stage", "reset_email", "reset_demo_code"):
        st.session_state.pop(k, None)


def login_form(role):
    email = st.text_input("Email", key=f"le_{role}")
    pw = st.text_input("Password", type="password", key=f"lp_{role}")
    c1, c2 = st.columns([1, 1])
    if c1.button("Login", key=f"lb_{role}", type="primary"):
        if not valid_email(email.strip()) or not pw:
            st.warning("Please enter a valid email and your password")
            return
        lk = f"{role}:{email.strip().lower()}"
        wait = login_locked(lk)
        if wait > 0:
            st.error(f"Too many failed attempts. Try again in {wait // 60 + 1} minute(s).")
            return
        u = run("SELECT * FROM users WHERE email=? AND role=? AND active=1", (email.strip().lower(), role), "one")
        if u and verify_pw(pw, u["password_hash"]):
            if not u["password_hash"].startswith("pbkdf2$"):  # upgrade old unsalted hash
                run("UPDATE users SET password_hash=? WHERE id=?", (hash_pw(pw), u["id"]))
            login_ok(lk)
            st.session_state.user = {k: u[k] for k in ("id", "name", "email", "role")}
            st.session_state.nav = "Dashboard"  # students with an unfinished profile are taken to set-up by main()
            st.session_state.show_me = False
            st.session_state.apply_for = None
            if role == "admin":
                log_activity(u["name"], "Admin login")
            st.rerun()
        else:
            login_failed(lk)
            st.error("Invalid credentials, or this account does not belong to this portal.")
    c2.button("Forgot password?", key=f"fp_{role}", type="tertiary", on_click=open_forgot, args=(role,))


def forgot_password_page(role):
    st.subheader("🔑 Reset your password")
    stage = st.session_state.get("reset_stage", 1)
    if stage == 1:
        st.caption(f"Enter the email address of your account. We will send a 6-digit reset code, valid for "
                   f"{RESET_TTL // 60} minutes.")
        email = st.text_input("Registered email", key="fp_email")
        if st.button("Send reset code", type="primary", key="fp_send"):
            if not valid_email(email.strip()):
                st.warning("Please enter a valid email address")
            else:
                _, demo = start_password_reset(email, role)
                st.session_state.reset_email = email.strip().lower()
                st.session_state.reset_demo_code = demo
                st.session_state.reset_stage = 2
                st.rerun()
    elif stage == 2:
        email = st.session_state.get("reset_email", "")
        st.success(f"If **{email}** is registered, a reset code has been sent. It is valid for {RESET_TTL // 60} minutes "
                   "and can be used once.")
        demo = st.session_state.get("reset_demo_code")
        if not demo and not smtp_configured():
            st.warning("E-mail is not configured on this server, so no code could be delivered. "
                       "Please contact the administrator.")
        if demo:
            st.warning(f"Demo mode: e-mail (SMTP) is not configured, so your code is shown here: **{demo}**. "
                       "Set the SMTP_* values in .env to send it by e-mail instead.")
        code = st.text_input("6-digit reset code", max_chars=6, key="fp_code")
        c1, c2 = st.columns(2)
        new = c1.text_input("New password", type="password", key="fp_new", help="At least 8 characters with letters and numbers")
        new2 = c2.text_input("Confirm new password", type="password", key="fp_new2")
        b1, b2 = st.columns(2)
        if b1.button("Reset password", type="primary", key="fp_reset"):
            if not re.fullmatch(r"\d{6}", code.strip()):
                st.warning("Enter the 6-digit code")
            elif pw_problem(new):
                st.warning(pw_problem(new))
            elif new != new2:
                st.warning("Passwords do not match")
            else:
                err = finish_password_reset(email, role, code.strip(), new)
                if err:
                    st.error(err)
                else:
                    login_ok(f"{role}:{email}")
                    st.session_state.reset_stage = 3
                    st.rerun()
        if b2.button("Resend code", key="fp_resend"):
            state, demo = start_password_reset(email, role)
            if state == "wait":
                st.info(f"A code was just sent. Please wait {RESET_COOLDOWN} seconds before asking for another.")
            else:
                st.session_state.reset_demo_code = demo
                st.rerun()
    else:
        st.success("Your password has been updated. You can now log in with the new password.")
    st.button("← Back to login", key="fp_back", on_click=close_forgot)


def auth_page(role):
    label = "Student" if role == "student" else "Administrator"
    hero(f"{label} Portal", "Sign in to continue." if role == "admin" else "Sign in to continue, or create a new account.")
    if st.session_state.get("forgot") == role:
        forgot_password_page(role)
        return
    if st.button("← Change portal"):
        st.session_state.portal = None
        st.rerun()
    if role == "admin":
        st.subheader("🔑 Administrator Login")
        login_form("admin")
        st.info("Administrator accounts cannot be created here. An existing administrator adds new admins "
                "from **Admin Accounts** after logging in.")
        return
    t1, t2 = st.tabs(["🔑 Student Login", "📝 Student Registration"])
    with t1:
        login_form("student")
    with t2:
        name = st.text_input("Full name", key="rn_student")
        email = st.text_input("Email", key="re_student")
        c1, c2 = st.columns(2)
        pw = c1.text_input("Password", type="password", key="rp_student", help="At least 8 characters with letters and numbers")
        pw2 = c2.text_input("Confirm password", type="password", key="rc_student")
        st.caption("After registering you will be guided through a short 3-step profile set-up.")
        if st.button("Create account", key="rb_student", type="primary"):
            if not (name.strip() and email.strip() and pw):
                st.warning("Please fill all required fields")
            elif len(name.strip()) < 2:
                st.warning("Please enter your full name")
            elif not valid_email(email.strip()):
                st.warning("Please enter a valid email address")
            elif pw_problem(pw):
                st.warning(pw_problem(pw))
            elif pw != pw2:
                st.warning("Passwords do not match")
            else:
                try:
                    uid = create_user(name, email, pw, "student")  # public registration is always a student
                except sqlite3.IntegrityError:
                    st.error("This email is already registered")
                else:
                    save_profile(uid)  # start the guided profile set-up at step 1
                    st.session_state.user = {"id": uid, "name": name.strip(), "email": email.strip().lower(),
                                             "role": "student"}
                    st.session_state.nav = "Dashboard"
                    st.session_state.show_me = False
                    st.session_state.apply_for = None
                    st.rerun()


def account_page(title=True):
    user = st.session_state.user
    if title:
        st.subheader("🔐 Change password")
    old = st.text_input("Current password", type="password", key="cp_old")
    new = st.text_input("New password", type="password", key="cp_new")
    new2 = st.text_input("Confirm new password", type="password", key="cp_new2")
    if st.button("Update password", type="primary"):
        row = run("SELECT password_hash FROM users WHERE id=?", (user["id"],), "one")
        if not verify_pw(old, row["password_hash"]):
            st.error("Current password is incorrect")
        elif pw_problem(new):
            st.warning(pw_problem(new))
        elif new != new2:
            st.warning("New passwords do not match")
        else:
            run("UPDATE users SET password_hash=? WHERE id=?", (hash_pw(new), user["id"]))
            log_activity(user["name"], "Password changed")
            st.success("Password updated")


# ------------------------------------------------------------------ Student: profile, bank, documents
def detail_input(kind, old, key):
    if kind == "income":
        return st.number_input("Annual income as per certificate (₹)", 0, 10000000,
                               int(float(old)) if old else 0, 10000, key=key)
    if kind == "category":
        return st.selectbox("Community as per certificate", CATS, index=idx(CATS, old), key=key)
    if kind == "dob":
        return str(st.date_input("Date of birth", parse_date(old) or datetime.date(2005, 1, 1),
                                 min_value=datetime.date(1985, 1, 1), max_value=today(), key=key))
    if kind == "cgpa":
        return st.number_input("CGPA as per marksheet", 0.0, 10.0, float(old) if old else 0.0, 0.1, key=key)
    if kind == "aadhaar":
        raw = st.text_input("Last 4 digits of Aadhaar (never enter the full number)", old or "", max_chars=4, key=key)
        return raw if raw.isdigit() and len(raw) == 4 else ""
    return st.text_input("Details, e.g. institution / state (optional)", old or "", max_chars=100, key=key)


def documents_section(uid):
    st.caption("Uploading is optional. Documents saved here are reused in every application. "
               f"Allowed: PDF, PNG, JPG (max {MAX_FILE_MB} MB).")
    docs = get_docs(uid)
    cols = st.columns(2)
    for i, (dtype, (icon, kind)) in enumerate(DOCS.items()):
        d = docs.get(dtype)
        state = doc_state(d)
        with cols[i % 2].container(border=True):
            st.markdown(f"**{icon} {DOC_LABEL.get(dtype, dtype)}**  \n{DOC_BADGE[state]}")
            if d:
                st.caption(f"{os.path.basename(d['file_path'])} · uploaded {str(d['uploaded_on'])[:10]}"
                           + (f" · valid until {d['expiry_date']}" if d.get("expiry_date") else ""))
                if state == "Rejected" and d.get("verify_remarks"):
                    st.error(f"Admin remarks: {d['verify_remarks']}")
                if os.path.exists(d["file_path"]):
                    with open(d["file_path"], "rb") as fh:
                        data = fh.read()
                    c1, c2 = st.columns(2)
                    c1.download_button("👁 View / download", data, file_name=os.path.basename(d["file_path"]),
                                       key=f"vw_{dtype}")
                    if c2.button("🗑 Delete", key=f"rm_{dtype}"):
                        delete_doc(uid, dtype)
                        st.rerun()
                    if d["file_path"].lower().endswith((".png", ".jpg", ".jpeg")):
                        st.image(data, width=220)
            ver = st.session_state.get(f"upv_{dtype}", 0)
            with st.expander("Replace file" if d else "Upload"):
                f = st.file_uploader("File", type=FILE_TYPES, key=f"up_{dtype}_{ver}")
                detail = detail_input(kind, d["detail"] if d else "", f"dt_{dtype}")
                expiry = None
                if dtype in EXPIRY_DOCS:
                    expiry = st.date_input("Valid until (optional)", parse_date(d.get("expiry_date")) if d else None,
                                           key=f"ex_{dtype}")
                if st.button("Save", key=f"sv_{dtype}", type="primary"):
                    if f is None and not d:
                        st.warning("Please choose a file first")
                    else:
                        try:
                            save_doc(uid, dtype, f, detail, expiry)
                            st.session_state[f"upv_{dtype}"] = ver + 1
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))
    if docs and st.button("✨ Auto-fill profile from my documents"):
        ch = autofill_profile(uid)
        st.success(f"Updated: {', '.join(ch)}" if ch else "No details found in your documents to auto-fill.")
        sync_notifications(uid)


def bank_section(uid, wizard=False):
    st.caption("Optional. You can skip this and add or edit it later from your profile. It is only needed for scholarships "
               "that pay by bank transfer. Your account number is stored encrypted and is never shown in full again.")
    b = get_bank(uid)
    draft = st.session_state.get("bank_draft") or {}
    if b:
        st.success(f"Saved: {b['bank_name']} · {b['holder']} · {mask_acc(b['account_no'])} · {b['ifsc']}")
    c1, c2 = st.columns(2)
    name = c1.text_input("Bank name", draft.get("name") or (b["bank_name"] if b else ""), key="bk_name")
    holder = c2.text_input("Account holder name", draft.get("holder") or (b["holder"] if b else ""), key="bk_holder")
    acc = c1.text_input("Account number" + (" (leave empty to keep the saved one)" if b else ""),
                        draft.get("acc", ""), type="password", key="bk_acc")
    ifsc = c2.text_input("IFSC code", draft.get("ifsc") or (b["ifsc"] if b else ""), max_chars=11, key="bk_ifsc").upper()

    def check():
        acc_final = acc.strip() or (b["account_no"] if b else "")
        return acc_final, bank_problem(name, holder, acc_final, ifsc)

    if wizard:
        a1, a2, a3 = st.columns(3)
        if a1.button("← Back", key="bk_back"):
            st.session_state.bank_draft = {"name": name, "holder": holder, "acc": acc, "ifsc": ifsc}  # keep what was typed
            set_setup(uid, setup_step=2)
            st.rerun()
        if a2.button("Skip for Now", key="bk_skip"):
            finish_setup(uid)
        if a3.button("Save & Finish", type="primary", key="bk_fin"):
            if not (name.strip() or holder.strip() or acc.strip() or ifsc.strip()) and not b:
                st.info("Nothing entered yet. Fill in the details, or use **Skip for Now** to add them later.")
            else:
                acc_final, err = check()
                if err:
                    st.warning(err)
                else:
                    save_bank(uid, name, holder, acc_final, ifsc)
                    finish_setup(uid)
    else:
        a1, a2 = st.columns(2)
        if a1.button("Save bank details", type="primary", key="bk_save"):
            acc_final, err = check()
            if err:
                st.warning(err)
            else:
                save_bank(uid, name, holder, acc_final, ifsc)
                st.session_state.pop("bank_draft", None)
                st.success("Bank details saved")
                st.rerun()
        if b and a2.button("Remove bank details", key="bk_del"):
            run("DELETE FROM bank_details WHERE user_id=?", (uid,))
            st.rerun()


def personal_form(uid, user, pre):
    """Personal + academic + family fields, shared by the set-up wizard (step 1) and the profile page.
    Returns (values, error list). Nothing is saved here."""
    p = get_profile(uid) or {}
    saved = bool(p.get("updated_on")) or float(p.get("cgpa") or 0) > 0  # a bare default row is not real data
    g = (lambda k: p.get(k)) if saved else (lambda k: None)
    pick = lambda opts, val: opts.index(val) if val in opts else None
    st.caption("Fields marked * are mandatory.")
    st.markdown("##### 👤 Personal details")
    c1, c2 = st.columns(2)
    name = c1.text_input("Full name *", user["name"], key=f"{pre}_name").strip()
    c2.text_input("Email (cannot be changed)", user["email"], disabled=True, key=f"{pre}_email")
    phone = c1.text_input("Phone number * (10 digits)", g("phone") or "", max_chars=10, key=f"{pre}_phone").strip()
    dob = c2.date_input("Date of birth *", parse_date(g("dob")), min_value=datetime.date(1985, 1, 1),
                        max_value=today(), key=f"{pre}_dob")
    gender = c1.selectbox("Gender *", GENDERS, index=pick(GENDERS, g("gender")), placeholder="Select gender",
                          key=f"{pre}_gender")
    address = st.text_area("Address *", g("address") or "", key=f"{pre}_address", height=90).strip()

    st.markdown("##### 🎓 Academic details")
    c1, c2 = st.columns(2)
    institution = c1.text_input("Institution *", g("institution") or "", key=f"{pre}_inst").strip()
    course = c2.selectbox("Course *", PROFILE_COURSES, index=pick(PROFILE_COURSES, g("course")),
                          placeholder="Select course", key=f"{pre}_course")
    edu_level = c1.selectbox("Education level *", EDU_LEVELS, index=pick(EDU_LEVELS, g("edu_level")),
                             placeholder="Select level", key=f"{pre}_level")
    yopts = year_options(course) if course else []  # the years offered follow the selected course
    cur = int(g("year") or 0)
    year = c2.selectbox("Year of study *", yopts, index=yopts.index(cur) if cur in yopts else None,
                        placeholder="Select year" if course else "Select a course first", disabled=not course,
                        format_func=lambda y: f"Year {y}", key=f"{pre}_year_{course}",
                        help=f"{course} is a {len(yopts)}-year programme" if course else None)
    cgpa = c1.number_input("CGPA (out of 10) *", 0.0, 10.0, float(g("cgpa") or 0.0), 0.1, key=f"{pre}_cgpa")

    st.markdown("##### 👪 Family income & social details")
    c1, c2 = st.columns(2)
    income = c1.number_input("Annual family income (₹) *", 0, 10000000, int(g("income") or 0), 10000, key=f"{pre}_income")
    category = c2.selectbox("Community *", CATS, index=pick(CATS, g("category")), placeholder="Select community",
                            key=f"{pre}_cat")
    disability = c1.selectbox("Disability status", DISABILITY, index=idx(DISABILITY, g("disability")), key=f"{pre}_dis")
    domicile = c2.selectbox("State of domicile (optional)", STATES, index=pick(STATES, g("domicile")),
                            placeholder="Select state", key=f"{pre}_dom")

    v = {"name": name, "phone": phone, "dob": str(dob) if dob else "", "gender": gender, "address": address,
         "institution": institution, "course": course, "edu_level": edu_level, "year": year, "cgpa": cgpa,
         "income": income, "category": category, "disability": disability, "domicile": domicile}
    errs = []
    if len(name) < 2:
        errs.append("Full name is required")
    if not valid_phone(phone):
        errs.append("Enter a valid 10-digit mobile number")
    if not v["dob"]:
        errs.append("Date of birth is required")
    if not gender:
        errs.append("Select your gender")
    if not address:
        errs.append("Address is required")
    if not institution:
        errs.append("Institution is required")
    if not course:
        errs.append("Select your course")
    if not edu_level:
        errs.append("Select your education level")
    if course and not year:
        errs.append("Select your year of study")
    if cgpa <= 0:
        errs.append("CGPA must be greater than 0")
    if not category:
        errs.append("Select your community")
    return v, errs


def save_personal(uid, v):
    save_profile(uid, phone=v["phone"], dob=v["dob"], gender=v["gender"], address=v["address"],
                 institution=v["institution"], course=v["course"], edu_level=v["edu_level"], year=v["year"],
                 cgpa=v["cgpa"], income=v["income"], category=v["category"], disability=v["disability"],
                 domicile=v.get("domicile"))
    run("UPDATE users SET name=? WHERE id=?", (v["name"], uid))
    st.session_state.user["name"] = v["name"]


def stepper(current):
    parts = []
    for i, label in enumerate(SETUP_STEPS, 1):
        cls = "done" if i < current else ("active" if i == current else "")
        parts.append(f'<div class="step {cls}"><span class="dot">{"✓" if i < current else i}</span>'
                     f'<span class="lbl">{esc(label)}</span></div>')
    st.markdown('<div class="stepper">' + '<div class="bar"></div>'.join(parts) + "</div>", unsafe_allow_html=True)
    st.progress(current / len(SETUP_STEPS), text=f"Step {current} of {len(SETUP_STEPS)} · {SETUP_STEPS[current - 1]}")


def finish_setup(uid):
    set_setup(uid, setup_done=1, setup_step=3)
    st.session_state.pop("bank_draft", None)
    sync_notifications(uid)
    st.session_state.synced_for = uid
    st.session_state.nav = "Dashboard"
    st.session_state.show_me = False
    st.session_state.welcome = True
    st.rerun()


def profile_wizard():
    """Guided 3-step profile creation. Progress is stored in the database, so an unfinished set-up resumes at the
    same step on the next login."""
    user = st.session_state.user
    uid = user["id"]
    step, _ = get_setup(uid)
    stepper(step)
    if step == 1:
        v, errs = personal_form(uid, user, "wz")
        if st.button("Next →", type="primary", key="wz_next1"):
            if errs:
                for e in errs:
                    st.error(e)
            else:
                save_personal(uid, v)
                set_setup(uid, setup_step=2)
                st.rerun()
    elif step == 2:
        documents_section(uid)
        st.markdown("---")
        b1, b2, _ = st.columns([1, 1, 3])
        if b1.button("← Back", key="wz_back2"):
            set_setup(uid, setup_step=1)
            st.rerun()
        if b2.button("Next →" if get_docs(uid) else "Skip for now →", type="primary", key="wz_next2"):
            set_setup(uid, setup_step=3)
            st.rerun()
    else:
        bank_section(uid, wizard=True)


def profile_page():
    """Editable profile, opened by clicking the name/avatar in the sidebar."""
    uid = st.session_state.user["id"]
    user = st.session_state.user
    pct, miss = profile_completion(uid)
    st.progress(pct / 100, text=f"Profile completeness: {pct}%")
    if miss:
        st.caption("Still to add: " + ", ".join(miss))
    t1, t2, t3, t4 = st.tabs(["👤 Personal & Academic", "📎 Documents", "🏦 Bank Details (optional)", "🔐 Change Password"])
    with t1:
        v, errs = personal_form(uid, user, "pf")
        if st.button("Save profile", type="primary", key="pf_save"):
            if errs:
                for e in errs:
                    st.error(e)
            else:
                save_personal(uid, v)
                sync_notifications(uid)
                st.success("Profile saved. Eligibility results are recalculated: open Recommended Scholarships.")
    with t2:
        documents_section(uid)
    with t3:
        bank_section(uid)
    with t4:
        account_page(title=False)


# ------------------------------------------------------------------ Student: scholarships
def chips(items, have=None):
    if have is None:
        return "".join(f'<span class="chip">{esc(i)}</span>' for i in items)
    return "".join(f'<span class="chip {"ok" if i in have else "no"}">{"✅" if i in have else "❌"} {esc(i)}</span>'
                   for i in items)


def restriction_chips(s):
    out = []
    if (s.get("gender_req") or "Any") != "Any":
        out.append(f"Gender: {s['gender_req']}")
    if (s.get("disability_req") or "Any") != "Any":
        out.append("Persons with disability")
    sts = [x for x in (s.get("states") or "").split(",") if x]
    if sts:
        out.append("States: " + ", ".join(sts[:3]) + ("…" if len(sts) > 3 else ""))
    return out


def label_chip(s):
    dl = days_left(s["deadline"])
    if dl is not None and dl < 0:
        return '<span class="chip no">Expired</span>'
    v = s.get("verification") or "Pending Verification"
    cls = {"Verified": "ok", "Pending Verification": "warn"}.get(v, "no")
    return f'<span class="chip {cls}">{"✔ " if v == "Verified" else ""}{esc(v)}</span>'


def elig_chip(status):
    cls = {"Eligible": "ok", "Potentially Eligible": "warn", "Ineligible": "no"}[status]
    return f'<span class="chip {cls}">{ELIG_ICON[status]}</span>'


def my_apps(uid):
    return {a["scholarship_id"]: a for a in run("SELECT * FROM applications WHERE user_id=?", (uid,), "all")}


def scholarship_card(s, r, docs, app, prefix):
    req = required_list(s)
    ready = {d for d in req if doc_ok(docs.get(d))}
    dl = days_left(s["deadline"])
    with st.container(border=True):
        a, b = st.columns([3, 1])
        a.markdown(f"### {s['name']}")
        a.caption(f"{s['provider']}  •  {s['sch_type']}  •  Deadline {s['deadline']} "
                  f"({'expired' if dl is not None and dl < 0 else f'{dl} days left'})")
        b.markdown(f'<div class="amount">₹{s["amount"]:,}</div>', unsafe_allow_html=True)
        st.markdown(label_chip(s) + elig_chip(r["status"]) + chips(
            [f"CGPA ≥ {s['min_cgpa']}", f"Income ≤ ₹{s['max_income']:,}", f"Course: {s['course']}",
             f"Level: {s['edu_level']}"] + restriction_chips(s) + s["categories"].split(",")),
            unsafe_allow_html=True)
        if req:
            st.markdown("**Documents:** " + chips(req, ready), unsafe_allow_html=True)
        if s.get("description"):
            st.caption(s["description"])
        with st.expander("Why this result?"):
            for t in r["met"]:
                st.write(f"✅ {t}")
            for t in r["missing"]:
                st.write(f"⚠️ {t}")
            for t in r["unmet"]:
                st.write(f"❌ {t}")
        c1, c2 = st.columns([1, 1])
        if s.get("link"):
            c2.link_button("🔗 Official application link", s["link"])
        if app and app["status"] not in ("Draft", "Documents Required") + REAPPLY:
            c1.success(f"Applied · {STATUS_ICON.get(app['status'], app['status'])} · Ref {app['reference_no']}")
        elif r["status"] == "Ineligible":
            c1.caption("You do not meet the criteria. See the reasons above.")
        else:
            lbl = ("Continue draft" if app and app["status"] == "Draft" else
                   "Apply again" if app and app["status"] in REAPPLY else
                   "Make corrections & resubmit" if app else "Apply now")
            c1.button(lbl, key=f"{prefix}_ap{s['id']}", type="primary", on_click=start_apply, args=(s["id"],))


def database_page():
    uid = st.session_state.user["id"]
    p = get_profile(uid) or {}
    docs = get_docs(uid)
    apps = my_apps(uid)
    st.caption("Browse every open scholarship. Your eligibility is calculated from your saved profile.")
    c1, c2, c3 = st.columns(3)
    q = c1.text_input("Search name or provider", key="db_q")
    course = c2.selectbox("Course", COURSES, key="db_course")
    level = c3.selectbox("Education level", ["Any"] + EDU_LEVELS, key="db_level")
    c1, c2, c3, c4 = st.columns(4)
    income = c1.number_input("My family income (₹) - show schemes I can claim", 0, 10000000, 0, 50000, key="db_inc",
                             help="0 = do not filter by income")
    min_amt = c2.number_input("Minimum amount (₹)", 0, 1000000, 0, 5000, key="db_amt")
    dl = c3.selectbox("Deadline", ["Any", "Within 30 days", "Within 60 days", "Within 90 days"], key="db_dl")
    typ = c4.selectbox("Type", ["Any"] + SCH_TYPES, key="db_type")
    show_exp = st.checkbox("Include expired scholarships", key="db_exp")
    rows = []
    for s in active_schols():
        left = days_left(s["deadline"])
        if q and q.lower() not in (s["name"] + " " + s["provider"]).lower():
            continue
        if course != "Any" and s["course"] not in ("Any", course):
            continue
        if level != "Any" and s["edu_level"] not in ("Any", level):
            continue
        if income and income > s["max_income"]:
            continue
        if s["amount"] < min_amt or (typ != "Any" and s["sch_type"] != typ):
            continue
        if left is not None and left < 0 and not show_exp:
            continue
        if dl != "Any" and (left is None or left > int(dl.split()[1])):
            continue
        rows.append(s)
    if (p.get("cgpa") or 0) <= 0:
        st.warning("Complete your profile (CGPA and income) for accurate eligibility results.")
    st.subheader(f"{len(rows)} scholarship(s) found")
    for s in rows:
        scholarship_card(s, evaluate(p, s, docs), docs, apps.get(s["id"]), "db")


def recommendations_page():
    uid = st.session_state.user["id"]
    p = get_profile(uid)
    if not (p and float(p["cgpa"] or 0) > 0):
        st.warning("Please complete your profile first (CGPA must be above 0).")
        return
    docs = get_docs(uid)
    apps = my_apps(uid)
    groups = {"Eligible": [], "Potentially Eligible": [], "Ineligible": []}
    for s in active_schols():
        r = evaluate(p, s, docs)
        groups[r["status"]].append((s, r))
    for g in groups.values():
        g.sort(key=lambda x: x[0]["amount"], reverse=True)
    good = groups["Eligible"] + groups["Potentially Eligible"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Eligible / potentially eligible", len(good))
    m2.metric("Not eligible", len(groups["Ineligible"]))
    m3.metric("Total value you may qualify for", f"₹{sum(s['amount'] for s, _ in good):,}")
    only_ready = st.checkbox("Show only scholarships I can apply to right now (all required documents ready)")
    t1, t2, t3 = st.tabs([f"🟢 Eligible ({len(groups['Eligible'])})",
                          f"🟡 Potentially eligible ({len(groups['Potentially Eligible'])})",
                          f"🔴 Not eligible ({len(groups['Ineligible'])})"])
    for tab, key in ((t1, "Eligible"), (t2, "Potentially Eligible")):
        with tab:
            shown = 0
            for s, r in groups[key]:
                if only_ready and r["missing"]:
                    continue
                scholarship_card(s, r, docs, apps.get(s["id"]), "rc")
                shown += 1
            if not shown:
                st.info("Nothing here right now.")
    with t3:
        for s, r in groups["Ineligible"]:
            with st.expander(f"{s['name']} - ₹{s['amount']:,}"):
                st.write(f"**Provider:** {s['provider']}")
                for t in r["unmet"]:
                    st.write(f"❌ {t}")


def compare_page():
    uid = st.session_state.user["id"]
    p = get_profile(uid) or {}
    docs = get_docs(uid)
    schs = {s["id"]: s for s in active_schols()}
    ranked = sorted(schs.values(), key=lambda s: (evaluate(p, s, docs)["status"] == "Ineligible", -s["amount"]))
    picks = st.multiselect("Choose 2 to 4 scholarships to compare", list(schs), default=[s["id"] for s in ranked[:3]],
                           format_func=lambda i: schs[i]["name"], max_selections=4)
    if len(picks) < 2:
        st.info("Select at least two scholarships.")
        return
    table = {}
    for i in picks:
        s = schs[i]
        r = evaluate(p, s, docs)
        table[s["name"]] = {
            "Provider": s["provider"], "Type": s["sch_type"], "Amount": f"₹{s['amount']:,}",
            "Deadline": f"{s['deadline']} ({days_left(s['deadline'])} days)", "Min CGPA": s["min_cgpa"],
            "Max family income": f"₹{s['max_income']:,}", "Categories": s["categories"].replace(",", ", "),
            "Course": s["course"], "Education level": s["edu_level"],
            "Required documents": ", ".join(required_list(s)) or "None",
            "Bank details needed": "Yes" if s["needs_bank"] else "No",
            "Label": s["verification"], "Official link": s["link"] or "Not listed",
            "Your eligibility": ELIG_ICON[r["status"]],
            "Unmet / missing": "; ".join(r["unmet"] + r["missing"]) or "Nothing - you are ready",
        }
    st.dataframe(pd.DataFrame({k: {a: str(b) for a, b in v.items()} for k, v in table.items()}), width="stretch")
    best = max(picks, key=lambda i: schs[i]["amount"])
    st.caption(f"Highest amount: {schs[best]['name']} (₹{schs[best]['amount']:,}). "
               "Compare the 'Unmet / missing' row before choosing where to apply.")


# ------------------------------------------------------------------ Student: application form
def default_form(user, p):
    return {"full_name": user["name"], "email": user["email"], "phone": p.get("phone") or "",
            "dob": p.get("dob") or "", "gender": p.get("gender") or "Male", "disability": p.get("disability") or "None",
            "institution": p.get("institution") or "", "course": p.get("course") or "B.Tech",
            "edu_level": p.get("edu_level") or "Undergraduate", "year": int(p.get("year") or 1),
            "cgpa": float(p.get("cgpa") or 0), "income": int(p.get("income") or 0),
            "category": p.get("category") or "General",
            "address": p.get("address") or "", "domicile": p.get("domicile") or "", "statement": ""}


def add_history(app_id, status, remarks, actor):
    run("INSERT INTO app_history(app_id,status,remarks,actor,at) VALUES(?,?,?,?,?)",
        (app_id, status, remarks, actor, now()))


def application_page(sid):
    uid = st.session_state.user["id"]
    user = st.session_state.user
    s = run("SELECT * FROM scholarships WHERE id=? AND active=1", (sid,), "one")
    st.button("← Back", on_click=clear_apply, key="ap_back")
    if not s:
        st.error("This scholarship is no longer available.")
        return
    app = run("SELECT * FROM applications WHERE user_id=? AND scholarship_id=?", (uid, sid), "one")
    st.subheader(f"Apply: {s['name']}")
    st.caption(f"{s['provider']} · ₹{s['amount']:,} · deadline {s['deadline']}")
    if app and app["status"] not in ("Draft", "Documents Required") + REAPPLY:
        st.info(f"You have already applied ({app['status']}). Reference: {app['reference_no']}")
        return
    if app and app["status"] == "Documents Required":
        st.warning(f"The admin requested corrections: {app['remarks']}")
    p = get_profile(uid) or {}
    base = default_form(user, p)
    if app and app["form_data"]:
        base.update(json.loads(app["form_data"]))
    k = f"ap{sid}_"
    st.markdown("#### 1. Your details (pre-filled from your profile, you can edit)")
    f = {}
    c1, c2 = st.columns(2)
    f["full_name"] = c1.text_input("Full name", base["full_name"], key=k + "name").strip()
    f["email"] = c2.text_input("Email", base["email"], key=k + "email").strip()
    f["phone"] = c1.text_input("Phone (10 digits)", base["phone"], max_chars=10, key=k + "phone").strip()
    dobv = c2.date_input("Date of birth", parse_date(base["dob"]), min_value=datetime.date(1985, 1, 1),
                         max_value=today(), key=k + "dob")
    f["dob"] = str(dobv) if dobv else ""
    f["gender"] = c1.selectbox("Gender", GENDERS, index=idx(GENDERS, base["gender"]), key=k + "gender")
    f["disability"] = c2.selectbox("Disability status", DISABILITY, index=idx(DISABILITY, base["disability"]), key=k + "dis")
    f["institution"] = c1.text_input("Institution", base["institution"], key=k + "inst").strip()
    f["course"] = c2.selectbox("Course", PROFILE_COURSES, index=idx(PROFILE_COURSES, base["course"]), key=k + "course")
    f["edu_level"] = c1.selectbox("Education level", EDU_LEVELS, index=idx(EDU_LEVELS, base["edu_level"]), key=k + "lvl")
    yopts = year_options(f["course"])  # years offered follow the selected course
    f["year"] = c2.selectbox("Year", yopts, index=idx(yopts, base["year"]), format_func=lambda y: f"Year {y}",
                             key=k + f"year_{f['course']}")
    f["cgpa"] = c1.number_input("CGPA (out of 10)", 0.0, 10.0, float(base["cgpa"]), 0.1, key=k + "cgpa")
    f["income"] = c2.number_input("Annual family income (₹)", 0, 10000000, int(base["income"]), 10000, key=k + "inc")
    f["category"] = c1.selectbox("Community", CATS, index=idx(CATS, base["category"]), key=k + "cat")
    dom_opts = [""] + STATES
    f["domicile"] = c2.selectbox("State of domicile", dom_opts, index=idx(dom_opts, base.get("domicile")),
                                 format_func=lambda x: x or "Not specified", key=k + "dom")
    f["address"] = st.text_area("Address", base["address"], key=k + "addr", height=80).strip()
    f["statement"] = st.text_area("Why do you need this scholarship? (optional)", base["statement"], key=k + "stmt",
                                  height=80).strip()
    update_profile = st.checkbox("Also update my saved profile with these details", value=True, key=k + "updp")

    st.markdown("#### 2. Required documents")
    docs = get_docs(uid)
    req = required_list(s)
    chosen, docs_eff = {}, dict(docs)
    if not req:
        st.caption("No documents are required for this scholarship.")
    for d in req:
        stt = doc_state(docs.get(d))
        with st.container(border=True):
            st.markdown(f"**{DOCS.get(d, ('📄',))[0]} {DOC_LABEL.get(d, d)}**  ·  {DOC_BADGE[stt]}")
            if stt in ("Missing", "Expired", "Rejected"):
                up = st.file_uploader(f"Upload {d}", type=FILE_TYPES, key=k + "up_" + d)
                if up is not None:
                    chosen[d] = up
                    docs_eff[d] = {"status": "Verification Pending"}
                else:
                    st.error("Missing: please upload this document to submit")
            else:
                st.caption(f"Using your saved file: {os.path.basename(docs[d]['file_path'])}")

    bank_in, bank_saved = None, get_bank(uid)
    if s["needs_bank"]:
        st.markdown("#### 3. Bank details (required for this scholarship)")
        if bank_saved:
            st.success(f"Using your saved account: {bank_saved['bank_name']} · {mask_acc(bank_saved['account_no'])}")
        else:
            c1, c2 = st.columns(2)
            bank_in = (c1.text_input("Bank name", key=k + "bn"), c2.text_input("Account holder name", key=k + "bh"),
                       c1.text_input("Account number", type="password", key=k + "ba"),
                       c2.text_input("IFSC code", max_chars=11, key=k + "bi").upper())
    pf = {"cgpa": f["cgpa"], "income": f["income"], "category": f["category"], "course": f["course"],
          "edu_level": f["edu_level"], "gender": f["gender"], "disability": f["disability"],
          "domicile": f["domicile"]}
    res = evaluate(pf, s, docs_eff)
    st.markdown("#### Eligibility check")
    st.markdown(elig_chip(res["status"]), unsafe_allow_html=True)
    for t in res["unmet"]:
        st.error(t)
    for t in res["missing"]:
        st.warning(t)
    saved_docs = [{"type": d, "detail": docs[d]["detail"], "expiry": docs[d].get("expiry_date")}
                  for d in req if d in docs]
    for t in discrepancies(f, saved_docs):  # soft warning: declared values must match your documents
        st.warning("Check before submitting: " + t)

    def problems():
        errs = []
        if len(f["full_name"]) < 2:
            errs.append("Full name is required")
        if not valid_email(f["email"]):
            errs.append("A valid email is required")
        if not valid_phone(f["phone"]):
            errs.append("A valid 10-digit phone number is required")
        if not f["dob"]:
            errs.append("Date of birth is required")
        if not f["institution"]:
            errs.append("Institution is required")
        if f["cgpa"] <= 0:
            errs.append("CGPA is required")
        if not f["address"]:
            errs.append("Address is required")
        errs += res["unmet"]
        errs += [m for m in res["missing"] if m.startswith("Document")]
        if s["needs_bank"] and not bank_saved and bank_in:
            errs.append(bank_problem(*bank_in) or "")
        return [e for e in errs if e]

    def persist(status):
        """Save docs/bank/profile and the application row. Returns application id."""
        for dname, fobj in chosen.items():
            save_doc(uid, dname, fobj)
        if bank_in and not bank_problem(*bank_in):
            save_bank(uid, *bank_in)
        if update_profile:
            save_profile(uid, phone=f["phone"], dob=f["dob"] or None, gender=f["gender"], address=f["address"],
                         institution=f["institution"], course=f["course"], edu_level=f["edu_level"], year=f["year"],
                         cgpa=f["cgpa"], income=f["income"], category=f["category"],
                         disability=f["disability"], domicile=f["domicile"] or None)
        if app:
            run("UPDATE applications SET form_data=?, updated_on=? WHERE id=?", (json.dumps(f), now(), app["id"]))
            return app["id"]
        aid = run("INSERT INTO applications(user_id,scholarship_id,status,form_data,updated_on) VALUES(?,?,?,?,?)",
                  (uid, sid, status, json.dumps(f), now()))
        add_history(aid, "Draft", "Draft created", user["name"])
        return aid

    st.markdown("---")
    c1, c2 = st.columns(2)
    if c1.button("💾 Save draft", key=k + "draft"):
        try:
            persist("Draft")
            st.success("Draft saved. You can continue later from My Applications or the scholarship list.")
        except ValueError as e:
            st.error(str(e))
    confirm = st.checkbox("I confirm that the details and documents above are correct", key=k + "confirm")
    if c2.button("✅ Submit application", type="primary", key=k + "submit"):
        errs = problems()
        if errs:
            for e in errs:
                st.error(e)
        elif not confirm:
            st.warning("Please tick the confirmation box")
        else:
            try:
                aid = persist("Draft")
            except ValueError as e:
                st.error(str(e))
                return
            ref = app["reference_no"] if app and app["reference_no"] else f"SB{today():%y%m%d}-{aid:05d}"
            folder = os.path.join(UPLOAD_DIR, "applications", str(aid))
            os.makedirs(folder, exist_ok=True)
            snap_docs, paths = [], []
            for d in req:  # copy files so the submitted application keeps its own documents
                row = get_docs(uid)[d]
                dst = os.path.join(folder, f"{d.lower().replace(' ', '_')}_{os.path.basename(row['file_path'])}")
                shutil.copy2(row["file_path"], dst)
                paths.append(dst)
                snap_docs.append({"type": d, "file": dst, "detail": row["detail"], "expiry": row["expiry_date"],
                                  "status": doc_state(row)})
            bank_now = get_bank(uid) if s["needs_bank"] else None
            snapshot = {"submitted_on": now(), "reference": ref,
                        "scholarship": {k2: s[k2] for k2 in ("name", "provider", "amount", "min_cgpa", "max_income",
                                                             "categories", "course", "edu_level", "deadline")},
                        "form": f, "documents": snap_docs,
                        "bank": {"provided": bool(bank_now), "masked": mask_acc(bank_now["account_no"]) if bank_now else ""}}
            resub = bool(app and app["status"] in ("Documents Required",) + REAPPLY)
            run("UPDATE applications SET status='Submitted', reference_no=?, submitted_on=?, snapshot=?, "
                "document_path=?, remarks=NULL, updated_on=? WHERE id=?", (ref, now(), json.dumps(snapshot), ";".join(paths), now(), aid))
            add_history(aid, "Submitted", "Resubmitted with corrections" if resub else "Application submitted", user["name"])
            notify(uid, "Application submitted" if not resub else "Application resubmitted",
                   f"{s['name']}: your application was received. Reference number {ref}.", "application")
            log_activity(user["name"], "Application " + ("resubmitted" if resub else "submitted"), f"{ref} - {s['name']}")
            st.success(f"🎉 Application submitted! Your reference number is **{ref}**")
            st.button("Go to My Applications", on_click=goto, args=("My Applications",), key=k + "done")


def my_applications_page():
    uid = st.session_state.user["id"]
    rows = run("""SELECT a.*, s.name AS scholarship, s.amount FROM applications a
                  JOIN scholarships s ON s.id=a.scholarship_id WHERE a.user_id=? ORDER BY a.id DESC""", (uid,), "all")
    if not rows:
        st.info("You haven't applied to any scholarship yet. Open Scholarship Database to start.")
        return
    df = pd.DataFrame([{"Reference": r["reference_no"] or "(draft)", "Scholarship": r["scholarship"],
                        "Amount (₹)": r["amount"], "Status": STATUS_ICON.get(r["status"], r["status"]),
                        "Submitted on": r["submitted_on"] or "-", "Admin remarks": r["remarks"] or ""} for r in rows])
    st.dataframe(df, width="stretch", hide_index=True)
    for a in rows:
        with st.expander(f"{a['reference_no'] or 'Draft'} · {a['scholarship']} · {STATUS_ICON.get(a['status'], a['status'])}"):
            if a["remarks"]:
                st.info(f"**Admin remarks:** {a['remarks']}")
            if a["status"] == "Rejected" and a["decision_reason"]:
                st.error(f"**Rejection reason:** {a['decision_reason']}")
            st.markdown("**Status history**")
            hist = run("SELECT at AS 'When', status AS 'Status', remarks AS 'Remarks', actor AS 'By' FROM app_history "
                       "WHERE app_id=? ORDER BY id", (a["id"],), "all")
            st.dataframe(pd.DataFrame(hist), width="stretch", hide_index=True)
            if a["snapshot"]:
                snap = json.loads(a["snapshot"])
                with st.expander("View submitted information (snapshot)"):
                    st.table(pd.DataFrame({"Field": list(snap["form"]), "Value": [str(v) for v in snap["form"].values()]}))
                    st.write("Documents: " + (", ".join(d["type"] for d in snap["documents"]) or "none"))
            if a["status"] == "Draft":
                c1, c2 = st.columns(2)
                c1.button("Continue editing", key=f"ce{a['id']}", type="primary", on_click=start_apply,
                          args=(a["scholarship_id"],))
                if c2.button("Delete draft", key=f"dd{a['id']}"):
                    run("DELETE FROM app_history WHERE app_id=?", (a["id"],))
                    run("DELETE FROM applications WHERE id=?", (a["id"],))
                    st.rerun()
            elif a["status"] == "Documents Required":
                st.button("Make corrections & resubmit", key=f"cr{a['id']}", type="primary", on_click=start_apply,
                          args=(a["scholarship_id"],))
            elif a["status"] in REAPPLY:
                st.button("Apply again", key=f"ra{a['id']}", type="primary", on_click=start_apply,
                          args=(a["scholarship_id"],))
            if a["status"] in WITHDRAWABLE:
                sure = st.checkbox("I want to withdraw this application", key=f"wdc{a['id']}")
                if st.button("Withdraw application", key=f"wd{a['id']}", disabled=not sure):
                    uname = st.session_state.user["name"]
                    run("UPDATE applications SET status='Withdrawn', remarks=?, updated_on=? WHERE id=?",
                        ("Withdrawn by the student", now(), a["id"]))
                    add_history(a["id"], "Withdrawn", "Withdrawn by the student", uname)
                    log_activity(uname, "Application withdrawn", f"{a['reference_no']} - {a['scholarship']}")
                    st.rerun()


# ------------------------------------------------------------------ Student: notifications + dashboard
def notifications_page():
    uid = st.session_state.user["id"]
    n = unread_count(uid)
    c1, c2 = st.columns([3, 1])
    c1.subheader(f"🔔 Notifications ({n} unread)")
    if c2.button("Mark all as read", disabled=n == 0):
        run("UPDATE notifications SET is_read=1 WHERE user_id=?", (uid,))
        st.rerun()
    t1, t2, t3 = st.tabs(["Unread", "History", "⚙️ Preferences"])
    for tab, sql in ((t1, " AND is_read=0"), (t2, "")):
        with tab:
            rows = run("SELECT * FROM notifications WHERE user_id=?" + sql + " ORDER BY id DESC LIMIT 100", (uid,), "all")
            if not rows:
                st.info("Nothing here.")
            for r in rows:
                st.markdown(f'<div class="notif {"" if r["is_read"] else "unread"}"><b>{KIND_ICON.get(r["kind"], "🔔")} '
                            f'{esc(r["title"])}</b><br>{esc(r["message"])}<br><small>{esc(r["created_on"])}</small></div>',
                            unsafe_allow_html=True)
                if not r["is_read"] and st.button("Mark as read", key=f"mr{tab is t1}{r['id']}"):
                    run("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?", (r["id"], uid))
                    st.rerun()
    with t3:
        pr = run("SELECT * FROM notif_prefs WHERE user_id=?", (uid,), "one") or {
            "matches": 1, "deadlines": 1, "applications": 1, "announcements": 1}
        m = st.checkbox("Matching scholarships", bool(pr["matches"]), key="np_m")
        d = st.checkbox("Upcoming deadlines", bool(pr["deadlines"]), key="np_d")
        a = st.checkbox("Application updates, document requests and decisions", bool(pr["applications"]), key="np_a")
        an = st.checkbox("Announcements from the admin office", bool(pr["announcements"]), key="np_an")
        if st.button("Save preferences", type="primary"):
            run("INSERT OR REPLACE INTO notif_prefs VALUES(?,?,?,?,?)", (uid, int(m), int(d), int(a), int(an)))
            st.success("Preferences saved")


def student_dashboard():
    uid = st.session_state.user["id"]
    p = get_profile(uid) or {}
    docs = get_docs(uid)
    apps = run("SELECT a.*, s.name AS scholarship FROM applications a JOIN scholarships s ON s.id=a.scholarship_id "
               "WHERE a.user_id=?", (uid,), "all")
    complete = float(p.get("cgpa") or 0) > 0
    results = [(s, evaluate(p, s, docs)) for s in active_schols()] if complete else []
    good = [(s, r) for s, r in results if r["status"] != "Ineligible"]
    pct, miss = profile_completion(uid)
    submitted = [a for a in apps if a["status"] != "Draft"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Matching scholarships", len(good))
    m2.metric("Applications", len(submitted))
    m3.metric("Approved", sum(a["status"] == "Approved" for a in apps))
    m4.metric("Drafts", sum(a["status"] == "Draft" for a in apps))
    st.progress(pct / 100, text=f"Profile completion: {pct}%")

    left, right = st.columns(2)
    with left:
        st.subheader("⏰ Upcoming deadlines")
        applied = {a["scholarship_id"] for a in submitted}
        soon = sorted([(s, r) for s, r in good if s["id"] not in applied and (days_left(s["deadline"]) or 0) <= 60],
                      key=lambda x: x[0]["deadline"])
        if not soon:
            st.caption("No deadlines in the next 60 days for matching scholarships.")
        for s, r in soon[:5]:
            st.write(f"**{s['name']}** - {s['deadline']} ({days_left(s['deadline'])} days left)")
        st.subheader("⭐ Recommended for you")
        top = sorted([x for x in good if x[0]["id"] not in applied], key=lambda x: (x[1]["status"] != "Eligible", -x[0]["amount"]))[:3]
        if not complete:
            st.caption("Complete your profile to get recommendations.")
        for s, r in top:
            c1, c2 = st.columns([3, 1])
            c1.write(f"**{s['name']}** · ₹{s['amount']:,}  \n{ELIG_ICON[r['status']]}")
            c2.button("Apply", key=f"dsh{s['id']}", on_click=start_apply, args=(s["id"],))
    with right:
        st.subheader("✅ Pending actions")
        todo = []
        if miss:
            todo.append(("Complete your profile: " + ", ".join(miss[:4]) + ("…" if len(miss) > 4 else ""), "Profile"))
        weak = [d for d in CORE_DOCS if not doc_ok(docs.get(d))]
        if weak:
            todo.append(("Documents to upload or renew: " + ", ".join(weak), "Profile"))
        for a in apps:
            if a["status"] == "Documents Required":
                todo.append((f"Corrections requested for {a['scholarship']}: {a['remarks']}", "My Applications"))
            if a["status"] == "Draft":
                todo.append((f"Finish your draft application for {a['scholarship']}", "My Applications"))
        n = unread_count(uid)
        if n:
            todo.append((f"{n} unread notification(s)", "Notifications"))
        if not todo:
            st.success("You are all caught up!")
        for i, (text, page) in enumerate(todo):
            c1, c2 = st.columns([4, 1])
            c1.write("• " + text)
            c2.button("Open", key=f"todo{i}", on_click=goto, args=(page,))
        st.subheader("📨 Application status")
        if submitted:
            st.bar_chart(pd.Series([a["status"] for a in submitted]).value_counts())
        else:
            st.caption("You haven't submitted an application yet.")


# ------------------------------------------------------------------ Admin: AI-assisted analysis (rules + optional LLM)
def app_form(a):
    if a.get("snapshot"):
        return json.loads(a["snapshot"])["form"]
    if a.get("form_data"):
        return json.loads(a["form_data"])
    u = run("SELECT name,email FROM users WHERE id=?", (a["user_id"],), "one") or {"name": "", "email": ""}
    return default_form(u, get_profile(a["user_id"]) or {})


def app_docs(a, s):
    """Documents attached to the application (from the snapshot; older apps fall back to live documents)."""
    if a.get("snapshot"):
        return json.loads(a["snapshot"])["documents"]
    live = get_docs(a["user_id"])
    return [{"type": d, "file": live[d]["file_path"], "detail": live[d]["detail"], "expiry": live[d].get("expiry_date"),
             "status": doc_state(live[d])} for d in required_list(s) if d in live]


def criteria_rows(form, s, submitted_on, docs):
    cg, inc = float(form.get("cgpa") or 0), int(form.get("income") or 0)
    sub = parse_date(submitted_on)
    dl = parse_date(s["deadline"])
    rows = [
        ("CGPA", f"≥ {s['min_cgpa']}", cg, cg > 0 and cg >= s["min_cgpa"]),
        ("Family income", f"≤ ₹{s['max_income']:,}", f"₹{inc:,}", inc <= s["max_income"]),
        ("Category", s["categories"].replace(",", ", "), form.get("category"), form.get("category") in s["categories"].split(",")),
        ("Course", s["course"], form.get("course"), s["course"] in ("Any", form.get("course"))),
        ("Education level", s.get("edu_level") or "Any", form.get("edu_level"),
         (s.get("edu_level") or "Any") in ("Any", form.get("edu_level"))),
        ("Submitted before deadline", s["deadline"], str(sub or "-"), bool(sub and dl and sub <= dl) if dl else True),
    ]
    if (s.get("gender_req") or "Any") != "Any":
        rows.append(("Gender", s["gender_req"], form.get("gender"), form.get("gender") == s["gender_req"]))
    if (s.get("disability_req") or "Any") != "Any":
        rows.append(("Disability", "Required", form.get("disability"), form.get("disability") not in (None, "", "None")))
    sts = [x for x in (s.get("states") or "").split(",") if x]
    if sts:
        rows.append(("State of domicile", ", ".join(sts), form.get("domicile") or "-", form.get("domicile") in sts))
    have = {d["type"] for d in docs}
    for d in required_list(s):
        rows.append((f"Document: {d}", "Required", "Attached" if d in have else "Not attached", d in have))
    return [{"Criterion": c, "Required": str(r), "Applicant": str(v), "Result": "✅ Met" if ok else "❌ Not met"} for c, r, v, ok in rows]


def discrepancies(form, docs):
    out = []
    for d in docs:
        det, typ = str(d.get("detail") or ""), d["type"]
        if not det:
            continue
        try:
            if typ == "Income Certificate" and float(det) > 0 and abs(float(det) - float(form.get("income") or 0)) > 1:
                out.append(f"Declared income ₹{int(float(form['income'])):,} differs from the income certificate (₹{int(float(det)):,})")
            if typ == "Community Certificate" and det in CATS and det != form.get("category"):
                out.append(f"Category {form.get('category')} differs from the community certificate ({det})")
            if typ == "Birth Certificate" and parse_date(det) and str(parse_date(det)) != str(form.get("dob")):
                out.append(f"Date of birth {form.get('dob')} differs from the birth certificate ({det})")
            if typ == "Marksheet" and float(det) > 0 and abs(float(det) - float(form.get("cgpa") or 0)) > 0.05:
                out.append(f"CGPA {form.get('cgpa')} differs from the marksheet ({det})")
            if typ == "Bonafide Certificate" and det.lower() != str(form.get("institution", "")).lower():
                out.append(f"Institution '{form.get('institution')}' differs from the bonafide certificate ('{det}')")
        except ValueError:
            continue
    for d in docs:
        e = parse_date(d.get("expiry"))
        if e and e < today():
            out.append(f"{d['type']} expired on {e}")
    return out


def admin_summary(a, s):
    form, docs = app_form(a), app_docs(a, s)
    rows = criteria_rows(form, s, a.get("submitted_on"), docs)
    ok = [r["Criterion"] + f" ({r['Applicant']})" for r in rows if r["Result"].startswith("✅")]
    bad = [f"{r['Criterion']}: required {r['Required']}, applicant {r['Applicant']}" for r in rows if r["Result"].startswith("❌")]
    missing = [k for k in ("phone", "dob", "address", "institution") if not form.get(k)]
    disc = discrepancies(form, docs)
    unverified = [d["type"] for d in docs if doc_state(get_docs(a["user_id"]).get(d["type"])) != "Verified"]
    if bad:
        verdict = "Potentially Ineligible"
    elif missing or disc or unverified:
        verdict = "Needs Verification"
    else:
        verdict = "Potentially Eligible"
    actions = []
    if bad:
        actions.append("Review the unmet criteria; reject with a clear reason unless an exception applies")
    if disc:
        actions.append("Ask the student to clarify or correct the discrepancies (Request documents / corrections)")
    if unverified:
        actions.append("Verify the pending documents: " + ", ".join(unverified))
    if missing:
        actions.append("Request the missing profile information: " + ", ".join(missing))
    if verdict == "Potentially Eligible":
        actions.append("All checks passed: you can approve after a final look at the documents")
    return {"verdict": verdict, "satisfied": ok, "unsatisfied": bad, "missing": missing, "discrepancies": disc,
            "unverified_docs": unverified, "actions": actions}


def extract_text(path):
    ext = path.rsplit(".", 1)[-1].lower()
    try:
        if ext == "pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                from PyPDF2 import PdfReader
            return "\n".join((pg.extract_text() or "") for pg in PdfReader(path).pages), "pdf-text"
        from PIL import Image
        import pytesseract
        return pytesseract.image_to_string(Image.open(path)), "ocr"
    except ImportError:
        return "", "unavailable"
    except Exception:
        return "", "error"


def analyze_document(d, form, student_name):
    """AI document verification helper: assists the admin, never decides."""
    flags, info = [], {}
    path = d["file"]
    res = {"Document": d["type"], "File": os.path.basename(path), "Method": "", "Detected type": "Unknown",
           "Readable": "No", "Extracted": "", "Flags": flags}
    if not os.path.exists(path):
        flags.append("File not found on server")
        res["Flags"] = "; ".join(flags)
        return res
    e = parse_date(d.get("expiry"))
    if e and e < today():
        flags.append(f"Expired on {e}")
    text, method = extract_text(path)
    res["Method"] = method
    low = text.lower()
    if not low.strip():
        flags.append("OCR/text extraction is not available on this machine; verify manually" if method == "unavailable"
                     else "Unreadable or scanned document; verify manually")
    else:
        res["Readable"] = "Yes"
        scores = {t: sum(k in low for k in kws) for t, kws in DOC_KEYWORDS.items()}
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            res["Detected type"] = best
        if d["type"] != "Other Document" and res["Detected type"] != d["type"]:
            flags.append(f"Looks like '{res['Detected type']}' but was uploaded as '{d['type']}'")
        toks = [t for t in re.findall(r"[a-z]+", (student_name or "").lower()) if len(t) > 2]
        if toks and not all(t in low for t in toks):
            flags.append("Student name was not found in the document")
        else:
            info["name"] = "found"
        if d["type"] == "Income Certificate":
            amts = [int(x.replace(",", "")) for x in re.findall(r"(?:rs\.?|₹|inr)\s*([\d,]{4,})", low) if x.replace(",", "").isdigit()]
            if amts:
                info["income"] = amts[0]
                inc = float(form.get("income") or 0)
                if not any(abs(a - inc) <= max(1, inc * 0.02) for a in amts):
                    flags.append(f"Declared income ₹{int(inc):,} not found in the document (found: {', '.join(f'₹{a:,}' for a in amts[:3])})")
            else:
                flags.append("No income amount could be read")
        if d["type"] == "Aadhaar Card":
            m = re.search(r"\b(\d{4})\s?(\d{4})\s?(\d{4})\b", low)
            if m:
                info["aadhaar_last4"] = m.group(3)
                if d.get("detail") and d["detail"] != m.group(3):
                    flags.append("Aadhaar last 4 digits differ from what the student entered")
            else:
                flags.append("No Aadhaar number pattern found")
        if d["type"] == "Community Certificate":
            cat = str(form.get("category"))
            if re.search(rf"\b{re.escape(cat.lower())}\b", low):
                info["category"] = cat
            else:
                flags.append(f"Category {cat} not found in the document")
        if d["type"] == "Birth Certificate":
            m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", low)
            if m:
                try:
                    dob = datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                    info["dob"] = str(dob)
                    if str(dob) != str(form.get("dob")):
                        flags.append(f"Date of birth in document ({dob}) differs from the application ({form.get('dob')})")
                except ValueError:
                    pass
    res["Extracted"] = ", ".join(f"{k}: {v}" for k, v in info.items())
    res["Flags"] = "; ".join(flags) if flags else "No issues found"
    return res


def application_detail(a):
    s = run("SELECT * FROM scholarships WHERE id=?", (a["scholarship_id"],), "one")
    form, docs = app_form(a), app_docs(a, s)
    admin = st.session_state.user["name"]
    t1, t2, t3, t4, t5 = st.tabs(["📋 Overview", "📐 Criteria Analysis", "🤖 AI Summary",
                                  "📎 Documents & Auto-check", "⚖️ Decision"])
    with t1:
        st.write(f"**Student:** {a['student']} ({a['email']})  |  **Scholarship:** {s['name']} (₹{s['amount']:,})")
        st.write(f"**Reference:** {a['reference_no']}  |  **Submitted:** {a['submitted_on'] or a['applied_on']}  |  "
                 f"**Status:** {STATUS_ICON.get(a['status'], a['status'])}")
        st.table(pd.DataFrame({"Field": list(form), "Value": [str(v) for v in form.values()]}))
        bank = get_bank(a["user_id"])
        st.caption("🔒 Bank details are restricted and never shown to admins. "
                   + ("The student has provided bank details." if bank else "No bank details on file."))
        hist = run("SELECT at AS 'When', status AS 'Status', remarks AS 'Remarks', actor AS 'By' FROM app_history "
                   "WHERE app_id=? ORDER BY id", (a["id"],), "all")
        st.dataframe(pd.DataFrame(hist), width="stretch", hide_index=True)
    with t2:
        st.caption("Deterministic rules only: no AI is used for eligibility calculations.")
        st.dataframe(pd.DataFrame(criteria_rows(form, s, a.get("submitted_on"), docs)), width="stretch", hide_index=True)
        for t in discrepancies(form, docs):
            st.warning(t)
    with t3:
        sm = admin_summary(a, s)
        icon = {"Potentially Eligible": "🟢", "Needs Verification": "🟡", "Potentially Ineligible": "🔴"}[sm["verdict"]]
        st.markdown(f"### {icon} Overall assessment: {sm['verdict']}")
        for title, items, mark in (("Satisfied criteria", sm["satisfied"], "✅"), ("Unsatisfied criteria", sm["unsatisfied"], "❌"),
                                   ("Missing information", sm["missing"], "⚠️"), ("Potential discrepancies", sm["discrepancies"], "⚠️"),
                                   ("Suggested admin actions", sm["actions"], "👉")):
            if items:
                st.markdown(f"**{title}**")
                for i in items:
                    st.write(f"{mark} {i}")
        st.caption("This summary assists the admin. It never approves or rejects an application.")
        if llm_available():
            if st.button("Write AI narrative", key=f"nar{a['id']}"):
                txt = llm_complete("You help a scholarship admin. Summarise the findings in 4 sentences. Use only the "
                                   "facts given. Do not decide or recommend approval or rejection; the admin decides.",
                                   json.dumps(sm, default=str))
                st.info(txt or "The AI service did not respond. The rule-based summary above is still valid.")
        else:
            st.caption("Optional: set ANTHROPIC_API_KEY or GEMINI_API_KEY in .env to add an AI-written narrative.")
    with t4:
        live = get_docs(a["user_id"])
        if not docs:
            st.info("No documents attached to this application.")
        for i, d in enumerate(docs):
            stt = doc_state(live.get(d["type"]))
            c1, c2, c3 = st.columns([2, 1, 1])
            c1.write(f"**{d['type']}** · {DOC_BADGE.get(stt, stt)}")
            if os.path.exists(d["file"]):
                with open(d["file"], "rb") as fh:
                    c2.download_button("📎 Download", fh.read(), file_name=os.path.basename(d["file"]), key=f"dl{a['id']}_{i}")
        if docs and st.button("🤖 Run automated document check (keyword / OCR assist)", key=f"ai{a['id']}"):
            st.session_state[f"docai{a['id']}"] = [analyze_document(d, form, form.get("full_name")) for d in docs]
        out = st.session_state.get(f"docai{a['id']}")
        if out:
            st.dataframe(pd.DataFrame(out), width="stretch", hide_index=True)
            flagged = [o for o in out if o["Flags"] != "No issues found"]
            st.markdown(f"**Verification summary:** {len(out)} document(s) checked, {len(flagged)} with flags. "
                        "Final verification is your decision.")
        st.markdown("##### Verify documents (your decision)")
        for d in docs:
            stt = doc_state(live.get(d["type"]))
            if stt == "Missing":
                continue
            c1, c2, c3 = st.columns([1, 2, 1])
            c1.write(d["type"])
            rem = c2.text_input("Remarks (required to reject)", key=f"vr{a['id']}_{d['type']}", label_visibility="collapsed",
                                placeholder="Remarks (required to reject)")
            b1, b2 = c3.columns(2)
            if b1.button("✅", key=f"vo{a['id']}_{d['type']}", help="Mark verified"):
                verify_document(a["user_id"], d["type"], True, rem, admin)
                st.rerun()
            if b2.button("❌", key=f"vn{a['id']}_{d['type']}", help="Reject document"):
                if not rem.strip():
                    st.warning("Enter remarks to reject a document")
                else:
                    verify_document(a["user_id"], d["type"], False, rem.strip(), admin)
                    st.rerun()
    with t5:
        rem = st.text_area("Remarks for the student (mandatory for corrections, approval and rejection)", key=f"rm{a['id']}")
        c1, c2, c3, c4 = st.columns(4)
        if c1.button("🔍 Mark under review", key=f"ur{a['id']}"):
            set_status(a, "Under Review", rem.strip() or "Your application is being reviewed", admin)
            st.rerun()
        for col, label, status, key in ((c2, "📎 Request documents / corrections", "Documents Required", "dr"),
                                        (c3, "✅ Approve", "Approved", "ok"), (c4, "❌ Reject", "Rejected", "no")):
            if col.button(label, key=f"{key}{a['id']}"):
                if not rem.strip():
                    st.warning("Remarks are mandatory for this action")
                else:
                    set_status(a, status, rem.strip(), admin)
                    st.rerun()


def set_status(a, status, remarks, actor):
    run("UPDATE applications SET status=?, remarks=?, decision_reason=CASE WHEN ?='Rejected' THEN ? ELSE decision_reason END, "
        "updated_on=? WHERE id=?", (status, remarks, status, remarks, now(), a["id"]))
    add_history(a["id"], status, remarks, actor)
    kind = {"Documents Required": "document", "Approved": "decision", "Rejected": "decision"}.get(status, "status")
    title = {"Documents Required": "Action needed: documents / corrections requested", "Approved": "Application approved",
             "Rejected": "Application rejected", "Under Review": "Application under review"}[status]
    notify(a["user_id"], title, f"{a['scholarship']} ({a['reference_no']}): {remarks}", kind)
    log_activity(actor, f"Application {status}", f"{a['reference_no']} - {a['student']}")


# ------------------------------------------------------------------ Admin pages
def admin_dashboard():
    require("admin")
    n = lambda sql, p=(): run(sql, p, "one")["n"]
    counts = {r["status"]: r["n"] for r in run(
        "SELECT status, COUNT(*) AS n FROM applications WHERE status!='Draft' GROUP BY status", fetch="all")}
    val = run("""SELECT COALESCE(SUM(s.amount),0) AS t FROM applications a JOIN scholarships s
                 ON s.id=a.scholarship_id WHERE a.status='Approved'""", fetch="one")["t"]
    pending = sum(counts.get(x, 0) for x in ("Submitted", "Under Review", "Documents Required"))
    c = st.columns(4)
    c[0].metric("Registered students", n("SELECT COUNT(*) AS n FROM users WHERE role='student'"))
    c[1].metric("Scholarships", n("SELECT COUNT(*) AS n FROM scholarships"))
    c[2].metric("Total applications", sum(counts.values()))
    c[3].metric("Approved value", f"₹{val:,}")
    c = st.columns(4)
    c[0].metric("Pending", pending)
    c[1].metric("Approved", counts.get("Approved", 0))
    c[2].metric("Rejected", counts.get("Rejected", 0))
    c[3].metric("Documents to verify", n("SELECT COUNT(*) AS n FROM documents WHERE status=?", ("Verification Pending",)))
    l, r = st.columns([3, 2], gap="large")
    with l:
        st.subheader("Applications per scholarship")
        per = run("SELECT s.name AS name, COUNT(*) AS n FROM applications a JOIN scholarships s ON s.id=a.scholarship_id "
                  "WHERE a.status!='Draft' GROUP BY s.name ORDER BY n DESC", fetch="all")
        if per:
            st.bar_chart(pd.DataFrame(per).set_index("name"), horizontal=True, color="#0b2545",
                         height=max(220, 46 * len(per)))
        else:
            st.info("No applications yet.")
    with r:
        st.subheader("🛠 Pending tasks")
        soon = [s for s in run("SELECT * FROM scholarships WHERE active=1", fetch="all") if 0 <= (days_left(s["deadline"]) or -1) <= 14]
        with st.container(border=True):
            st.write(f"• **{counts.get('Submitted', 0)}** new application(s) awaiting review")
            st.write(f"• **{counts.get('Under Review', 0)}** application(s) under review")
            st.write(f"• **{counts.get('Documents Required', 0)}** waiting for student corrections")
            st.write(f"• **{n('SELECT COUNT(*) AS n FROM documents WHERE status=?', ('Verification Pending',))}** document(s) pending verification")
            st.write(f"• **{len(soon)}** scholarship(s) closing within 14 days")
    st.subheader("🕑 Recent activity")
    logs = run("SELECT at AS 'When', actor AS 'Who', action AS 'Action', detail AS 'Detail' FROM activity_log "
               "ORDER BY id DESC LIMIT 8", fetch="all")
    if logs:
        st.dataframe(pd.DataFrame(logs), width="stretch", hide_index=True)
    else:
        st.caption("No activity yet.")


def scholarship_form(prefix, s=None):
    s = s or {}
    c1, c2 = st.columns(2)
    d = {}
    d["name"] = c1.text_input("Name", s.get("name", ""), key=f"{prefix}_name").strip()
    d["provider"] = c2.text_input("Provider", s.get("provider", ""), key=f"{prefix}_prov").strip()
    d["sch_type"] = c1.selectbox("Type", SCH_TYPES, index=idx(SCH_TYPES, s.get("sch_type")), key=f"{prefix}_type")
    d["amount"] = c2.number_input("Amount (₹)", 0, 1000000, int(s.get("amount", 10000)), 1000, key=f"{prefix}_amt")
    d["min_cgpa"] = c1.number_input("Minimum CGPA", 0.0, 10.0, float(s.get("min_cgpa", 6.0)), 0.1, key=f"{prefix}_cgpa")
    d["max_income"] = c2.number_input("Max family income (₹)", 0, 10000000, int(s.get("max_income", 300000)), 10000, key=f"{prefix}_inc")
    cats = st.multiselect("Eligible categories", CATS, default=s["categories"].split(",") if s.get("categories") else CATS,
                          key=f"{prefix}_cats")
    d["categories"] = ",".join(cats)
    d["course"] = c1.selectbox("Course", COURSES, index=idx(COURSES, s.get("course")), key=f"{prefix}_course")
    lv = ["Any"] + EDU_LEVELS
    d["edu_level"] = c2.selectbox("Education level", lv, index=idx(lv, s.get("edu_level")), key=f"{prefix}_lvl")
    d["deadline"] = str(c1.date_input("Deadline", parse_date(s.get("deadline")) or today(), key=f"{prefix}_dl"))
    d["verification"] = c2.selectbox("Verification label", VERIF, index=idx(VERIF, s.get("verification"), 1), key=f"{prefix}_ver")
    d["required_docs"] = ",".join(st.multiselect("Required documents", REQ_DOC_OPTIONS, key=f"{prefix}_req",
                                                 default=[x for x in required_list(s) if x in DOCS]))
    d["link"] = st.text_input("Official application link (https://...)", s.get("link") or "", key=f"{prefix}_link").strip()
    d["needs_bank"] = int(st.checkbox("Bank details required to apply", bool(s.get("needs_bank")), key=f"{prefix}_bank"))
    d["gender_req"] = c1.selectbox("Open to gender", GENDER_RULES, index=idx(GENDER_RULES, s.get("gender_req")),
                                   key=f"{prefix}_gen")
    d["disability_req"] = c2.selectbox("Disability requirement", DISABILITY_RULES,
                                       index=idx(DISABILITY_RULES, s.get("disability_req")), key=f"{prefix}_disreq")
    d["states"] = ",".join(st.multiselect("Restrict to states (empty = all India)", STATES, key=f"{prefix}_states",
                                          default=[x for x in (s.get("states") or "").split(",") if x in STATES]))
    d["description"] = st.text_area("Description / benefits (optional)", s.get("description") or "", key=f"{prefix}_desc", height=70).strip()
    return d


def sch_error(d):
    if not d["name"]:
        return "Name is required"
    if not d["categories"]:
        return "Select at least one category"
    if d["link"] and not re.match(r"https?://", d["link"]):
        return "The official link must start with http:// or https://"
    return None


def scholarships_admin_page():
    require("admin")
    admin = st.session_state.user["name"]
    with st.expander("➕ Add new scholarship"):
        data = scholarship_form("new")
        if st.button("Add scholarship", type="primary", key="add_sch"):
            err = sch_error(data)
            if err:
                st.warning(err)
            else:
                cols = list(data) + ["active"]
                run(f"INSERT INTO scholarships({','.join(cols)}) VALUES({','.join('?' * len(cols))})", (*data.values(), 1))
                log_activity(admin, "Scholarship added", data["name"])
                st.rerun()
    rows = run("SELECT * FROM scholarships ORDER BY id DESC", fetch="all")
    st.subheader(f"All scholarships ({len(rows)})")
    for s in rows:
        tag = "🟢 Active" if s["active"] else "⚪ Inactive"
        with st.expander(f"{s['name']} - ₹{s['amount']:,} (deadline {s['deadline']}) · {tag}"):
            data = scholarship_form(f"e{s['id']}", s)
            c1, c2, c3 = st.columns(3)
            if c1.button("Update", key=f"u{s['id']}", type="primary"):
                err = sch_error(data)
                if err:
                    st.warning(err)
                else:
                    run(f"UPDATE scholarships SET {','.join(k + '=?' for k in data)} WHERE id=?", (*data.values(), s["id"]))
                    log_activity(admin, "Scholarship updated", data["name"])
                    st.rerun()
            if c2.button("Deactivate" if s["active"] else "Activate", key=f"t{s['id']}"):
                run("UPDATE scholarships SET active=? WHERE id=?", (0 if s["active"] else 1, s["id"]))
                log_activity(admin, "Scholarship " + ("deactivated" if s["active"] else "activated"), s["name"])
                st.rerun()
            n_apps = run("SELECT COUNT(*) AS n FROM applications WHERE scholarship_id=? AND status!='Draft'",
                         (s["id"],), "one")["n"]
            sure = c3.checkbox("Confirm delete", key=f"cd{s['id']}", disabled=n_apps > 0)
            if n_apps:
                c3.caption(f"{n_apps} submitted application(s) exist. Deactivate instead of deleting, so records are kept.")
            if c3.button("Delete", key=f"d{s['id']}", disabled=n_apps > 0) and sure:
                run("DELETE FROM app_history WHERE app_id IN (SELECT id FROM applications WHERE scholarship_id=?)", (s["id"],))
                run("DELETE FROM applications WHERE scholarship_id=?", (s["id"],))
                run("DELETE FROM scholarships WHERE id=?", (s["id"],))
                log_activity(admin, "Scholarship deleted", s["name"])
                st.rerun()


def students_admin_page():
    require("admin")
    admin = st.session_state.user["name"]
    q = st.text_input("Search students by name or email")
    rows = run("SELECT id,name,email,created_on FROM users WHERE role='student' AND (name LIKE ? OR email LIKE ?) "
               "ORDER BY id DESC", (f"%{q}%", f"%{q}%"), "all")
    if not rows:
        st.info("No students found.")
        return
    st.dataframe(pd.DataFrame(rows).rename(columns={"id": "ID", "name": "Name", "email": "Email", "created_on": "Registered"}),
                 width="stretch", hide_index=True)
    sid = st.selectbox("Open student", [r["id"] for r in rows],
                       format_func=lambda i: next(f"{r['name']} ({r['email']})" for r in rows if r["id"] == i))
    p = get_profile(sid) or {}
    t1, t2, t3 = st.tabs(["👤 Profile & academic", "📎 Documents", "📨 Applications"])
    with t1:
        if not p:
            st.info("This student has not completed a profile yet.")
        else:
            show = {"Phone": p.get("phone"), "Date of birth": p.get("dob"), "Gender": p.get("gender"),
                    "Address": p.get("address"), "Institution": p.get("institution"), "Course": p.get("course"),
                    "Education level": p.get("edu_level"), "Year": p.get("year"), "CGPA": p.get("cgpa"),
                    "Family income": f"₹{int(p.get('income') or 0):,}", "Community": p.get("category"),
                    "Disability": p.get("disability")}
            st.table(pd.DataFrame({"Field": list(show), "Value": [str(v or "-") for v in show.values()]}))
        st.caption("🔒 Bank details are restricted. " + ("The student has provided bank details." if get_bank(sid) else "No bank details on file."))
    with t2:
        docs = get_docs(sid)
        if not docs:
            st.info("No documents uploaded.")
        for dtype, d in docs.items():
            st.write(f"**{dtype}** · {DOC_BADGE[doc_state(d)]}")
            c1, c2, c3 = st.columns([1, 2, 1])
            if os.path.exists(d["file_path"]):
                with open(d["file_path"], "rb") as fh:
                    c1.download_button("📎 Download", fh.read(), file_name=os.path.basename(d["file_path"]), key=f"sd{sid}{dtype}")
            rem = c2.text_input("Remarks", key=f"sr{sid}{dtype}", label_visibility="collapsed", placeholder="Remarks (required to reject)")
            b1, b2 = c3.columns(2)
            if b1.button("✅", key=f"sv{sid}{dtype}", help="Mark verified"):
                verify_document(sid, dtype, True, rem, admin)
                st.rerun()
            if b2.button("❌", key=f"sx{sid}{dtype}", help="Reject"):
                if rem.strip():
                    verify_document(sid, dtype, False, rem.strip(), admin)
                    st.rerun()
                else:
                    st.warning("Enter remarks to reject")
    with t3:
        apps = run("SELECT a.reference_no, s.name, a.status, a.submitted_on, a.remarks FROM applications a JOIN scholarships s "
                   "ON s.id=a.scholarship_id WHERE a.user_id=? ORDER BY a.id DESC", (sid,), "all")
        if apps:
            st.dataframe(pd.DataFrame(apps).rename(columns={"reference_no": "Reference", "name": "Scholarship", "status": "Status",
                                                            "submitted_on": "Submitted", "remarks": "Remarks"}),
                         width="stretch", hide_index=True)
        else:
            st.info("No applications yet.")


def review_page():
    require("admin")
    c1, c2 = st.columns([1, 2])
    flt = c1.selectbox("Filter by status", ["All"] + [x for x in STATUSES if x != "Draft"])
    q = c2.text_input("Search student, email, reference or scholarship")
    sql = """SELECT a.*, u.name AS student, u.email, s.name AS scholarship, s.amount FROM applications a
             JOIN users u ON u.id=a.user_id JOIN scholarships s ON s.id=a.scholarship_id WHERE a.status!='Draft'"""
    params = []
    if flt != "All":
        sql += " AND a.status=?"
        params.append(flt)
    if q.strip():
        sql += " AND (u.name LIKE ? OR u.email LIKE ? OR a.reference_no LIKE ? OR s.name LIKE ?)"
        params += [f"%{q.strip()}%"] * 4
    rows = run(sql + " ORDER BY a.id DESC", tuple(params), "all")
    if not rows:
        st.info("No applications found.")
        return
    table = pd.DataFrame([{"Reference": r["reference_no"], "Student": r["student"], "Email": r["email"],
                           "Scholarship": r["scholarship"], "Amount (₹)": r["amount"],
                           "Status": STATUS_ICON.get(r["status"], r["status"]),
                           "Submitted": r["submitted_on"] or r["applied_on"]} for r in rows])
    st.dataframe(table, width="stretch", hide_index=True)
    plain = table.assign(Status=[r["status"] for r in rows])  # no emoji in the exported file
    st.download_button("⬇ Export to CSV", plain.to_csv(index=False).encode("utf-8-sig"),
                       file_name="applications.csv", mime="text/csv")
    with st.expander("⚡ Bulk approve / reject"):
        st.caption("Applies to the applications you pick below (only those still open). Bulk approval does not "
                   "re-check documents, so review them first.")
        ids = st.multiselect("Applications", [r["id"] for r in rows], format_func=lambda i: next(
            f"{r['reference_no']} · {r['student']} → {r['scholarship']}" for r in rows if r["id"] == i), key="bulk_ids")
        brem = st.text_input("Remarks for all selected (mandatory)", key="bulk_rem")
        bc1, bc2 = st.columns(2)
        for col, label, status in ((bc1, "✅ Approve selected", "Approved"), (bc2, "❌ Reject selected", "Rejected")):
            if col.button(label, key=f"bulk_{status}"):
                if not ids or not brem.strip():
                    st.warning("Select at least one application and enter remarks")
                else:
                    done = 0
                    for r in rows:
                        if r["id"] in ids and r["status"] in ("Submitted", "Under Review", "Documents Required"):
                            set_status(r, status, brem.strip(), st.session_state.user["name"])
                            done += 1
                    st.toast(f"{done} application(s) marked {status}")
                    st.rerun()
    pick = st.selectbox("Open application", [r["id"] for r in rows], format_func=lambda i: next(
        f"{r['reference_no']} · {r['student']} → {r['scholarship']} · {r['status']}" for r in rows if r["id"] == i))
    application_detail(next(r for r in rows if r["id"] == pick))


def announcements_page():
    require("admin")
    admin = st.session_state.user["name"]
    st.caption("Send an announcement or an update to students. It appears in their notification centre.")
    students = run("SELECT id,name,email FROM users WHERE role='student' AND active=1 ORDER BY name", fetch="all")
    aud = st.radio("Send to", ["All students", "One student"], horizontal=True)
    target = None
    if aud == "One student":
        if not students:
            st.info("No students registered yet.")
            return
        target = st.selectbox("Student", [x["id"] for x in students],
                              format_func=lambda i: next(f"{x['name']} ({x['email']})" for x in students if x["id"] == i))
    title = st.text_input("Title", max_chars=100)
    msg = st.text_area("Message", max_chars=600)
    if st.button("Send", type="primary"):
        if not (title.strip() and msg.strip()):
            st.warning("Title and message are required")
        else:
            ids = [x["id"] for x in students] if target is None else [target]
            for i in ids:
                notify(i, title.strip(), msg.strip(), "announcement")
            log_activity(admin, "Announcement sent", f"{title.strip()} → {len(ids)} student(s)")
            st.success(f"Sent to {len(ids)} student(s)")


def reports_page():
    require("admin")
    t1, t2 = st.tabs(["📊 Analytics", "🧾 Activity log"])
    with t1:
        apps = run("""SELECT a.status, a.submitted_on, a.applied_on, a.updated_on, s.name AS scholarship, s.amount FROM applications a
                      JOIN scholarships s ON s.id=a.scholarship_id WHERE a.status!='Draft'""", fetch="all")
        if not apps:
            st.info("No applications yet. Analytics will appear after students apply.")
        else:
            df = pd.DataFrame(apps)
            decided = df[df["status"].isin(["Approved", "Rejected"])]
            m = st.columns(4)
            m[0].metric("Applications", len(df))
            m[1].metric("Approval rate", f"{(decided['status'] == 'Approved').mean() * 100:.0f}%" if len(decided) else "-")
            m[2].metric("Rejection rate", f"{(decided['status'] == 'Rejected').mean() * 100:.0f}%" if len(decided) else "-")
            m[3].metric("Pending workload", int(df["status"].isin(["Submitted", "Under Review", "Documents Required"]).sum()))
            l, r = st.columns(2, gap="large")
            with l:
                st.subheader("Applications over time")
                day = pd.to_datetime(df["submitted_on"].fillna(df["applied_on"]).astype(str).str[:10], errors="coerce")
                daily = day.dropna().dt.normalize().value_counts().sort_index()
                end = pd.Timestamp(today())
                first = daily.index.min() if len(daily) else end
                start = min(first, end - pd.Timedelta(days=13))  # always show at least the last 14 days
                full = daily.reindex(pd.date_range(start, end), fill_value=0)  # days with no applications show as 0
                st.bar_chart(full.rename("Applications"), color="#0b2545")
                st.caption(f"{int(full.sum())} application(s) from {start:%d %b %Y} to {end:%d %b %Y}")
            with r:
                st.subheader("Approved amount per scholarship (₹)")
                appr = df[df["status"] == "Approved"].groupby("scholarship")["amount"].sum()
                if len(appr):
                    st.bar_chart(appr, color="#c9a227")
                else:
                    st.caption("No approved applications yet.")
    with t2:
        logs = run("SELECT at AS 'When', actor AS 'Who', action AS 'Action', detail AS 'Detail' FROM activity_log "
                   "ORDER BY id DESC LIMIT 500", fetch="all")
        if logs:
            ldf = pd.DataFrame(logs)
            st.dataframe(ldf, width="stretch", hide_index=True)
            st.download_button("Download log (CSV)", ldf.to_csv(index=False), file_name="activity_log.csv")
        else:
            st.info("No activity recorded yet.")


def admin_accounts_page():
    require("admin")
    me = st.session_state.user
    st.caption("Only an authenticated administrator can create another administrator. Share the temporary password "
               "privately and ask the new admin to change it by clicking their name in the sidebar.")
    admins = run("SELECT id,name,email,active,created_on FROM users WHERE role='admin' ORDER BY id", fetch="all")
    st.dataframe(pd.DataFrame(admins).rename(columns={"id": "ID", "name": "Name", "email": "Email", "active": "Active",
                                                      "created_on": "Created"}), width="stretch", hide_index=True)
    st.subheader("➕ Create administrator account")
    name = st.text_input("Full name", key="na_name")
    email = st.text_input("Email", key="na_email")
    pw = st.text_input("Temporary password", type="password", key="na_pw", help="At least 8 characters with letters and numbers")
    if st.button("Create admin", type="primary"):
        if len(name.strip()) < 2 or not valid_email(email.strip()):
            st.warning("Enter a name and a valid email")
        elif pw_problem(pw):
            st.warning(pw_problem(pw))
        else:
            try:
                create_user(name, email, pw, "admin")
                log_activity(me["name"], "Admin account created", email.strip().lower())
                st.success("Administrator account created")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("This email is already registered")
    others = [a for a in admins if a["id"] != me["id"]]
    if others:
        st.subheader("Activate / deactivate")
        who = st.selectbox("Admin", [a["id"] for a in others],
                           format_func=lambda i: next(f"{a['name']} ({a['email']})" for a in others if a["id"] == i))
        cur = next(a for a in others if a["id"] == who)
        if st.button("Deactivate" if cur["active"] else "Activate"):
            run("UPDATE users SET active=? WHERE id=?", (0 if cur["active"] else 1, who))
            log_activity(me["name"], "Admin " + ("deactivated" if cur["active"] else "activated"), cur["email"])
            st.rerun()


# ------------------------------------------------------------------ Main
def logout():
    st.session_state.user = None
    st.session_state.portal = None
    st.session_state.apply_for = None
    for k in ("show_me", "show_notif", "bank_draft", "synced_for", "welcome", "forgot", "reset_stage", "reset_email", "reset_demo_code"):
        st.session_state.pop(k, None)


def sidebar_identity(user, clickable=True):
    """Brand + avatar + name. Clicking the card opens the profile (student) or account settings (admin)."""
    is_admin = user["role"] == "admin"
    st.sidebar.markdown(f'<div class="sb-brand">🏛️ {esc(PORTAL_NAME)}</div>', unsafe_allow_html=True)
    hint = ("Administrator" if is_admin else "Student") + (" · Account settings" if is_admin and clickable else
                                                         " · View / edit profile" if clickable else "")
    with st.sidebar.container(key="profile_card" if clickable else "profile_static"):
        st.markdown(f'<div class="pcard"><div class="avatar">{esc(initials(user["name"]))}</div>'
                    f'<div class="pname">{esc(user["name"])}</div><div class="prole">{esc(hint)}</div></div>',
                    unsafe_allow_html=True)
        if clickable:
            st.button("Account settings" if is_admin else "Open profile", key="profile_open", on_click=open_me)


def main():
    user = st.session_state.user
    fresh = run("SELECT id,name,email,role FROM users WHERE id=? AND active=1", (user["id"],), "one")
    if not fresh:  # account removed or deactivated while logged in
        logout()
        st.rerun()
    st.session_state.user = user = fresh
    is_admin = user["role"] == "admin"

    if not is_admin and not get_setup(user["id"])[1]:  # guided profile creation (new or unfinished profile)
        sidebar_identity(user, clickable=False)
        st.sidebar.button("Logout", on_click=logout, key="logout")
        hero("Set up your profile", f"Welcome, {user['name']}! Complete these 3 short steps to get matched with scholarships.")
        profile_wizard()
        return

    unread = 0 if is_admin else unread_count(user["id"])
    if is_admin:
        pages = {"Dashboard": admin_dashboard, "Scholarships": scholarships_admin_page, "Students": students_admin_page,
                 "Review Applications": review_page, "Announcements": announcements_page,
                 "Reports & Logs": reports_page, "Admin Accounts": admin_accounts_page}
    else:
        if st.session_state.get("synced_for") != user["id"]:  # matching-scholarship + deadline notifications
            sync_notifications(user["id"])
            st.session_state.synced_for = user["id"]
            unread = unread_count(user["id"])
        pages = {"Dashboard": student_dashboard, "Scholarship Database": database_page,
                 "Recommended Scholarships": recommendations_page, "Compare Scholarships": compare_page,
                 "My Applications": my_applications_page}

    sidebar_identity(user)
    if not is_admin:
        st.sidebar.button(f"🔔 Notifications ({unread})", on_click=goto, args=("Notifications",), key="bell")
    show_me = bool(st.session_state.get("show_me"))
    show_notif = (not is_admin) and bool(st.session_state.get("show_notif"))
    if not show_me and not show_notif and st.session_state.get("nav") not in pages:
        st.session_state.nav = "Dashboard"
    page = st.sidebar.radio("Menu", list(pages), index=None, key="nav", on_change=clear_apply)
    st.sidebar.button("Logout", on_click=logout, key="logout")
    if st.session_state.pop("welcome", False):
        st.toast("Your profile is set up. Welcome to ScholarBridge!", icon="🎉")

    sid = st.session_state.get("apply_for")
    bell = None if is_admin else unread
    if show_me:
        if is_admin:
            hero("Account Settings", f"Signed in as {user['email']}")
            account_page()
        else:
            hero("My Profile", f"{user['name']} · {user['email']}", bell=bell)
            profile_page()
    elif show_notif:
        hero("Notifications", f"Welcome, {user['name']}", bell=bell)
        notifications_page()
    elif sid and not is_admin:
        hero("Scholarship Application", f"Welcome, {user['name']}", bell=bell)
        application_page(sid)
    else:
        hero(page, f"Welcome, {user['name']}", bell=bell)
        pages[page]()


def run_app():
    st.set_page_config(page_title=PORTAL_NAME, page_icon="🎓", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    init_db()
    st.session_state.setdefault("user", None)
    st.session_state.setdefault("portal", None)
    st.session_state.setdefault("apply_for", None)

    if st.session_state.user:
        main()
    elif st.session_state.portal:
        auth_page(st.session_state.portal)
    else:
        landing()


if __name__ == "__main__":  # `streamlit run` executes the script as __main__; tests import it without running the UI
    run_app()