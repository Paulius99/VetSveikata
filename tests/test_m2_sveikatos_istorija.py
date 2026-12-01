"""2 modulis: e. sveikatos istorija."""
from datetime import date, timedelta

from conftest import OTHER_OWNER, OWNER, VET, count, login, text


def test_tc24_vet_iveda_irasa(client, db):
    """TC-24 | FR-2.1 | Veterinaras įveda aprašymą, diagnozę, vaistus ir tyrimų rezultatus."""
    login(client, VET)
    r = client.post("/augintiniai/2/irasas", data={"description": "Apžiūra", "diagnosis": "Otitas",
                                                   "medications": "Ausų lašai", "test_results": "Tepinėlis"})
    assert r.status_code == 302
    row = db.execute("SELECT * FROM health_records WHERE pet_id = 2 AND diagnosis = 'Otitas'").fetchone()
    assert row["medications"] == "Ausų lašai" and row["test_results"] == "Tepinėlis"


def test_tc25_irasas_be_aprasymo(client, db):
    """TC-25 | FR-2.1 | Įrašas be vizito aprašymo neišsaugomas."""
    login(client, VET)
    before = count(db, "SELECT COUNT(*) FROM health_records")
    assert "Įveskite vizito aprašymą" in text(client.post("/augintiniai/2/irasas", data={"description": ""}))
    assert count(db, "SELECT COUNT(*) FROM health_records") == before


def test_tc26_irasas_is_vizito(client, db):
    """TC-26 | FR-2.2 | Įrašas, įvestas iš vizito, pažymi vizitą kaip įvykusį."""
    login(client, VET)
    aid = db.execute("SELECT id FROM appointments WHERE pet_id = 2 AND vet_id = 1 AND status = 'booked'").fetchone()[0]
    client.post("/augintiniai/2/irasas", data={"description": "Metinė apžiūra", "appointment_id": aid})
    assert db.execute("SELECT status FROM appointments WHERE id = ?", (aid,)).fetchone()[0] == "done"


def test_tc27_vakcinacija(client, db):
    """TC-27 | FR-2.3 | Veterinaras įrašo vakcinaciją su kitos vakcinacijos data."""
    login(client, VET)
    nxt = (date.today() + timedelta(days=365)).isoformat()
    r = client.post("/augintiniai/7/vakcinacija", data={"name": "Pasiutligė", "given_on": date.today().isoformat(),
                                                        "next_due": nxt})
    assert r.status_code == 302
    assert count(db, "SELECT COUNT(*) FROM vaccinations WHERE pet_id = 7 AND next_due = ?", nxt) == 1


def test_tc28_vakcinacija_blogos_datos(client):
    """TC-28 | FR-2.3 | Kitos vakcinacijos data negali būti ankstesnė už vakcinacijos datą."""
    login(client, VET)
    r = client.post("/augintiniai/7/vakcinacija", data={"name": "X", "given_on": date.today().isoformat(),
                                                        "next_due": (date.today() - timedelta(days=1)).isoformat()})
    assert "turi būti vėlesnė" in text(r)


def test_tc29_seimininkas_mato_istorija(client):
    """TC-29 | FR-2.4 | Šeimininkas mato visą savo augintinio istoriją, naujausi įrašai viršuje."""
    login(client, OWNER)
    body = text(client.get("/augintiniai/1/istorija"))
    assert "Patempti raiščiai" in body and "Bendra būklė gera" in body
    assert body.index("Patempti raiščiai") < body.index("Bendra būklė gera")
    assert "Pasiutligė" in body


def test_tc30_seimininkas_negali_ivesti(client):
    """TC-30 | NFR-1 | Šeimininkas negali kurti sveikatos įrašų ir vakcinacijų."""
    login(client, OWNER)
    assert client.post("/augintiniai/1/irasas", data={"description": "X"}).status_code == 403
    assert client.post("/augintiniai/1/vakcinacija", data={"name": "X"}).status_code == 403


def test_tc31_vet_tik_savo_pacientai(client):
    """TC-31 | NFR-1 | Veterinaras nemato augintinio, kuris pas jį nesilankė."""
    login(client, VET)
    assert client.get("/augintiniai/5/istorija").status_code == 403
    assert client.get("/augintiniai/1/istorija").status_code == 200


def test_tc32_svetima_istorija(client):
    """TC-32 | NFR-1 | Kito šeimininko augintinio istorija nepasiekiama."""
    login(client, OTHER_OWNER)
    assert client.get("/augintiniai/1/istorija").status_code == 403


def test_tc33_vet_pacientu_sarasas(client):
    """TC-33 | FR-2.5 | Veterinaras mato savo pacientų sąrašą."""
    login(client, VET)
    body = text(client.get("/pacientai"))
    assert "Reksas" in body and "Luna" in body and "Pūkis" not in body
