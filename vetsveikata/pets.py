"""1 modulis: augintinių profiliai (kūrimas, redagavimas, šalinimas, nuotrauka, svoris)."""
import os
import secrets
from datetime import date

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   send_from_directory, url_for)

from .db import get_db
from .reminders import weight_chart_svg
from .security import get_pet_or_403, login_required

bp = Blueprint("pets", __name__)

SPECIES = ["Šuo", "Katė", "Triušis", "Papūga", "Žiurkėnas", "Kita"]
ALLOWED_PHOTO = {".jpg", ".jpeg", ".png", ".webp"}


def parse_pet_form(form, pet_id=None):
    data = {
        "name": form.get("name", "").strip(),
        "species": form.get("species", "").strip(),
        "breed": form.get("breed", "").strip() or None,
        "birth_date": form.get("birth_date", "").strip() or None,
        "microchip": form.get("microchip", "").strip() or None,
    }
    errors = []
    if not data["name"]:
        errors.append("Įveskite augintinio vardą.")
    if data["species"] not in SPECIES:
        errors.append("Pasirinkite rūšį.")
    if data["birth_date"]:
        try:
            if date.fromisoformat(data["birth_date"]) > date.today():
                errors.append("Gimimo data negali būti ateityje.")
        except ValueError:
            errors.append("Neteisinga gimimo data.")
    if data["microchip"]:
        if not (data["microchip"].isdigit() and len(data["microchip"]) == 15):
            errors.append("Mikroschemos numeris turi būti 15 skaitmenų.")
        else:
            other = get_db().execute(
                "SELECT id FROM pets WHERE microchip = ? AND id IS NOT ?", (data["microchip"], pet_id)
            ).fetchone()
            if other:
                errors.append("Augintinis su tokiu mikroschemos numeriu jau užregistruotas.")
    return data, errors


def save_photo(file_storage):
    """Išsaugo nuotrauką atsitiktiniu vardu. Grąžina failo vardą arba None."""
    if not file_storage or not file_storage.filename:
        return None
    ext = os.path.splitext(file_storage.filename)[1].lower()
    if ext not in ALLOWED_PHOTO:
        raise ValueError("Nuotrauka turi būti JPG, PNG arba WEBP formato.")
    name = secrets.token_hex(12) + ext
    file_storage.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name))
    return name


@bp.route("/augintiniai")
@login_required("owner")
def index():
    pets = get_db().execute("SELECT * FROM pets WHERE owner_id = ? ORDER BY name", (g.user["id"],)).fetchall()
    return render_template("pets/index.html", pets=pets)


@bp.route("/augintiniai/naujas", methods=("GET", "POST"))
@login_required("owner")
def create():
    if request.method == "POST":
        data, errors = parse_pet_form(request.form)
        try:
            photo = save_photo(request.files.get("photo"))
        except ValueError as e:
            errors.append(str(e))
            photo = None
        if not errors:
            db = get_db()
            cur = db.execute(
                "INSERT INTO pets (owner_id, name, species, breed, birth_date, microchip, photo) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (g.user["id"], data["name"], data["species"], data["breed"], data["birth_date"], data["microchip"], photo),
            )
            db.commit()
            flash(f"Augintinis „{data['name']}“ pridėtas.", "success")
            return redirect(url_for("pets.detail", pet_id=cur.lastrowid))
        for e in errors:
            flash(e, "danger")
    return render_template("pets/form.html", pet=request.form, species=SPECIES, title="Naujas augintinis")


@bp.route("/augintiniai/<int:pet_id>")
@login_required()
def detail(pet_id):
    pet = get_pet_or_403(pet_id)
    db = get_db()
    weights = db.execute("SELECT * FROM weights WHERE pet_id = ? ORDER BY measured_on", (pet_id,)).fetchall()
    vaccinations = db.execute("SELECT * FROM vaccinations WHERE pet_id = ? ORDER BY given_on DESC", (pet_id,)).fetchall()
    appointments = db.execute(
        "SELECT a.*, u.full_name AS vet_name, c.name AS clinic_name FROM appointments a "
        "JOIN vets v ON v.id = a.vet_id JOIN users u ON u.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
        "WHERE a.pet_id = ? ORDER BY a.starts_at DESC",
        (pet_id,),
    ).fetchall()
    return render_template(
        "pets/detail.html", pet=pet, weights=weights, vaccinations=vaccinations, appointments=appointments,
        chart=weight_chart_svg(weights), today=date.today().isoformat(),
    )


@bp.route("/augintiniai/<int:pet_id>/redaguoti", methods=("GET", "POST"))
@login_required("owner")
def edit(pet_id):
    pet = get_pet_or_403(pet_id, write=True)
    if request.method == "POST":
        data, errors = parse_pet_form(request.form, pet_id)
        try:
            photo = save_photo(request.files.get("photo")) or pet["photo"]
        except ValueError as e:
            errors.append(str(e))
            photo = pet["photo"]
        if not errors:
            db = get_db()
            db.execute(
                "UPDATE pets SET name = ?, species = ?, breed = ?, birth_date = ?, microchip = ?, photo = ? WHERE id = ?",
                (data["name"], data["species"], data["breed"], data["birth_date"], data["microchip"], photo, pet_id),
            )
            db.commit()
            flash("Augintinio duomenys atnaujinti.", "success")
            return redirect(url_for("pets.detail", pet_id=pet_id))
        for e in errors:
            flash(e, "danger")
        return render_template("pets/form.html", pet=request.form, species=SPECIES, title="Redaguoti augintinį")
    return render_template("pets/form.html", pet=pet, species=SPECIES, title="Redaguoti augintinį")


@bp.route("/augintiniai/<int:pet_id>/salinti", methods=("POST",))
@login_required("owner")
def delete(pet_id):
    pet = get_pet_or_403(pet_id, write=True)
    db = get_db()
    db.execute("DELETE FROM pets WHERE id = ?", (pet_id,))
    db.commit()
    flash(f"Augintinis „{pet['name']}“ pašalintas.", "info")
    return redirect(url_for("pets.index"))


@bp.route("/augintiniai/<int:pet_id>/svoris", methods=("POST",))
@login_required("owner", "vet")
def add_weight(pet_id):
    pet = get_pet_or_403(pet_id, write=(g.user["role"] == "owner"))
    try:
        weight = float(request.form.get("weight_kg", "").replace(",", "."))
        measured = date.fromisoformat(request.form.get("measured_on") or date.today().isoformat())
        if weight <= 0 or measured > date.today():
            raise ValueError
    except ValueError:
        flash("Įveskite teigiamą svorį ir ne ateities datą.", "danger")
        return redirect(url_for("pets.detail", pet_id=pet_id))
    db = get_db()
    db.execute("INSERT INTO weights (pet_id, measured_on, weight_kg) VALUES (?, ?, ?)",
               (pet["id"], measured.isoformat(), weight))
    db.commit()
    flash("Svoris įrašytas.", "success")
    return redirect(url_for("pets.detail", pet_id=pet_id))


@bp.route("/nuotraukos/<int:pet_id>")
@login_required()
def photo(pet_id):
    pet = get_pet_or_403(pet_id)
    if not pet["photo"]:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], pet["photo"])
