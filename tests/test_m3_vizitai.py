"""3 modulis: registracija vizitams."""
from datetime import date, timedelta

from conftest import ADMIN, OTHER_OWNER, OWNER, VET, count, future_slot, login, text


def book(client, starts_at, pet_id=1, vet_id=1):
    return client.post("/vizitai/rezervuoti", data={"pet_id": pet_id, "vet_id": vet_id, "starts_at": starts_at,
                                                    "reason": "Testas"})


def test_tc34_kliniku_sarasas(client):
    """TC-34 | FR-3.1 | Šeimininkas mato klinikų ir veterinarų sąrašą."""
    login(client, OWNER)
    body = text(client.get("/klinikos"))
    assert "Letenėlė" in body and "Uodegėlė" in body and "Eglė Petrauskienė" in body


def test_tc35_laisvi_laikai(client):
    """TC-35 | FR-3.2 | Rodomi laisvi darbo dienos laikai; savaitgalį laikų nėra."""
    login(client, OWNER)
    slot = future_slot()
    body = text(client.get(f"/vizitai/rezervuoti?vet_id=1&day={slot[:10]}"))
    assert slot in body
    saturday = date.today() + timedelta(days=(5 - date.today().weekday()) % 7 or 7)
    body = text(client.get(f"/vizitai/rezervuoti?vet_id=1&day={saturday.isoformat()}"))
    assert "laisvų laikų nėra" in body


def test_tc36_rezervacija(client, db):
    """TC-36 | FR-3.3 | Šeimininkas rezervuoja laisvą laiką."""
    login(client, OWNER)
    slot = future_slot()
    assert book(client, slot).status_code == 302
    assert count(db, "SELECT COUNT(*) FROM appointments WHERE starts_at = ? AND status = 'booked'", slot) == 1


def test_tc37_dviguba_rezervacija(client, db):
    """TC-37 | FR-3.4 | Tas pats veterinaro laikas negali būti užimtas du kartus."""
    login(client, OWNER)
    slot = future_slot()
    book(client, slot)
    login(client, OTHER_OWNER)
    book(client, slot, pet_id=4)
    assert count(db, "SELECT COUNT(*) FROM appointments WHERE vet_id = 1 AND starts_at = ? AND status <> 'cancelled'",
                 slot) == 1
    body = text(client.get(f"/vizitai/rezervuoti?vet_id=1&day={slot[:10]}"))
    assert f'value="{slot}"' not in body


def test_tc38_netinkamas_laikas(client, db):
    """TC-38 | FR-3.4 | Laikas praeityje arba ne darbo valandomis atmetamas."""
    login(client, OWNER)
    before = count(db, "SELECT COUNT(*) FROM appointments")
    book(client, "2020-01-06 10:00")
    book(client, future_slot(hour=20))
    assert count(db, "SELECT COUNT(*) FROM appointments") == before


def test_tc39_atsaukimas(client, db):
    """TC-39 | FR-3.5 | Atšauktas vizitas atlaisvina laiką kitiems."""
    login(client, OWNER)
    slot = future_slot()
    book(client, slot)
    aid = db.execute("SELECT id FROM appointments WHERE starts_at = ?", (slot,)).fetchone()[0]
    client.post(f"/vizitai/{aid}/atsaukti")
    assert db.execute("SELECT status FROM appointments WHERE id = ?", (aid,)).fetchone()[0] == "cancelled"
    login(client, OTHER_OWNER)
    assert book(client, slot, pet_id=4).status_code == 302
    assert count(db, "SELECT COUNT(*) FROM appointments WHERE starts_at = ? AND status = 'booked'", slot) == 1


def test_tc40_svetimo_vizito_neatsaukti(client, db):
    """TC-40 | NFR-1 | Šeimininkas negali atšaukti kito šeimininko vizito."""
    login(client, OWNER)
    slot = future_slot()
    book(client, slot)
    aid = db.execute("SELECT id FROM appointments WHERE starts_at = ?", (slot,)).fetchone()[0]
    login(client, OTHER_OWNER)
    assert client.post(f"/vizitai/{aid}/atsaukti").status_code == 404
    assert db.execute("SELECT status FROM appointments WHERE id = ?", (aid,)).fetchone()[0] == "booked"


def test_tc41_svetimas_augintinis_rezervacijai(client, db):
    """TC-41 | NFR-1 | Negalima rezervuoti vizito kito šeimininko augintiniui."""
    login(client, OTHER_OWNER)
    before = count(db, "SELECT COUNT(*) FROM appointments")
    book(client, future_slot(), pet_id=1)
    assert count(db, "SELECT COUNT(*) FROM appointments") == before


def test_tc42_vet_kalendorius(client):
    """TC-42 | FR-3.6 | Veterinaras mato savo vizitų kalendorių su naujais vizitais."""
    login(client, OWNER)
    slot = future_slot(days_ahead=8)
    book(client, slot, pet_id=2)
    login(client, VET)
    body = text(client.get("/kalendorius?savaite=1")) + text(client.get("/kalendorius?savaite=2"))
    assert "Murka" in body and slot[11:] in body


def test_tc43_admin_klinikos(client, db):
    """TC-43 | FR-3.7 | Administratorius prideda ir redaguoja kliniką."""
    login(client, ADMIN)
    client.post("/admin/klinikos", data={"name": "Testo klinika", "address": "Testo g. 1"})
    cid = db.execute("SELECT id FROM clinics WHERE name = 'Testo klinika'").fetchone()[0]
    client.post("/admin/klinikos", data={"clinic_id": cid, "name": "Testo klinika 2", "address": "Testo g. 2"})
    assert db.execute("SELECT address FROM clinics WHERE id = ?", (cid,)).fetchone()[0] == "Testo g. 2"
