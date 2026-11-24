"""Administratoriaus funkcijos: naudotojų paskyros, klinikos ir veterinarai."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from .auth import validate_account
from .db import get_db
from .security import login_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/naudotojai")
@login_required("admin")
def users():
    rows = get_db().execute(
        "SELECT u.*, c.name AS clinic_name FROM users u LEFT JOIN vets v ON v.user_id = u.id "
        "LEFT JOIN clinics c ON c.id = v.clinic_id ORDER BY u.role, u.full_name"
    ).fetchall()
    return render_template("admin/users.html", rows=rows)


@bp.route("/naudotojai/naujas", methods=("GET", "POST"))
@login_required("admin")
def create_user():
    db = get_db()
    clinics = db.execute("SELECT * FROM clinics ORDER BY name").fetchall()
    if request.method == "POST":
        f = request.form
        email = f.get("email", "").strip().lower()
        full_name = f.get("full_name", "").strip()
        role = f.get("role")
        errors = validate_account(email, full_name, f.get("password", ""))
        if role not in ("owner", "vet", "admin"):
            errors.append("Pasirinkite rolę.")
        clinic_id = f.get("clinic_id", type=int)
        if role == "vet" and not db.execute("SELECT 1 FROM clinics WHERE id = ?", (clinic_id,)).fetchone():
            errors.append("Veterinarui pasirinkite kliniką.")
        if not errors:
            uid = db.execute(
                "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (?, ?, ?, ?, ?)",
                (email, generate_password_hash(f["password"]), full_name, f.get("phone", "").strip() or None, role),
            ).lastrowid
            if role == "vet":
                db.execute("INSERT INTO vets (user_id, clinic_id, specialization) VALUES (?, ?, ?)",
                           (uid, clinic_id, f.get("specialization", "").strip() or None))
            db.commit()
            flash(f"Paskyra {email} sukurta.", "success")
            return redirect(url_for("admin.users"))
        for e in errors:
            flash(e, "danger")
    return render_template("admin/user_form.html", clinics=clinics, form=request.form)


@bp.route("/naudotojai/<int:user_id>/busena", methods=("POST",))
@login_required("admin")
def toggle_user(user_id):
    if user_id == g.user["id"]:
        flash("Negalite užblokuoti savo paskyros.", "warning")
        return redirect(url_for("admin.users"))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        abort(404)
    db.execute("UPDATE users SET active = ? WHERE id = ?", (0 if user["active"] else 1, user_id))
    db.commit()
    flash(f"Paskyra {user['email']} {'užblokuota' if user['active'] else 'atblokuota'}.", "info")
    return redirect(url_for("admin.users"))


@bp.route("/klinikos", methods=("GET", "POST"))
@login_required("admin")
def clinics():
    db = get_db()
    if request.method == "POST":
        f = request.form
        clinic_id = f.get("clinic_id", type=int)
        name, address = f.get("name", "").strip(), f.get("address", "").strip()
        phone = f.get("phone", "").strip() or None
        if not name or not address:
            flash("Įveskite klinikos pavadinimą ir adresą.", "danger")
        elif db.execute("SELECT 1 FROM clinics WHERE name = ? AND id IS NOT ?", (name, clinic_id)).fetchone():
            flash("Klinika tokiu pavadinimu jau yra.", "danger")
        else:
            if clinic_id:
                db.execute("UPDATE clinics SET name = ?, address = ?, phone = ? WHERE id = ?", (name, address, phone, clinic_id))
                flash("Klinikos duomenys atnaujinti.", "success")
            else:
                db.execute("INSERT INTO clinics (name, address, phone) VALUES (?, ?, ?)", (name, address, phone))
                flash("Klinika pridėta.", "success")
            db.commit()
        return redirect(url_for("admin.clinics"))
    rows = db.execute(
        "SELECT c.*, (SELECT COUNT(*) FROM vets v WHERE v.clinic_id = c.id) AS vet_count FROM clinics c ORDER BY c.name"
    ).fetchall()
    vets = db.execute(
        "SELECT v.*, u.full_name, u.email, c.name AS clinic_name FROM vets v JOIN users u ON u.id = v.user_id "
        "JOIN clinics c ON c.id = v.clinic_id ORDER BY c.name, u.full_name"
    ).fetchall()
    edit = db.execute("SELECT * FROM clinics WHERE id = ?", (request.args.get("redaguoti", type=int),)).fetchone()
    return render_template("admin/clinics.html", rows=rows, vets=vets, edit=edit)


@bp.route("/veterinarai/<int:vet_id>", methods=("POST",))
@login_required("admin")
def update_vet(vet_id):
    db = get_db()
    clinic_id = request.form.get("clinic_id", type=int)
    if not db.execute("SELECT 1 FROM clinics WHERE id = ?", (clinic_id,)).fetchone():
        abort(400)
    db.execute("UPDATE vets SET clinic_id = ?, specialization = ? WHERE id = ?",
               (clinic_id, request.form.get("specialization", "").strip() or None, vet_id))
    db.commit()
    flash("Veterinaro duomenys atnaujinti.", "success")
    return redirect(url_for("admin.clinics"))
