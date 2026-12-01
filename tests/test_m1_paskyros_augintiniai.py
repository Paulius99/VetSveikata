"""1 modulis: paskyros ir augintinių profiliai."""
from werkzeug.security import check_password_hash

from conftest import ADMIN, OTHER_OWNER, OWNER, VET, count, login, png_file, text


def test_tc01_registracija(client, db):
    """TC-01 | FR-1.1 | Šeimininkas užsiregistruoja ir gali prisijungti."""
    r = client.post("/registracija", data={"full_name": "Jonas Testas", "email": "jonas@test.lt",
                                           "password": "Slaptas123", "password2": "Slaptas123"})
    assert r.status_code == 302
    assert count(db, "SELECT COUNT(*) FROM users WHERE email = 'jonas@test.lt' AND role = 'owner'") == 1
    assert login(client, "jonas@test.lt", "Slaptas123").status_code == 302


def test_tc02_registracija_dublikatas(client, db):
    """TC-02 | FR-1.1 | Registracija su jau naudojamu el. paštu atmetama."""
    r = client.post("/registracija", data={"full_name": "X", "email": OWNER, "password": "Slaptas123",
                                           "password2": "Slaptas123"})
    assert "jau yra" in text(r)
    assert count(db, "SELECT COUNT(*) FROM users WHERE email = ?", OWNER) == 1


def test_tc03_registracija_trumpas_slaptazodis(client, db):
    """TC-03 | NFR-2 | Trumpesnis nei 8 simbolių slaptažodis atmetamas."""
    r = client.post("/registracija", data={"full_name": "A", "email": "a@test.lt", "password": "123",
                                           "password2": "123"})
    assert "bent 8" in text(r)
    assert count(db, "SELECT COUNT(*) FROM users WHERE email = 'a@test.lt'") == 0


def test_tc04_registracija_nesutampa(client, db):
    """TC-04 | FR-1.1 | Nesutampantys slaptažodžiai atmetami."""
    r = client.post("/registracija", data={"full_name": "A", "email": "b@test.lt", "password": "Slaptas123",
                                           "password2": "Kitas1234"})
    assert "nesutampa" in text(r)


def test_tc05_prisijungimas(client):
    """TC-05 | FR-1.2 | Prisijungimas teisingais duomenimis nukreipia į suvestinę."""
    r = login(client, OWNER)
    assert r.status_code == 302 and r.headers["Location"] == "/"
    assert "Sveiki, Lina" in text(client.get("/"))


def test_tc06_prisijungimas_blogas_slaptazodis(client):
    """TC-06 | FR-1.2 | Neteisingas slaptažodis neleidžia prisijungti."""
    r = login(client, OWNER, "neteisingas")
    assert r.status_code == 200 and "Neteisingas el. paštas" in text(r)


def test_tc07_neprisijunges_nukreipiamas(client):
    """TC-07 | NFR-1 | Neprisijungęs naudotojas nukreipiamas į prisijungimo puslapį."""
    r = client.get("/augintiniai")
    assert r.status_code == 302 and "/prisijungimas" in r.headers["Location"]


def test_tc08_uzblokuotas_negali_prisijungti(client, db):
    """TC-08 | FR-1.7 | Užblokuotas naudotojas negali prisijungti."""
    db.execute("UPDATE users SET active = 0 WHERE email = ?", (OWNER,))
    db.commit()
    assert "užblokuota" in text(login(client, OWNER))


def test_tc09_sukurti_augintini(client, db):
    """TC-09 | FR-1.3 | Šeimininkas sukuria augintinio profilį su visais duomenimis."""
    login(client, OWNER)
    r = client.post("/augintiniai/naujas", data={"name": "Ciupkis", "species": "Šuo", "breed": "Taksas",
                                                 "birth_date": "2022-05-01", "microchip": "440001000000099"})
    assert r.status_code == 302
    row = db.execute("SELECT * FROM pets WHERE name = 'Ciupkis'").fetchone()
    assert row["breed"] == "Taksas" and row["microchip"] == "440001000000099"


def test_tc10_augintinis_be_vardo(client, db):
    """TC-10 | FR-1.3 | Augintinis be vardo nesukuriamas."""
    login(client, OWNER)
    before = count(db, "SELECT COUNT(*) FROM pets")
    r = client.post("/augintiniai/naujas", data={"name": "", "species": "Šuo"})
    assert "Įveskite augintinio vardą" in text(r)
    assert count(db, "SELECT COUNT(*) FROM pets") == before


def test_tc11_mikroschema_formatas(client):
    """TC-11 | FR-1.3 | Mikroschemos numeris turi būti 15 skaitmenų."""
    login(client, OWNER)
    r = client.post("/augintiniai/naujas", data={"name": "A", "species": "Katė", "microchip": "12345"})
    assert "15 skaitmenų" in text(r)


def test_tc12_mikroschema_unikali(client):
    """TC-12 | FR-1.3 | Tas pats mikroschemos numeris negali būti dviem augintiniams."""
    login(client, OWNER)
    r = client.post("/augintiniai/naujas", data={"name": "A", "species": "Katė", "microchip": "440001000000004"})
    assert "jau užregistruotas" in text(r)


def test_tc13_redaguoti_augintini(client, db):
    """TC-13 | FR-1.4 | Šeimininkas redaguoja savo augintinio duomenis."""
    login(client, OWNER)
    r = client.post("/augintiniai/2/redaguoti", data={"name": "Murkutė", "species": "Katė", "breed": "Britų",
                                                      "microchip": "440001000000002"})
    assert r.status_code == 302
    assert db.execute("SELECT name FROM pets WHERE id = 2").fetchone()[0] == "Murkutė"


def test_tc14_salinti_augintini(client, db):
    """TC-14 | FR-1.4 | Šeimininkas pašalina augintinį kartu su jo įrašais."""
    login(client, OWNER)
    assert client.post("/augintiniai/3/salinti").status_code == 302
    assert count(db, "SELECT COUNT(*) FROM pets WHERE id = 3") == 0
    assert count(db, "SELECT COUNT(*) FROM weights WHERE pet_id = 3") == 0


def test_tc15_nuotrauka(client, db):
    """TC-15 | FR-1.3 | Įkelta augintinio nuotrauka išsaugoma ir rodoma."""
    login(client, OWNER)
    r = client.post("/augintiniai/naujas", data={"name": "Foto", "species": "Katė", "photo": png_file()},
                    content_type="multipart/form-data")
    assert r.status_code == 302
    pid = db.execute("SELECT id, photo FROM pets WHERE name = 'Foto'").fetchone()
    assert pid["photo"].endswith(".png")
    assert client.get(f"/nuotraukos/{pid['id']}").status_code == 200


def test_tc16_netinkamas_nuotraukos_formatas(client):
    """TC-16 | FR-1.3 | Ne paveikslėlio failas nuotraukai atmetamas."""
    login(client, OWNER)
    r = client.post("/augintiniai/naujas", data={"name": "X", "species": "Katė", "photo": png_file("virusas.exe")},
                    content_type="multipart/form-data")
    assert "JPG, PNG arba WEBP" in text(r)


def test_tc17_svetimas_augintinis_nematomas(client):
    """TC-17 | NFR-1 | Šeimininkas nemato kito šeimininko augintinio."""
    login(client, OTHER_OWNER)
    assert client.get("/augintiniai/1").status_code == 403


def test_tc18_svetimo_negalima_redaguoti(client, db):
    """TC-18 | NFR-1 | Šeimininkas negali redaguoti ar šalinti svetimo augintinio."""
    login(client, OTHER_OWNER)
    assert client.post("/augintiniai/1/redaguoti", data={"name": "X", "species": "Šuo"}).status_code == 403
    assert client.post("/augintiniai/1/salinti").status_code == 403
    assert db.execute("SELECT name FROM pets WHERE id = 1").fetchone()[0] == "Reksas"


def test_tc19_keli_augintiniai(client):
    """TC-19 | FR-1.5 | Vienas šeimininkas mato visus savo augintinius (3)."""
    login(client, OWNER)
    body = text(client.get("/augintiniai"))
    assert all(n in body for n in ("Reksas", "Murka", "Kiškis")) and "Bobis" not in body


def test_tc20_admin_sukuria_veterinara(client, db):
    """TC-20 | FR-1.6 | Administratorius sukuria veterinaro paskyrą ir priskiria kliniką."""
    login(client, ADMIN)
    r = client.post("/admin/naudotojai/naujas", data={"full_name": "Naujas Vet", "email": "naujas@vet.lt",
                                                      "password": "Slaptas123", "role": "vet", "clinic_id": "2"})
    assert r.status_code == 302
    assert count(db, "SELECT COUNT(*) FROM vets v JOIN users u ON u.id = v.user_id "
                     "WHERE u.email = 'naujas@vet.lt' AND v.clinic_id = 2") == 1


def test_tc21_admin_blokuoja(client, db):
    """TC-21 | FR-1.7 | Administratorius užblokuoja naudotojo paskyrą."""
    login(client, ADMIN)
    uid = db.execute("SELECT id FROM users WHERE email = ?", (OTHER_OWNER,)).fetchone()[0]
    client.post(f"/admin/naudotojai/{uid}/busena")
    assert db.execute("SELECT active FROM users WHERE id = ?", (uid,)).fetchone()[0] == 0


def test_tc22_ne_admin_be_prieigos(client):
    """TC-22 | NFR-1 | Šeimininkas ir veterinaras negali pasiekti administravimo puslapių."""
    for email in (OWNER, VET):
        login(client, email)
        assert client.get("/admin/naudotojai").status_code == 403
        assert client.get("/admin/laiskai").status_code == 403


def test_tc23_slaptazodziai_maisos(db):
    """TC-23 | NFR-2 | Slaptažodžiai saugomi tik maišos (hash) pavidalu."""
    h = db.execute("SELECT password_hash FROM users WHERE email = ?", (OWNER,)).fetchone()[0]
    assert h != "Demo1234" and check_password_hash(h, "Demo1234")
