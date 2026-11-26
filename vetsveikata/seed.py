"""Testiniai duomenys: 2 klinikos, 3 veterinarai, 4 šeimininkai, 10 augintinių.

Datos skaičiuojamos nuo šiandienos, kad demonstracijoje visada būtų
artėjančių vizitų ir vakcinacijų. Visi duomenys yra išgalvoti.
"""
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

DEMO_PASSWORD = "Demo1234"


def workday(start: date, offset: int) -> date:
    """Grąžina darbo dieną, nutolusią nuo start per offset darbo dienų (gali būti neigiamas)."""
    step = 1 if offset >= 0 else -1
    d, left = start, abs(offset)
    while left:
        d += timedelta(days=step)
        if d.weekday() < 5:
            left -= 1
    return d


def seed(db, today: date):
    pw = generate_password_hash(DEMO_PASSWORD)

    def user(email, name, role, phone=None):
        cur = db.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (?, ?, ?, ?, ?)",
            (email, pw, name, phone, role),
        )
        return cur.lastrowid

    user("admin@vetsveikata.lt", "Sistemos administratorius", "admin")

    c1 = db.execute(
        "INSERT INTO clinics (name, address, phone) VALUES (?, ?, ?)",
        ("Veterinarijos klinika „Letenėlė“", "Žalgirio g. 90, Vilnius", "+370 600 00001"),
    ).lastrowid
    c2 = db.execute(
        "INSERT INTO clinics (name, address, phone) VALUES (?, ?, ?)",
        ("Gyvūnų klinika „Uodegėlė“", "Kalvarijų g. 125, Vilnius", "+370 600 00002"),
    ).lastrowid

    def vet(email, name, clinic, spec):
        uid = user(email, name, "vet")
        return db.execute(
            "INSERT INTO vets (user_id, clinic_id, specialization) VALUES (?, ?, ?)", (uid, clinic, spec)
        ).lastrowid

    v1 = vet("rasa.vet@vetsveikata.lt", "Rasa Jonaitienė", c1, "Bendroji praktika")
    v2 = vet("tomas.vet@vetsveikata.lt", "Tomas Kazlauskas", c1, "Chirurgija")
    v3 = vet("egle.vet@vetsveikata.lt", "Eglė Petrauskienė", c2, "Dermatologija")

    o1 = user("lina@demo.lt", "Lina Vaitkutė", "owner", "+370 611 11111")
    o2 = user("mantas@demo.lt", "Mantas Žukauskas", "owner", "+370 622 22222")
    o3 = user("ieva@demo.lt", "Ieva Stankevičiūtė", "owner", "+370 633 33333")
    o4 = user("darius@demo.lt", "Darius Paulauskas", "owner", "+370 644 44444")

    def pet(owner, name, species, breed, born_years_ago, chip):
        born = today.replace(year=today.year - born_years_ago, day=1)
        return db.execute(
            "INSERT INTO pets (owner_id, name, species, breed, birth_date, microchip) VALUES (?, ?, ?, ?, ?, ?)",
            (owner, name, species, breed, born.isoformat(), chip),
        ).lastrowid

    pets = [
        pet(o1, "Reksas", "Šuo", "Vokiečių aviganis", 4, "440001000000001"),
        pet(o1, "Murka", "Katė", "Britų trumpaplaukė", 6, "440001000000002"),
        pet(o1, "Kiškis", "Triušis", "Nykštukinis", 2, None),
        pet(o2, "Bobis", "Šuo", "Jorkšyro terjeras", 8, "440001000000004"),
        pet(o2, "Pūkis", "Katė", "Meino meškėnas", 3, "440001000000005"),
        pet(o2, "Žalė", "Papūga", "Banguotoji papūgėlė", 1, None),
        pet(o3, "Luna", "Šuo", "Labradoro retriveris", 2, "440001000000007"),
        pet(o3, "Tigras", "Katė", "Mišrūnas", 5, "440001000000008"),
        pet(o4, "Maksas", "Šuo", "Bigliai", 7, "440001000000009"),
        pet(o4, "Snieguolė", "Katė", "Sibiro", 3, "440001000000010"),
    ]

    # Svorio istorija: po 4 matavimus kiekvienam augintiniui
    base_weights = [32.0, 4.5, 1.4, 3.1, 7.2, 0.04, 24.0, 5.1, 13.5, 4.8]
    for pid, w in zip(pets, base_weights):
        for i, delta in enumerate((-0.06, -0.03, 0.0, 0.02)):
            measured = today - timedelta(days=90 * (3 - i) + 10)
            db.execute(
                "INSERT INTO weights (pet_id, measured_on, weight_kg) VALUES (?, ?, ?)",
                (pid, measured.isoformat(), round(w * (1 + delta), 2)),
            )

    def appt(pet_id, vet_id, day, hhmm, reason, status):
        return db.execute(
            "INSERT INTO appointments (pet_id, vet_id, starts_at, reason, status) VALUES (?, ?, ?, ?, ?)",
            (pet_id, vet_id, f"{day.isoformat()} {hhmm}", reason, status),
        ).lastrowid

    # Praėję vizitai su sveikatos įrašais
    history = [
        (pets[0], v1, -40, "10:00", "Metinė apžiūra", "Bendra būklė gera", "Sveikas", None, "Kraujo tyrimas: be pakitimų"),
        (pets[0], v2, -15, "11:30", "Šlubuoja kairę užpakalinę koją", "Patempti raiščiai", "Raiščių patempimas", "Meloksikamas 1,5 mg/ml, 5 d.", "Rentgenas: lūžių nėra"),
        (pets[1], v1, -30, "09:00", "Vakcinacija", "Paskiepyta, reakcijos nėra", None, None, None),
        (pets[3], v1, -20, "14:00", "Dantų apnašos", "Rekomenduotas dantų valymas", "Dantų akmenys", "Dantų pasta fermentinė", None),
        (pets[4], v3, -25, "13:00", "Niežti oda", "Alergija maistui", "Alerginis dermatitas", "Hipoalerginis pašaras 6 sav.", "Odos grandymas: erkių nerasta"),
        (pets[6], v1, -10, "15:00", "Šuniuko apžiūra", "Augimas normalus", "Sveikas", "Nuo kirmėlių: Milbemax", None),
        (pets[8], v2, -5, "10:30", "Kastracija", "Operacija sėkminga", None, "Antibiotikas 7 d.", "Prieš operaciją kraujo tyrimas: norma"),
    ]
    for pet_id, vet_id, off, hhmm, reason, desc, diag, meds, tests in history:
        day = workday(today, off)
        aid = appt(pet_id, vet_id, day, hhmm, reason, "done")
        db.execute(
            "INSERT INTO health_records (pet_id, vet_id, appointment_id, record_date, description, diagnosis, medications, test_results)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (pet_id, vet_id, aid, day.isoformat(), desc, diag, meds, tests),
        )

    # Artėjantys ir atšaukti vizitai
    appt(pets[0], v2, workday(today, 1), "10:00", "Pakartotinė apžiūra po patempimo", "booked")
    appt(pets[1], v1, workday(today, 2), "09:30", "Metinė apžiūra", "booked")
    appt(pets[4], v3, workday(today, 3), "13:00", "Dermatito kontrolė", "booked")
    appt(pets[6], v1, workday(today, 1), "15:00", "Vakcinacija", "booked")
    appt(pets[9], v3, workday(today, 4), "11:00", "Plaukų slinkimas", "booked")
    appt(pets[2], v1, workday(today, 2), "11:00", "Nagų kirpimas", "cancelled")

    # Vakcinacijos: dalis artėja (priminimams), dalis vėliau
    vaccs = [
        (pets[0], v1, "Pasiutligė", -353, 12),
        (pets[0], v1, "DHPPi (maras, hepatitas, parvovirusas)", -340, 25),
        (pets[1], v1, "RCP (kačių kompleksinė)", -30, 335),
        (pets[3], v1, "Pasiutligė", -360, 5),
        (pets[4], v3, "Pasiutligė", -200, 165),
        (pets[6], v1, "DHPPi (maras, hepatitas, parvovirusas)", -10, 11),
        (pets[7], v3, "RCP (kačių kompleksinė)", -370, -5),
        (pets[8], v2, "Pasiutligė", -100, 265),
        (pets[9], v3, "Pasiutligė", -355, 10),
    ]
    for pet_id, vet_id, name, given_off, due_off in vaccs:
        db.execute(
            "INSERT INTO vaccinations (pet_id, vet_id, name, given_on, next_due) VALUES (?, ?, ?, ?, ?)",
            (pet_id, vet_id, name, (today + timedelta(days=given_off)).isoformat(),
             (today + timedelta(days=due_off)).isoformat()),
        )

    db.commit()
