"""
Run:  pip install pytest
      APP_FILE=app.py pytest -q test_core.py
Uses a throw-away database, so your real scholarship.db is never touched.
"""
import importlib.util
import os
import tempfile

import pytest

TMP = tempfile.mkdtemp()
os.environ["SCHOLAR_DB"] = os.path.join(TMP, "test.db")
os.environ["SCHOLAR_UPLOADS"] = os.path.join(TMP, "uploads")
os.environ["APP_SECRET_KEY"] = "test-secret"
os.environ["DEMO_MODE"] = "1"

spec = importlib.util.spec_from_file_location("scholar_app", os.getenv("APP_FILE", "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


@pytest.fixture(scope="session", autouse=True)
def db():
    app.init_db()


def sch(**kw):
    s = {"min_cgpa": 7.0, "max_income": 300000, "categories": "General,OBC,SC,ST,EWS", "course": "Any",
         "edu_level": "Any", "deadline": "2099-01-01", "required_docs": "", "gender_req": "Any",
         "disability_req": "Any", "states": ""}
    s.update(kw)
    return s


def prof(**kw):
    p = {"cgpa": 8.0, "income": 100000, "category": "OBC", "course": "B.Tech", "edu_level": "Undergraduate",
         "gender": "Female", "disability": "None", "domicile": "Tamil Nadu"}
    p.update(kw)
    return p


# ---- eligibility
def test_eligible():
    assert app.evaluate(prof(), sch())["status"] == "Eligible"


def test_low_cgpa_ineligible():
    assert app.evaluate(prof(cgpa=5.0), sch())["status"] == "Ineligible"


def test_income_limit():
    assert app.evaluate(prof(income=900000), sch())["status"] == "Ineligible"


def test_expired_deadline():
    assert app.evaluate(prof(), sch(deadline="2000-01-01"))["status"] == "Ineligible"


def test_gender_rule():
    assert app.evaluate(prof(gender="Male"), sch(gender_req="Female"))["status"] == "Ineligible"
    assert app.evaluate(prof(gender="Female"), sch(gender_req="Female"))["status"] == "Eligible"


def test_disability_rule():
    s = sch(disability_req="Persons with disability only")
    assert app.evaluate(prof(disability="None"), s)["status"] == "Ineligible"
    assert app.evaluate(prof(disability="Locomotor"), s)["status"] == "Eligible"


def test_state_rule():
    s = sch(states="Kerala,Karnataka")
    assert app.evaluate(prof(domicile="Tamil Nadu"), s)["status"] == "Ineligible"
    assert app.evaluate(prof(domicile="Kerala"), s)["status"] == "Eligible"
    assert app.evaluate(prof(domicile=None), s)["status"] == "Potentially Eligible"


# ---- security helpers
def test_password_hash():
    h = app.hash_pw("Secret123")
    assert app.verify_pw("Secret123", h) and not app.verify_pw("wrong", h)


def test_encrypt_roundtrip():
    tok = app.enc_secret("123456789012")
    assert tok.startswith("enc1$") and "123456789012" not in tok
    assert app.dec_secret(tok) == "123456789012"
    assert app.dec_secret(tok[:-2] + "00") == ""  # tampering is detected


def test_login_lock_persists_in_db():
    key = "student:lock@test.com"
    assert app.login_locked(key) == 0
    for _ in range(app.LOGIN_MAX_FAILS):
        app.login_failed(key)
    assert app.login_locked(key) > 0
    app.login_ok(key)
    assert app.login_locked(key) == 0


def test_password_reset_flow():
    app.create_user("Reset Me", "reset@test.com", "Oldpass123", "student")
    state, code = app.start_password_reset("reset@test.com", "student")
    assert state == "sent" and code
    assert app.finish_password_reset("reset@test.com", "student", "000000", "Newpass123") is not None
    assert app.finish_password_reset("reset@test.com", "student", code, "Newpass123") is None
    row = app.run("SELECT password_hash FROM users WHERE email=?", ("reset@test.com",), "one")
    assert app.verify_pw("Newpass123", row["password_hash"])
    assert app.finish_password_reset("reset@test.com", "student", code, "Another123") is not None  # code is single-use


# ---- uploads
class FakeUpload:
    def __init__(self, name, data):
        self.name, self._d, self.size = name, data, len(data)

    def getbuffer(self):
        return memoryview(self._d)


def test_upload_rejects_fake_pdf():
    uid = app.create_user("Up Load", "up@test.com", "Uploadpass1", "student")
    with pytest.raises(ValueError):
        app.save_doc(uid, "Marksheet", FakeUpload("x.pdf", b"MZ this is an exe"))
    app.save_doc(uid, "Marksheet", FakeUpload("x.pdf", b"%PDF-1.4 real enough"), "8.5")
    assert app.get_docs(uid)["Marksheet"]["detail"] == "8.5"


# ---- validation helpers
def test_validators():
    assert app.valid_phone("9876543210") and not app.valid_phone("1234567890")
    assert app.valid_email("a@b.co") and not app.valid_email("nope")
    assert app.pw_problem("short1") and app.pw_problem("abcdefgh") and app.pw_problem("abcd1234") is None
    assert app.bank_problem("SBI", "A", "123456789", "SBIN0001234") is None
    assert app.bank_problem("SBI", "A", "12", "SBIN0001234")