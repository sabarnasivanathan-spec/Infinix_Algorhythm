import streamlit as st
import sqlite3
import hashlib
import os
import datetime
import pandas as pd

# ------------------------------------------------------------------ CONFIG
COLLEGE_NAME = "MIT Madras"            # change to your college name
PORTAL_NAME = "Scholarship Management Portal"
ADMIN_CODE = "INFINIX26"               # needed to register as admin
DB = "scholarship.db"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

CATS = ["General", "OBC", "SC", "ST", "EWS"]
COURSES = ["Any", "B.Tech", "B.E", "B.Sc", "B.Com", "Other"]
PROFILE_COURSES = [c for c in COURSES if c != "Any"]
GENDERS = ["Male", "Female", "Other"]
FILE_TYPES = ["pdf", "png", "jpg", "jpeg"]
DOCS = {  # doc type -> (icon, kind of detail we ask for)
    "Income Certificate": ("💰", "income"),
    "Community Certificate": ("📜", "category"),
    "Birth Certificate": ("🎂", "dob"),
    "Aadhaar Card": ("🪪", "aadhaar"),
}
STATUS_ICON = {"Pending": "🟡 Pending", "Approved": "🟢 Approved", "Rejected": "🔴 Rejected"}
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

# ------------------------------------------------------------------ STYLE
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Merriweather:wght@700&family=Source+Sans+3:wght@400;600;700&display=swap');
html, body, [class*="css"] {font-family:'Source Sans 3','Segoe UI',sans-serif;}
#MainMenu, footer, .stDeployButton {visibility:hidden; display:none;}
.block-container {padding-top:1.4rem; max-width:1150px;}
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
.amount {text-align:right; font-size:1.5rem; font-weight:700; color:#0b2545; font-family:'Merriweather',Georgia,serif;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#0b2545,#13315c);}
[data-testid="stSidebar"] * {color:#fff !important;}
[data-testid="stMetric"] {background:#fff; border:1px solid #e3e8ef; border-left:4px solid #c9a227; padding:12px 16px; border-radius:10px;}
[data-testid="stMetric"] * {color:#0b2545 !important;}
.stButton > button[kind="primary"] {background:#0b2545; border:1px solid #c9a227; color:#fff;}
.stButton > button[kind="primary"]:hover {background:#c9a227; color:#0b2545; border-color:#0b2545;}
</style>"""


def hero(title, sub=""):
    st.markdown(f'<div class="topbar">🏛️ {COLLEGE_NAME.upper()} &nbsp;|&nbsp; OFFICE OF STUDENT WELFARE</div>'
                f'<div class="hero"><h1>{title}</h1><p>{sub}</p></div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ DB
def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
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


def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()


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
    """)
    cols = [r[1] for r in c.execute("PRAGMA table_info(scholarships)")]
    if "required_docs" not in cols:  # migrate older databases
        c.execute("ALTER TABLE scholarships ADD COLUMN required_docs TEXT DEFAULT ''")
        c.execute("UPDATE scholarships SET required_docs='Income Certificate,Aadhaar Card'")
    if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        c.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                  ("Admin", "admin@demo.com", hash_pw("admin123"), "admin"))
    if c.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0] == 0:
        c.executemany("INSERT INTO scholarships(name,provider,amount,min_cgpa,max_income,categories,course,"
                      "deadline,required_docs) VALUES(?,?,?,?,?,?,?,?,?)", SAMPLES)
    c.commit()
    c.close()


# ------------------------------------------------------------------ Eligibility + documents
def check_eligibility(p, s):
    reasons = []
    if p["cgpa"] < s["min_cgpa"]:
        reasons.append(f"CGPA {p['cgpa']} is below the required {s['min_cgpa']}")
    if p["income"] > s["max_income"]:
        reasons.append(f"Family income ₹{p['income']:,} is above the limit ₹{s['max_income']:,}")
    if p["category"] not in s["categories"].split(","):
        reasons.append(f"Category {p['category']} is not eligible (open to: {s['categories'].replace(',', ', ')})")
    if s["course"] != "Any" and s["course"] != p["course"]:
        reasons.append(f"Only for {s['course']} students (you are in {p['course']})")
    try:
        if datetime.date.fromisoformat(s["deadline"]) < datetime.date.today():
            reasons.append("Application deadline has passed")
    except ValueError:
        pass
    return len(reasons) == 0, reasons


def get_profile(uid):
    return run("SELECT * FROM profiles WHERE user_id=?", (uid,), "one")


def get_docs(uid):
    return {d["doc_type"]: d for d in run("SELECT * FROM documents WHERE user_id=?", (uid,), "all")}


def save_one_doc(uid, dtype, f, detail=""):
    slug = dtype.lower().replace(" ", "_")
    path = os.path.join(UPLOAD_DIR, f"{uid}_{slug}_{os.path.basename(f.name)}")
    with open(path, "wb") as out:
        out.write(f.getbuffer())
    run("INSERT OR REPLACE INTO documents(user_id,doc_type,file_path,detail) VALUES(?,?,?,?)",
        (uid, dtype, path, str(detail)))


def save_documents(uid, inputs):
    n = 0
    for dtype, (f, detail) in inputs.items():
        if f is not None:
            save_one_doc(uid, dtype, f, detail)
            n += 1
        elif run("SELECT 1 FROM documents WHERE user_id=? AND doc_type=?", (uid, dtype), "one"):
            run("UPDATE documents SET detail=? WHERE user_id=? AND doc_type=?", (str(detail), uid, dtype))
    return n


def autofill_profile(uid):
    docs = get_docs(uid)
    p = get_profile(uid) or {"user_id": uid, "cgpa": 0.0, "income": 0, "category": "General",
                             "course": "B.Tech", "year": 1, "gender": "Male"}
    changed = []
    d = docs.get("Income Certificate")
    if d and d["detail"]:
        p["income"] = int(float(d["detail"]))
        changed.append("family income")
    d = docs.get("Community Certificate")
    if d and d["detail"] in CATS:
        p["category"] = d["detail"]
        changed.append("category")
    run("INSERT OR REPLACE INTO profiles VALUES(?,?,?,?,?,?,?)",
        (uid, p["cgpa"], p["income"], p["category"], p["course"], p["year"], p["gender"]))
    return changed


def doc_inputs(prefix, existing=None):
    """Renders the 4 document cards; returns {doc_type: (file, detail)}."""
    existing = existing or {}
    out = {}
    cols = st.columns(2)
    for i, (dtype, (icon, kind)) in enumerate(DOCS.items()):
        ex = existing.get(dtype)
        with cols[i % 2].container(border=True):
            st.markdown(f"**{icon} {dtype}**")
            st.caption(f"✅ On file: {os.path.basename(ex['file_path'])}" if ex else "Not uploaded yet")
            f = st.file_uploader("File", type=FILE_TYPES, key=f"{prefix}_f{i}", label_visibility="collapsed")
            old = ex["detail"] if ex else ""
            if kind == "income":
                detail = st.number_input("Annual income as per certificate (₹)", 0, 10000000,
                                         int(float(old)) if old else 0, 10000, key=f"{prefix}_d{i}")
            elif kind == "category":
                detail = st.selectbox("Community as per certificate", CATS,
                                      index=CATS.index(old) if old in CATS else 0, key=f"{prefix}_d{i}")
            elif kind == "dob":
                try:
                    dv = datetime.date.fromisoformat(old)
                except ValueError:
                    dv = datetime.date(2005, 1, 1)
                detail = st.date_input("Date of birth", dv, min_value=datetime.date(1985, 1, 1),
                                       max_value=datetime.date.today(), key=f"{prefix}_d{i}")
            else:
                raw = st.text_input("Last 4 digits of Aadhaar (never enter the full number)", old,
                                    max_chars=4, key=f"{prefix}_d{i}")
                detail = raw if raw.isdigit() and len(raw) == 4 else ""
            out[dtype] = (f, detail)
    return out


# ------------------------------------------------------------------ Landing + auth
def landing():
    hero(PORTAL_NAME, "Discover scholarships you qualify for, apply online and track every application in one place.")
    st.subheader("Select your portal")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="role-card"><div style="font-size:2.6rem">🎓</div><h3>Student Portal</h3>'
                    '<p>Create your profile, upload documents, check eligibility, get recommendations '
                    'and track your applications.</p></div>', unsafe_allow_html=True)
        if st.button("Continue as Student", key="p_s", type="primary", width="stretch"):
            st.session_state.portal = "student"
            st.rerun()
    with c2:
        st.markdown('<div class="role-card"><div style="font-size:2.6rem">🛡️</div><h3>Administrator Portal</h3>'
                    '<p>Manage scholarship schemes, review applications and verify documents, '
                    'then approve or reject.</p></div>', unsafe_allow_html=True)
        if st.button("Continue as Administrator", key="p_a", type="primary", width="stretch"):
            st.session_state.portal = "admin"
            st.rerun()
    st.caption("Demo admin: admin@demo.com / admin123")


def auth_page(role):
    label = "Student" if role == "student" else "Administrator"
    hero(f"{label} Portal", "Sign in to continue, or create a new account.")
    if st.button("← Change portal"):
        st.session_state.portal = None
        st.rerun()
    t1, t2 = st.tabs([f"🔑 {label} Login", f"📝 {label} Registration"])
    with t1:
        email = st.text_input("Email", key=f"le_{role}")
        pw = st.text_input("Password", type="password", key=f"lp_{role}")
        if st.button("Login", key=f"lb_{role}", type="primary"):
            u = run("SELECT * FROM users WHERE email=? AND password_hash=? AND role=?",
                    (email.strip().lower(), hash_pw(pw), role), "one")
            if u:
                st.session_state.user = u
                st.rerun()
            else:
                st.error(f"Invalid credentials, or this is not a {label.lower()} account.")
    with t2:
        name = st.text_input("Full name", key=f"rn_{role}")
        email = st.text_input("Email", key=f"re_{role}")
        c1, c2 = st.columns(2)
        pw = c1.text_input("Password", type="password", key=f"rp_{role}")
        pw2 = c2.text_input("Confirm password", type="password", key=f"rc_{role}")
        code, inputs = "", {}
        if role == "admin":
            code = st.text_input("Admin access code", type="password", key="rcode")
        else:
            with st.expander("📎 Upload your documents now (optional - you can also do it later)"):
                st.caption("Add any or all documents at once. Details you enter here auto-fill your profile.")
                inputs = doc_inputs("reg")
        if st.button("Create account", key=f"rb_{role}", type="primary"):
            if not (name.strip() and email.strip() and pw):
                st.warning("Please fill all required fields")
            elif pw != pw2:
                st.warning("Passwords do not match")
            elif len(pw) < 4:
                st.warning("Password must be at least 4 characters")
            elif role == "admin" and code != ADMIN_CODE:
                st.error("Invalid admin access code")
            else:
                try:
                    uid = run("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                              (name.strip(), email.strip().lower(), hash_pw(pw), role))
                    if role == "student" and save_documents(uid, inputs):
                        autofill_profile(uid)
                    st.success("Account created! Please log in from the Login tab.")
                except sqlite3.IntegrityError:
                    st.error("This email is already registered")


# ------------------------------------------------------------------ Student pages
def profile_page():
    uid = st.session_state.user["id"]
    p = get_profile(uid) or {}
    docs = get_docs(uid)
    pct = (50 if p and p["cgpa"] > 0 else 0) + 12.5 * len(docs)
    st.progress(min(pct, 100) / 100, text=f"Profile completeness: {int(pct)}%  (profile + {len(docs)}/4 documents)")
    if docs and st.button("✨ Auto-fill from my documents"):
        ch = autofill_profile(uid)
        st.success(f"Updated: {', '.join(ch)}" if ch else "No details found in your documents to auto-fill.")
        st.rerun()
    p = get_profile(uid) or {}
    c1, c2 = st.columns(2)
    with c1:
        cgpa = st.number_input("CGPA (out of 10)", 0.0, 10.0, float(p.get("cgpa", 0.0)), 0.1)
        income = st.number_input("Annual family income (₹)", 0, 10000000, int(p.get("income", 0)), 10000)
        category = st.selectbox("Category", CATS, index=CATS.index(p["category"]) if p.get("category") in CATS else 0)
    with c2:
        course = st.selectbox("Course", PROFILE_COURSES,
                              index=PROFILE_COURSES.index(p["course"]) if p.get("course") in PROFILE_COURSES else 0)
        year = st.selectbox("Year", [1, 2, 3, 4], index=int(p.get("year", 1)) - 1)
        gender = st.selectbox("Gender", GENDERS, index=GENDERS.index(p["gender"]) if p.get("gender") in GENDERS else 0)
    if st.button("Save profile", type="primary"):
        run("INSERT OR REPLACE INTO profiles VALUES(?,?,?,?,?,?,?)",
            (uid, cgpa, income, category, course, year, gender))
        st.success("Profile saved. Open Recommended Scholarships to see your matches.")


def documents_page():
    st.caption("Upload all documents at once, or add them one by one. They are reused for every application.")
    uid = st.session_state.user["id"]
    inputs = doc_inputs("vault", get_docs(uid))
    if st.button("Save documents", type="primary"):
        n = save_documents(uid, inputs)
        st.success(f"{n} document(s) uploaded, details updated.")
        st.rerun()
    st.info("Tip: after saving, use **Profile → Auto-fill from my documents** to fill income and category.")


def chips(items, have=None):
    if have is None:
        return "".join(f'<span class="chip">{i}</span>' for i in items)
    return "".join(f'<span class="chip {"ok" if i in have else "no"}">{"✅" if i in have else "❌"} {i}</span>' for i in items)


def recommendations_page():
    uid = st.session_state.user["id"]
    p = get_profile(uid)
    if not (p and p["cgpa"] > 0):
        st.warning("Please complete your profile first (CGPA must be above 0).")
        return
    docs = get_docs(uid)
    applied = {a["scholarship_id"]: a for a in run("SELECT * FROM applications WHERE user_id=?", (uid,), "all")}
    eligible, not_eligible = [], []
    for s in run("SELECT * FROM scholarships", fetch="all"):
        ok, reasons = check_eligibility(p, s)
        (eligible if ok else not_eligible).append((s, reasons))
    eligible.sort(key=lambda x: x[0]["amount"], reverse=True)

    m1, m2, m3 = st.columns(3)
    m1.metric("Eligible scholarships", len(eligible))
    m2.metric("Not eligible", len(not_eligible))
    m3.metric("Total value you qualify for", f"₹{sum(s['amount'] for s, _ in eligible):,}")
    only_ready = st.checkbox("Show only scholarships I can apply to right now (all required documents uploaded)")

    t1, t2 = st.tabs([f"✅ Eligible ({len(eligible)})", f"❌ Not eligible ({len(not_eligible)})"])
    with t1:
        for s, _ in eligible:
            req = [d for d in (s["required_docs"] or "").split(",") if d]
            missing = [d for d in req if d not in docs]
            if only_ready and missing:
                continue
            days = (datetime.date.fromisoformat(s["deadline"]) - datetime.date.today()).days
            with st.container(border=True):
                a, b = st.columns([3, 1])
                a.markdown(f"### {s['name']}")
                a.caption(f"{s['provider']}  •  Deadline {s['deadline']} ({days} days left)")
                b.markdown(f'<div class="amount">₹{s["amount"]:,}</div>', unsafe_allow_html=True)
                st.markdown(chips([f"CGPA ≥ {s['min_cgpa']}", f"Income ≤ ₹{s['max_income']:,}",
                                   f"Course: {s['course']}"] + s["categories"].split(",")), unsafe_allow_html=True)
                if req:
                    st.markdown("**Documents:** " + chips(req, set(docs)), unsafe_allow_html=True)
                if s["id"] in applied:
                    st.success(f"Applied - {STATUS_ICON.get(applied[s['id']]['status'])}")
                else:
                    with st.expander("Apply for this scholarship"):
                        ups = {d: st.file_uploader(f"Upload missing: {d}", type=FILE_TYPES, key=f"m{s['id']}_{d}")
                               for d in missing}
                        if st.button("Submit application", key=f"ap{s['id']}", type="primary"):
                            for d, f in ups.items():
                                if f is not None:
                                    save_one_doc(uid, d, f)
                            docs2 = get_docs(uid)
                            still = [d for d in req if d not in docs2]
                            if still:
                                st.warning("Still missing: " + ", ".join(still))
                            else:
                                run("INSERT INTO applications(user_id,scholarship_id,document_path) VALUES(?,?,?)",
                                    (uid, s["id"], ";".join(docs2[d]["file_path"] for d in req)))
                                st.rerun()
    with t2:
        for s, reasons in not_eligible:
            with st.expander(f"{s['name']} - ₹{s['amount']:,}"):
                st.write(f"**Provider:** {s['provider']}")
                for r in reasons:
                    st.write(f"❌ {r}")


def my_applications_page():
    uid = st.session_state.user["id"]
    rows = run("""SELECT a.id, s.name AS scholarship, s.amount, a.status, a.remarks, a.applied_on
                  FROM applications a JOIN scholarships s ON s.id=a.scholarship_id
                  WHERE a.user_id=? ORDER BY a.id DESC""", (uid,), "all")
    if not rows:
        st.info("You haven't applied to any scholarship yet.")
        return
    df = pd.DataFrame(rows)
    df["status"] = df["status"].map(lambda x: STATUS_ICON.get(x, x))
    df["remarks"] = df["remarks"].fillna("")
    df.columns = ["App ID", "Scholarship", "Amount (₹)", "Status", "Admin remarks", "Applied on"]
    st.dataframe(df, width="stretch", hide_index=True)


# ------------------------------------------------------------------ Admin pages
def scholarship_form(prefix, s=None):
    s = s or {}
    name = st.text_input("Name", s.get("name", ""), key=f"{prefix}_name")
    provider = st.text_input("Provider", s.get("provider", ""), key=f"{prefix}_prov")
    amount = st.number_input("Amount (₹)", 0, 1000000, int(s.get("amount", 10000)), 1000, key=f"{prefix}_amt")
    min_cgpa = st.number_input("Minimum CGPA", 0.0, 10.0, float(s.get("min_cgpa", 6.0)), 0.1, key=f"{prefix}_cgpa")
    max_inc = st.number_input("Max family income (₹)", 0, 10000000, int(s.get("max_income", 300000)), 10000,
                              key=f"{prefix}_inc")
    cats = st.multiselect("Eligible categories", CATS, default=s["categories"].split(",") if s.get("categories") else CATS,
                          key=f"{prefix}_cats")
    course = st.selectbox("Course", COURSES, index=COURSES.index(s["course"]) if s.get("course") in COURSES else 0,
                          key=f"{prefix}_course")
    dl = datetime.date.fromisoformat(s["deadline"]) if s.get("deadline") else datetime.date.today()
    deadline = st.date_input("Deadline", dl, key=f"{prefix}_dl")
    req = st.multiselect("Required documents", list(DOCS), key=f"{prefix}_req",
                         default=[d for d in (s.get("required_docs") or "").split(",") if d in DOCS])
    return (name, provider, amount, min_cgpa, max_inc, ",".join(cats), course, str(deadline), ",".join(req))


def scholarships_admin_page():
    with st.expander("➕ Add new scholarship"):
        data = scholarship_form("new")
        if st.button("Add scholarship", type="primary"):
            if not data[0].strip() or not data[5]:
                st.warning("Name and at least one category are required")
            else:
                run("INSERT INTO scholarships(name,provider,amount,min_cgpa,max_income,categories,course,deadline,"
                    "required_docs) VALUES(?,?,?,?,?,?,?,?,?)", data)
                st.rerun()
    rows = run("SELECT * FROM scholarships ORDER BY id DESC", fetch="all")
    st.subheader(f"All scholarships ({len(rows)})")
    for s in rows:
        with st.expander(f"{s['name']} - ₹{s['amount']:,} (deadline {s['deadline']})"):
            data = scholarship_form(f"e{s['id']}", s)
            c1, c2 = st.columns(2)
            if c1.button("Update", key=f"u{s['id']}", type="primary"):
                run("UPDATE scholarships SET name=?,provider=?,amount=?,min_cgpa=?,max_income=?,categories=?,"
                    "course=?,deadline=?,required_docs=? WHERE id=?", data + (s["id"],))
                st.rerun()
            if c2.button("Delete", key=f"d{s['id']}"):
                run("DELETE FROM applications WHERE scholarship_id=?", (s["id"],))
                run("DELETE FROM scholarships WHERE id=?", (s["id"],))
                st.rerun()


def review_page():
    flt = st.selectbox("Filter by status", ["All", "Pending", "Approved", "Rejected"])
    sql = """SELECT a.*, u.name AS student, u.email, s.name AS scholarship, s.amount FROM applications a
             JOIN users u ON u.id=a.user_id JOIN scholarships s ON s.id=a.scholarship_id"""
    rows = run(sql + (" WHERE a.status=?" if flt != "All" else "") + " ORDER BY a.id DESC",
               (flt,) if flt != "All" else (), "all")
    if not rows:
        st.info("No applications found.")
        return
    for a in rows:
        with st.expander(f"#{a['id']} {a['student']} → {a['scholarship']} | {STATUS_ICON.get(a['status'])}"):
            st.write(f"**Student:** {a['student']} ({a['email']})  |  **Scholarship:** {a['scholarship']} (₹{a['amount']:,})")
            st.write(f"**Applied on:** {a['applied_on']}")
            p = get_profile(a["user_id"])
            if p:
                ok, _ = check_eligibility(p, run("SELECT * FROM scholarships WHERE id=?", (a["scholarship_id"],), "one"))
                st.write(f"**Profile:** CGPA {p['cgpa']}, income ₹{p['income']:,}, {p['category']}, {p['course']} "
                         f"year {p['year']} → {'✅ meets criteria' if ok else '⚠️ does not meet criteria'}")
            for i, path in enumerate([x for x in (a["document_path"] or "").split(";") if x]):
                if os.path.exists(path):
                    with open(path, "rb") as f:
                        st.download_button(f"📎 {os.path.basename(path)}", f.read(),
                                           file_name=os.path.basename(path), key=f"dl{a['id']}_{i}")
            remarks = st.text_input("Remarks", a["remarks"] or "", key=f"rm{a['id']}")
            c1, c2 = st.columns(2)
            if c1.button("✅ Approve", key=f"ok{a['id']}"):
                run("UPDATE applications SET status='Approved', remarks=? WHERE id=?", (remarks, a["id"]))
                st.rerun()
            if c2.button("❌ Reject", key=f"no{a['id']}"):
                run("UPDATE applications SET status='Rejected', remarks=? WHERE id=?", (remarks, a["id"]))
                st.rerun()


def dashboard_page():
    students = run("SELECT COUNT(*) AS n FROM users WHERE role='student'", fetch="one")["n"]
    schol = run("SELECT COUNT(*) AS n FROM scholarships", fetch="one")["n"]
    counts = {r["status"]: r["n"] for r in run("SELECT status, COUNT(*) AS n FROM applications GROUP BY status", fetch="all")}
    val = run("""SELECT COALESCE(SUM(s.amount),0) AS t FROM applications a JOIN scholarships s
                 ON s.id=a.scholarship_id WHERE a.status='Approved'""", fetch="one")["t"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Students", students)
    c2.metric("Scholarships", schol)
    c3.metric("Applications", sum(counts.values()))
    c4.metric("Approved value", f"₹{val:,}")
    st.subheader("Applications by status")
    if counts:
        st.bar_chart(pd.DataFrame({"Count": counts}))
    else:
        st.info("No applications yet.")


# ------------------------------------------------------------------ Main
def main():
    user = st.session_state.user
    st.sidebar.markdown(f"### 🏛️ {COLLEGE_NAME}")
    st.sidebar.write(f"**{user['name']}**  \n{user['role'].title()}")
    if user["role"] == "admin":
        pages = {"Dashboard": dashboard_page, "Scholarships": scholarships_admin_page,
                 "Review Applications": review_page}
    else:
        pages = {"Profile": profile_page, "My Documents": documents_page,
                 "Recommended Scholarships": recommendations_page, "My Applications": my_applications_page}
    page = st.sidebar.radio("Menu", list(pages))
    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.session_state.portal = None
        st.rerun()
    hero(page, f"Welcome, {user['name']}")
    pages[page]()


st.set_page_config(page_title=f"{COLLEGE_NAME} Scholarship Portal", page_icon="🎓", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
init_db()
st.session_state.setdefault("user", None)
st.session_state.setdefault("portal", None)

if st.session_state.user:
    main()
elif st.session_state.portal:
    auth_page(st.session_state.portal)
else:
    landing()