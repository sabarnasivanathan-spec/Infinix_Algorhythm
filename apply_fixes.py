"""
Applies all ScholarBridge fixes to your Streamlit app file.

Usage:   python apply_fixes.py app.py
Result:  app.py is updated, the original is saved as app.py.bak
Safety:  every change is anchored on exact existing code. If ANY anchor is not
         found exactly once, or the result has a syntax error, NOTHING is written.
"""
import ast
import shutil
import sys

R = []


def rep(name, old, new):
    R.append((name, old, new))


# ---------------------------------------------------------------- config / constants
rep("config", r'''DB = "scholarship.db"
UPLOAD_DIR = "uploads"''', r'''DB = os.getenv("SCHOLAR_DB", "scholarship.db")
UPLOAD_DIR = os.getenv("SCHOLAR_UPLOADS", "uploads")
# DEMO_MODE=1 (default): sample scholarships, demo admin login hint and on-screen reset codes.
# For real use set DEMO_MODE=0, ADMIN_EMAIL, ADMIN_PASSWORD and the SMTP_* values in .env
DEMO_MODE = os.getenv("DEMO_MODE", "1") == "1"''')

rep("constants", r'''VERIF = ["Verified", "Pending Verification", "Unverified"]''',
    r'''VERIF = ["Verified", "Pending Verification", "Unverified"]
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
EMAIL_KINDS = ("application", "status", "document", "decision", "announcement")''')

rep("statuses", r'''STATUSES = ["Draft", "Submitted", "Under Review", "Documents Required", "Approved", "Rejected"]''',
    r'''STATUSES = ["Draft", "Submitted", "Under Review", "Documents Required", "Approved", "Rejected", "Withdrawn"]''')

rep("status icon", r'''"Rejected": "🔴 Rejected", "Pending": "🟡 Pending"}''',
    r'''"Rejected": "🔴 Rejected", "Withdrawn": "⚫ Withdrawn", "Pending": "🟡 Pending"}''')

rep("sch migrations", r'''    ("needs_bank", "INTEGER DEFAULT 0"), ("description", "TEXT DEFAULT ''"),
]''', r'''    ("needs_bank", "INTEGER DEFAULT 0"), ("description", "TEXT DEFAULT ''"),
]
# extra eligibility rules (kept separate so adding them never re-seeds the demo scholarships)
RESTRICT_MIGRATIONS = [("gender_req", "TEXT DEFAULT 'Any'"), ("disability_req", "TEXT DEFAULT 'Any'"),
                       ("states", "TEXT DEFAULT ''")]''')

# ---------------------------------------------------------------- DB
rep("conn", r'''def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c''', r'''def conn():
    c = sqlite3.connect(DB, timeout=30)  # wait instead of failing when another session is writing
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        c.execute("PRAGMA journal_mode=WAL")  # readers do not block the writer
    except sqlite3.DatabaseError:
        pass
    return c''')

rep("init_db extras", r'''    c.execute("UPDATE users SET created_on=datetime('now') WHERE created_on IS NULL")''',
    r'''    for col, ddl in RESTRICT_MIGRATIONS:
        add_col(c, "scholarships", col, ddl)
    c.execute("CREATE TABLE IF NOT EXISTS login_attempts(email TEXT PRIMARY KEY, fails INTEGER DEFAULT 0, "
              "locked_until REAL DEFAULT 0)")
    c.execute("UPDATE users SET created_on=datetime('now') WHERE created_on IS NULL")''')

rep("admin bootstrap", r'''    if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
        c.execute("INSERT INTO users(name,email,password_hash,role,created_on) VALUES(?,?,?,?,?)",
                  ("Admin", "admin@demo.com", hash_pw("admin123"), "admin", now()))
    if c.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0] == 0:''',
    r'''    if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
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
    if DEMO_MODE and c.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0] == 0:''')

# ---------------------------------------------------------------- login throttling (stored in the database)
rep("throttle helpers", r'''def require(role):''', r'''LOGIN_MAX_FAILS = 5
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


def require(role):''')

rep("login pre-check", r'''        wait = int(st.session_state.get("lock_until", 0) - time.time())
        if wait > 0:
            st.error(f"Too many failed attempts. Try again in {wait} seconds.")
            return
        if not valid_email(email.strip()) or not pw:
            st.warning("Please enter a valid email and your password")
            return''', r'''        if not valid_email(email.strip()) or not pw:
            st.warning("Please enter a valid email and your password")
            return
        lk = f"{role}:{email.strip().lower()}"
        wait = login_locked(lk)
        if wait > 0:
            st.error(f"Too many failed attempts. Try again in {wait // 60 + 1} minute(s).")
            return''')

rep("login success", r'''            st.session_state.fails = 0
            st.session_state.user = {k: u[k] for k in ("id", "name", "email", "role")}''',
    r'''            login_ok(lk)
            st.session_state.user = {k: u[k] for k in ("id", "name", "email", "role")}''')

rep("login failure", r'''            st.session_state.fails = st.session_state.get("fails", 0) + 1
            if st.session_state.fails >= 5:
                st.session_state.lock_until = time.time() + 60
                st.session_state.fails = 0
''', r'''            login_failed(lk)
''')

rep("reset clears lock", r'''                    st.session_state.fails = 0
                    st.session_state.pop("lock_until", None)''',
    r'''                    login_ok(f"{role}:{email}")''')

# ---------------------------------------------------------------- password reset code only in demo mode
rep("reset code demo only", r'''    return "sent", code''', r'''    return "sent", (code if DEMO_MODE else None)''')

rep("reset no smtp warning", r'''        demo = st.session_state.get("reset_demo_code")
        if demo:''', r'''        demo = st.session_state.get("reset_demo_code")
        if not demo and not smtp_configured():
            st.warning("E-mail is not configured on this server, so no code could be delivered. "
                       "Please contact the administrator.")
        if demo:''')

rep("landing caption", r'''    st.caption("Demo admin: admin@demo.com / admin123  (change this password before real use)")''',
    r'''    if DEMO_MODE:
        st.caption("Demo admin: admin@demo.com / admin123  (set DEMO_MODE=0 and ADMIN_* in .env before real use)")''')

# ---------------------------------------------------------------- e-mail notifications
rep("notify email", r'''    run("INSERT OR IGNORE INTO notifications(user_id,title,message,kind,created_on,ref_key) VALUES(?,?,?,?,?,?)",
        (uid, title, msg, kind, now(), ref))''', r'''    run("INSERT OR IGNORE INTO notifications(user_id,title,message,kind,created_on,ref_key) VALUES(?,?,?,?,?,?)",
        (uid, title, msg, kind, now(), ref))
    if ref is None and kind in EMAIL_KINDS and smtp_configured():  # also e-mail the important ones (best effort)
        u = run("SELECT email FROM users WHERE id=?", (uid,), "one")
        if u:
            send_email(u["email"], f"{PORTAL_NAME}: {title}", msg)''')

# ---------------------------------------------------------------- eligibility: gender / disability / state
rep("evaluate rules", r'''    dl = days_left(s["deadline"])
    if dl is not None and dl < 0:
        unmet.append("Application deadline has passed")''', r'''    g_req = s.get("gender_req") or "Any"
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
        unmet.append("Application deadline has passed")''')

# ---------------------------------------------------------------- uploads: check real file content
rep("upload magic bytes", r'''        raise ValueError(f"File is larger than {MAX_FILE_MB} MB")
    slug =''', r'''        raise ValueError(f"File is larger than {MAX_FILE_MB} MB")
    sigs = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
    if not bytes(f.getbuffer()[:8]).startswith(sigs[ext]):  # the content must match the extension
        raise ValueError("The file content does not match its type. Upload a genuine PDF, PNG or JPG file")
    slug =''')

# ---------------------------------------------------------------- profile: state of domicile
rep("personal form domicile", r'''    disability = c1.selectbox("Disability status", DISABILITY, index=idx(DISABILITY, g("disability")), key=f"{pre}_dis")''',
    r'''    disability = c1.selectbox("Disability status", DISABILITY, index=idx(DISABILITY, g("disability")), key=f"{pre}_dis")
    domicile = c2.selectbox("State of domicile (optional)", STATES, index=pick(STATES, g("domicile")),
                            placeholder="Select state", key=f"{pre}_dom")''')

rep("personal values", r'''"income": income, "category": category, "disability": disability}''',
    r'''"income": income, "category": category, "disability": disability, "domicile": domicile}''')

rep("save personal", r'''                 cgpa=v["cgpa"], income=v["income"], category=v["category"], disability=v["disability"])''',
    r'''                 cgpa=v["cgpa"], income=v["income"], category=v["category"], disability=v["disability"],
                 domicile=v.get("domicile"))''')

# ---------------------------------------------------------------- scholarship cards
rep("restriction chips", r'''def label_chip(s):''', r'''def restriction_chips(s):
    out = []
    if (s.get("gender_req") or "Any") != "Any":
        out.append(f"Gender: {s['gender_req']}")
    if (s.get("disability_req") or "Any") != "Any":
        out.append("Persons with disability")
    sts = [x for x in (s.get("states") or "").split(",") if x]
    if sts:
        out.append("States: " + ", ".join(sts[:3]) + ("…" if len(sts) > 3 else ""))
    return out


def label_chip(s):''')

rep("card chips", r'''f"Level: {s['edu_level']}"] + s["categories"].split(",")), unsafe_allow_html=True)''',
    r'''f"Level: {s['edu_level']}"] + restriction_chips(s) + s["categories"].split(",")),
            unsafe_allow_html=True)''')

rep("card applied", r'''        if app and app["status"] not in ("Draft", "Documents Required"):
            c1.success(''', r'''        if app and app["status"] not in ("Draft", "Documents Required") + REAPPLY:
            c1.success(''')

rep("card label", r'''            lbl = ("Continue draft" if app and app["status"] == "Draft" else
                   "Make corrections & resubmit" if app else "Apply now")''',
    r'''            lbl = ("Continue draft" if app and app["status"] == "Draft" else
                   "Apply again" if app and app["status"] in REAPPLY else
                   "Make corrections & resubmit" if app else "Apply now")''')

# ---------------------------------------------------------------- navigation: notifications only via the bell
rep("open_me", r'''    st.session_state.show_me = True
    st.session_state.apply_for = None
    st.session_state.nav = None''', r'''    st.session_state.show_me = True
    st.session_state.show_notif = False
    st.session_state.apply_for = None
    st.session_state.nav = None''')

rep("goto", r'''    if page == "Profile":
        open_me()
    else:
        st.session_state.show_me = False
        st.session_state.nav = page''', r'''    if page == "Profile":
        open_me()
    elif page == "Notifications":  # opened from the bell / dashboard, not from the menu list
        st.session_state.show_me = False
        st.session_state.show_notif = True
        st.session_state.nav = None
    else:
        st.session_state.show_me = False
        st.session_state.show_notif = False
        st.session_state.nav = page''')

rep("start_apply", r'''    st.session_state.show_me = False
    st.session_state.apply_for = sid''', r'''    st.session_state.show_me = False
    st.session_state.show_notif = False
    st.session_state.apply_for = sid''')

rep("clear_apply", r'''def clear_apply():
    st.session_state.apply_for = None
    st.session_state.show_me = False''', r'''def clear_apply():
    st.session_state.apply_for = None
    st.session_state.show_me = False
    st.session_state.show_notif = False''')

rep("logout keys", r'''for k in ("show_me", "bank_draft", "synced_for",''', r'''for k in ("show_me", "show_notif", "bank_draft", "synced_for",''')

rep("student pages", r'''                 "My Applications": my_applications_page, "Notifications": notifications_page}''',
    r'''                 "My Applications": my_applications_page}''')

rep("menu logic", r'''    show_me = bool(st.session_state.get("show_me"))
    if not show_me and st.session_state.get("nav") not in pages:
        st.session_state.nav = "Dashboard"
    page = st.sidebar.radio("Menu", list(pages), index=None, key="nav", on_change=clear_apply,
                            format_func=lambda k: f"{k} ({unread})" if k == "Notifications" and unread else k)''',
    r'''    show_me = bool(st.session_state.get("show_me"))
    show_notif = (not is_admin) and bool(st.session_state.get("show_notif"))
    if not show_me and not show_notif and st.session_state.get("nav") not in pages:
        st.session_state.nav = "Dashboard"
    page = st.sidebar.radio("Menu", list(pages), index=None, key="nav", on_change=clear_apply)''')

rep("render notifications", r'''    elif sid and not is_admin:
        hero("Scholarship Application"''', r'''    elif show_notif:
        hero("Notifications", f"Welcome, {user['name']}", bell=bell)
        notifications_page()
    elif sid and not is_admin:
        hero("Scholarship Application"''')

# ---------------------------------------------------------------- application form
rep("default form", r'''"address": p.get("address") or "", "statement": ""}''',
    r'''"address": p.get("address") or "", "domicile": p.get("domicile") or "", "statement": ""}''')

rep("form domicile field", r'''    f["category"] = c1.selectbox("Community", CATS, index=idx(CATS, base["category"]), key=k + "cat")''',
    r'''    f["category"] = c1.selectbox("Community", CATS, index=idx(CATS, base["category"]), key=k + "cat")
    dom_opts = [""] + STATES
    f["domicile"] = c2.selectbox("State of domicile", dom_opts, index=idx(dom_opts, base.get("domicile")),
                                 format_func=lambda x: x or "Not specified", key=k + "dom")''')

rep("application blocked states", r'''    if app and app["status"] not in ("Draft", "Documents Required"):
        st.info(f"You have already applied''', r'''    if app and app["status"] not in ("Draft", "Documents Required") + REAPPLY:
        st.info(f"You have already applied''')

rep("eligibility profile", r'''          "edu_level": f["edu_level"]}
    res = evaluate(pf, s, docs_eff)''', r'''          "edu_level": f["edu_level"], "gender": f["gender"], "disability": f["disability"],
          "domicile": f["domicile"]}
    res = evaluate(pf, s, docs_eff)''')

rep("self-declared warning", r'''    for t in res["missing"]:
        st.warning(t)

    def problems():''', r'''    for t in res["missing"]:
        st.warning(t)
    saved_docs = [{"type": d, "detail": docs[d]["detail"], "expiry": docs[d].get("expiry_date")}
                  for d in req if d in docs]
    for t in discrepancies(f, saved_docs):  # soft warning: declared values must match your documents
        st.warning("Check before submitting: " + t)

    def problems():''')

rep("persist domicile", r'''                         disability=f["disability"])
        if app:''', r'''                         disability=f["disability"], domicile=f["domicile"] or None)
        if app:''')

rep("resub flag", r'''            resub = bool(app and app["status"] == "Documents Required")''',
    r'''            resub = bool(app and app["status"] in ("Documents Required",) + REAPPLY)''')

rep("submit clears old remarks", r'''"document_path=?, updated_on=? WHERE id=?"''', r'''"document_path=?, remarks=NULL, updated_on=? WHERE id=?"''')

# ---------------------------------------------------------------- my applications: withdraw + apply again
rep("withdraw", r'''            elif a["status"] == "Documents Required":
                st.button("Make corrections & resubmit", key=f"cr{a['id']}", type="primary", on_click=start_apply,
                          args=(a["scholarship_id"],))''', r'''            elif a["status"] == "Documents Required":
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
                    st.rerun()''')

# ---------------------------------------------------------------- admin: criteria rows for the new rules
rep("criteria rows", r'''    have = {d["type"] for d in docs}''', r'''    if (s.get("gender_req") or "Any") != "Any":
        rows.append(("Gender", s["gender_req"], form.get("gender"), form.get("gender") == s["gender_req"]))
    if (s.get("disability_req") or "Any") != "Any":
        rows.append(("Disability", "Required", form.get("disability"), form.get("disability") not in (None, "", "None")))
    sts = [x for x in (s.get("states") or "").split(",") if x]
    if sts:
        rows.append(("State of domicile", ", ".join(sts), form.get("domicile") or "-", form.get("domicile") in sts))
    have = {d["type"] for d in docs}''')

rep("scholarship form rules", r'''    d["needs_bank"] = int(st.checkbox("Bank details required to apply", bool(s.get("needs_bank")), key=f"{prefix}_bank"))''',
    r'''    d["needs_bank"] = int(st.checkbox("Bank details required to apply", bool(s.get("needs_bank")), key=f"{prefix}_bank"))
    d["gender_req"] = c1.selectbox("Open to gender", GENDER_RULES, index=idx(GENDER_RULES, s.get("gender_req")),
                                   key=f"{prefix}_gen")
    d["disability_req"] = c2.selectbox("Disability requirement", DISABILITY_RULES,
                                       index=idx(DISABILITY_RULES, s.get("disability_req")), key=f"{prefix}_disreq")
    d["states"] = ",".join(st.multiselect("Restrict to states (empty = all India)", STATES, key=f"{prefix}_states",
                                          default=[x for x in (s.get("states") or "").split(",") if x in STATES]))''')

# ---------------------------------------------------------------- admin: safe delete
rep("safe delete", r'''            sure = c3.checkbox("Confirm delete", key=f"cd{s['id']}")
            if c3.button("Delete", key=f"d{s['id']}") and sure:''', r'''            n_apps = run("SELECT COUNT(*) AS n FROM applications WHERE scholarship_id=? AND status!='Draft'",
                         (s["id"],), "one")["n"]
            sure = c3.checkbox("Confirm delete", key=f"cd{s['id']}", disabled=n_apps > 0)
            if n_apps:
                c3.caption(f"{n_apps} submitted application(s) exist. Deactivate instead of deleting, so records are kept.")
            if c3.button("Delete", key=f"d{s['id']}", disabled=n_apps > 0) and sure:''')

# ---------------------------------------------------------------- admin: export + bulk actions
rep("export and bulk", r'''    st.dataframe(pd.DataFrame([{"Reference": r["reference_no"], "Student": r["student"], "Scholarship": r["scholarship"],
                                "Amount (₹)": r["amount"], "Status": STATUS_ICON.get(r["status"], r["status"]),
                                "Submitted": r["submitted_on"] or r["applied_on"]} for r in rows]),
                 width="stretch", hide_index=True)
    pick = st.selectbox("Open application",''', r'''    table = pd.DataFrame([{"Reference": r["reference_no"], "Student": r["student"], "Email": r["email"],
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
    pick = st.selectbox("Open application",''')

# ---------------------------------------------------------------- honest naming of the document check
rep("tab name", r'''"📎 Documents & AI Verification"''', r'''"📎 Documents & Auto-check"''')
rep("button name", r'''"🤖 Run AI document verification"''', r'''"🤖 Run automated document check (keyword / OCR assist)"''')

# ---------------------------------------------------------------- reports: complete "Applications over time" chart
rep("reports query", r'''"""SELECT a.status, a.submitted_on, a.updated_on, s.name AS scholarship''',
    r'''"""SELECT a.status, a.submitted_on, a.applied_on, a.updated_on, s.name AS scholarship''')

rep("reports chart", r'''                df["day"] = df["submitted_on"].fillna("").str[:10]
                st.line_chart(df[df["day"] != ""].groupby("day").size(), color="#0b2545")''',
    r'''                day = pd.to_datetime(df["submitted_on"].fillna(df["applied_on"]).astype(str).str[:10], errors="coerce")
                daily = day.dropna().dt.normalize().value_counts().sort_index()
                end = pd.Timestamp(today())
                first = daily.index.min() if len(daily) else end
                start = min(first, end - pd.Timedelta(days=13))  # always show at least the last 14 days
                full = daily.reindex(pd.date_range(start, end), fill_value=0)  # days with no applications show as 0
                st.bar_chart(full.rename("Applications"), color="#0b2545")
                st.caption(f"{int(full.sum())} application(s) from {start:%d %b %Y} to {end:%d %b %Y}")''')

# ---------------------------------------------------------------- entry point (lets tests import the module)
rep("entry point", r'''st.set_page_config(page_title=PORTAL_NAME, page_icon="🎓", layout="wide")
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
    landing()''', r'''def run_app():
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
    run_app()''')


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python apply_fixes.py app.py")
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read()
    errors = []
    for name, old, new in R:
        n = src.count(old)
        if n != 1:
            errors.append(f"  - '{name}': expected 1 match, found {n}")
            continue
        src = src.replace(old, new)
    if errors:
        print("Nothing was changed. These anchors did not match your file exactly:")
        print("\n".join(errors))
        sys.exit(1)
    try:
        ast.parse(src)
    except SyntaxError as e:
        sys.exit(f"Nothing was changed: the patched file has a syntax error ({e}).")
    shutil.copy(path, path + ".bak")
    open(path, "w", encoding="utf-8").write(src)
    print(f"Applied {len(R)} changes to {path} (original saved as {path}.bak)")


if __name__ == "__main__":
    main()