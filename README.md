# VetSveikata: gyvūnų e. sveikatos sistema

Komandos „Veterinoriai“ projektas, Projektų valdymo principai (FMF-NL), PRIfs-24.

Web sistema augintinių šeimininkams ir veterinarams: vienoje vietoje kaupiama gyvūno sveikatos istorija ir galima užsiregistruoti vizitui pas veterinarą. Technologijos: Python (Flask), SQLite, HTML ir Bootstrap.

## Moduliai

| Modulis | Ką galima daryti |
|---|---|
| 1. Paskyros ir augintinių profiliai | Šeimininkų registracija, prisijungimas, 3 rolės (šeimininkas, veterinaras, administratorius). Augintinio profilis: rūšis, veislė, gimimo data, mikroschemos numeris, nuotrauka. Vienas šeimininkas gali turėti kelis augintinius. Administratorius kuria veterinarų paskyras ir blokuoja naudotojus. |
| 2. E. sveikatos istorija | Veterinaras įveda vizito aprašymą, diagnozę, paskirtus vaistus, tyrimų rezultatus ir vakcinacijas. Šeimininkas mato visą savo augintinio istoriją. |
| 3. Registracija vizitams | Klinikų ir veterinarų sąrašas, laisvi laikai (pirmadienis-penktadienis, 09:00-17:00, kas 30 min.), rezervavimas ir atšaukimas. Tas pats laikas negali būti užimtas du kartus. Veterinaras turi savaitės vizitų kalendorių. Administratorius tvarko klinikas. |
| 4. Priminimai ir suvestinės | Priminimai el. paštu apie vakcinacijas (14 d. iki termino) ir vizitus (2 d. iki vizito), svorio kitimo grafikas, sveikatos kortelės eksportas į PDF. |

## Paleidimas (macOS / Linux)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask --app vetsveikata seed-db      # sukuria DB su testiniais duomenimis
.venv/bin/flask --app vetsveikata run -p 5050  # atidaryti http://localhost:5050
```

Windows: `python -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`, toliau `.venv\Scripts\flask ...`.

## Testinės paskyros (slaptažodis visiems `Demo1234`)

| Rolė | El. paštas | Pastaba |
|---|---|---|
| Administratorius | admin@vetsveikata.lt | |
| Veterinaras | rasa.vet@vetsveikata.lt | Klinika „Letenėlė“, bendroji praktika |
| Veterinaras | tomas.vet@vetsveikata.lt | Klinika „Letenėlė“, chirurgija |
| Veterinaras | egle.vet@vetsveikata.lt | Klinika „Uodegėlė“, dermatologija |
| Šeimininkas | lina@demo.lt | Reksas, Murka, Kiškis |
| Šeimininkas | mantas@demo.lt | Bobis, Pūkis, Žalė |
| Šeimininkas | ieva@demo.lt | Luna, Tigras |
| Šeimininkas | darius@demo.lt | Maksas, Snieguolė |

Visi duomenys yra išgalvoti. Testinių duomenų datos skaičiuojamos nuo paleidimo dienos, todėl visada yra artėjančių vizitų ir vakcinacijų.

## Priminimai el. paštu

```bash
.venv/bin/flask --app vetsveikata send-reminders
```

Arba administratoriaus puslapyje „Priminimai“ → „Siųsti priminimus dabar“. Jei nenurodytas SMTP serveris, laiškai nesiunčiami, o įrašomi į sistemos laiškų dėžutę (matoma administratoriui ir šeimininkui). Tikram siuntimui nurodykite aplinkos kintamuosius `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_SENDER`. Kasdieniam siuntimui komandą galima įtraukti į `cron`.

## Testai

```bash
.venv/bin/python -m pytest -v
```

54 automatiniai funkciniai testai (TC-01-TC-54), po vieną ar daugiau kiekvienam reikalavimui. Testų atvejų aprašai ir rezultatai pateikti testavimo ataskaitoje.

## Struktūra

```
vetsveikata/
  __init__.py      programos kūrimas, klaidų puslapiai
  schema.sql       duomenų bazės schema
  db.py            DB prisijungimas ir komandos init-db, seed-db, send-reminders
  seed.py          testiniai duomenys
  security.py      prisijungęs naudotojas, teisės pagal roles, CSRF apsauga
  auth.py          registracija, prisijungimas
  pets.py          1 modulis: augintinių profiliai, svoris, nuotraukos
  health.py        2 modulis: sveikatos istorija, vakcinacijos, pacientai
  visits.py        3 modulis: klinikos, laisvi laikai, rezervacija, kalendorius
  reminders.py     4 modulis: priminimai, svorio grafikas, PDF kortelė
  admin.py         naudotojų, klinikų ir veterinarų administravimas
  templates/       HTML šablonai (Bootstrap)
  static/          Bootstrap, stiliai, DejaVu šriftas PDF'ui
tests/             pytest testai pagal modulius
```

## Duomenų apsauga

- Slaptažodžiai saugomi tik maišos (hash) pavidalu.
- Šeimininkas mato tik savo augintinius; veterinaras mato tik savo pacientus (augintinius, turinčius pas jį vizitą); administratorius mato viską, bet nekeičia augintinių duomenų.
- Visos formos apsaugotos CSRF raktu.
- Sistemoje naudojami tik testiniai duomenys.
