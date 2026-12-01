"""4 modulis: priminimai ir suvestinės; nefunkciniai reikalavimai."""
from datetime import date, timedelta

from conftest import OTHER_OWNER, OWNER, VET, count, login, text
from vetsveikata.reminders import send_due_reminders


def test_tc44_vakcinaciju_priminimai(app, db):
    """TC-44 | FR-4.1 | Sukuriami priminimai apie vakcinacijas, kurių terminas per 14 dienų."""
    with app.test_request_context():
        send_due_reminders(date.today())
    rows = db.execute("SELECT * FROM reminders WHERE kind = 'vaccination'").fetchall()
    assert len(rows) == 4
    assert all("vakcinacija" in r["subject"] for r in rows)


def test_tc45_vizitu_priminimai(app, db):
    """TC-45 | FR-4.2 | Sukuriami priminimai apie vizitus per artimiausias 2 dienas."""
    soon = (date.today() + timedelta(days=1)).isoformat() + " 10:00"
    aid = db.execute("INSERT INTO appointments (pet_id, vet_id, starts_at, status) VALUES (5, 3, ?, 'booked')",
                     (soon,)).lastrowid
    db.commit()
    with app.test_request_context():
        send_due_reminders(date.today())
    r = db.execute("SELECT * FROM reminders WHERE kind = 'appointment' AND ref_id = ?", (aid,)).fetchone()
    assert r is not None and r["recipient"] == OTHER_OWNER


def test_tc46_priminimas_tik_karta(app, db):
    """TC-46 | FR-4.3 | Apie tą patį įvykį priminimas nesiunčiamas pakartotinai."""
    with app.test_request_context():
        first = send_due_reminders(date.today())
        second = send_due_reminders(date.today())
    assert first > 0 and second == 0


def test_tc47_seimininko_priminimai(app, client):
    """TC-47 | FR-4.4 | Šeimininkas mato jam išsiųstus priminimus ir vakcinacijų terminus."""
    with app.test_request_context():
        send_due_reminders(date.today())
    login(client, OWNER)
    body = text(client.get("/priminimai"))
    assert "Priminimas: Reksas vakcinacija" in body and "Pasiutligė" in body


def test_tc48_svoris_ir_grafikas(client, db):
    """TC-48 | FR-4.5 | Įrašytas svoris atsiranda svorio kitimo grafike."""
    login(client, OWNER)
    client.post("/augintiniai/1/svoris", data={"weight_kg": "33,5", "measured_on": date.today().isoformat()})
    assert count(db, "SELECT COUNT(*) FROM weights WHERE pet_id = 1 AND weight_kg = 33.5") == 1
    body = text(client.get("/augintiniai/1"))
    assert "<svg" in body and "33.5 kg" in body


def test_tc49_neigiamas_svoris(client, db):
    """TC-49 | FR-4.5 | Neigiamas arba netinkamas svoris neišsaugomas."""
    login(client, OWNER)
    before = count(db, "SELECT COUNT(*) FROM weights")
    client.post("/augintiniai/1/svoris", data={"weight_kg": "-2"})
    client.post("/augintiniai/1/svoris", data={"weight_kg": "abc"})
    assert count(db, "SELECT COUNT(*) FROM weights") == before


def test_tc50_pdf_eksportas(client):
    """TC-50 | FR-4.6 | Sveikatos kortelė eksportuojama į PDF failą."""
    login(client, OWNER)
    r = client.get("/augintiniai/1/kortele.pdf")
    assert r.status_code == 200 and r.mimetype == "application/pdf"
    assert r.data.startswith(b"%PDF") and len(r.data) > 2000


def test_tc51_pdf_svetimam_nepasiekiamas(client):
    """TC-51 | NFR-1 | Kito šeimininko augintinio PDF kortelė nepasiekiama."""
    login(client, OTHER_OWNER)
    assert client.get("/augintiniai/1/kortele.pdf").status_code == 403


def test_tc52_vet_pdf(client):
    """TC-52 | FR-4.6 | Veterinaras gali eksportuoti savo paciento kortelę."""
    login(client, VET)
    assert client.get("/augintiniai/1/kortele.pdf").status_code == 200


def test_tc53_csrf(app, tmp_path):
    """TC-53 | NFR-3 | Forma be saugos rakto (CSRF) atmetama."""
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()
    r = client.post("/prisijungimas", data={"email": OWNER, "password": "Demo1234"})
    assert r.status_code == 400


def test_tc54_suvestine_pagal_role(client):
    """TC-54 | FR-4.7 | Suvestinė rodo artėjančius vizitus ir vakcinacijas šeimininkui, vizitus veterinarui."""
    login(client, OWNER)
    body = text(client.get("/"))
    assert "Artėjantys vizitai" in body and "Artėjančios vakcinacijos" in body
    login(client, VET)
    assert "Vizitai per artimiausias 7 dienas" in text(client.get("/"))
