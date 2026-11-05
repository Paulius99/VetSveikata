"""Prisijungusio naudotojo įkėlimas, prieigos teisės pagal roles ir CSRF apsauga."""
import functools
import secrets

from flask import abort, current_app, g, redirect, request, session, url_for

from .db import get_db


def init_app(app):
    @app.before_request
    def load_user():
        g.user = None
        g.vet = None
        uid = session.get("user_id")
        if uid is None:
            return
        user = get_db().execute("SELECT * FROM users WHERE id = ? AND active = 1", (uid,)).fetchone()
        if user is None:
            session.clear()
            return
        g.user = user
        if user["role"] == "vet":
            g.vet = get_db().execute(
                "SELECT v.*, c.name AS clinic_name FROM vets v JOIN clinics c ON c.id = v.clinic_id WHERE v.user_id = ?",
                (uid,),
            ).fetchone()

    @app.before_request
    def check_csrf():
        if not current_app.config.get("CSRF_ENABLED") or request.method != "POST":
            return
        token = session.get("csrf_token")
        if not token or token != request.form.get("csrf_token"):
            abort(400, "Netinkamas formos saugos raktas.")

    @app.context_processor
    def inject_csrf():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return {"csrf_token": session["csrf_token"]}


def login_required(*roles):
    """Leidžia vaizdą tik prisijungusiems naudotojams; jei nurodytos rolės, tik toms rolėms."""

    def decorator(view):
        @functools.wraps(view)
        def wrapped(**kwargs):
            if g.user is None:
                return redirect(url_for("auth.login", next=request.path))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(**kwargs)

        return wrapped

    return decorator


def vet_has_patient(vet_id, pet_id):
    row = get_db().execute(
        "SELECT 1 FROM appointments WHERE vet_id = ? AND pet_id = ? AND status <> 'cancelled' LIMIT 1",
        (vet_id, pet_id),
    ).fetchone()
    return row is not None


def get_pet_or_403(pet_id, write=False):
    """Grąžina augintinį, jei naudotojas turi teisę jį matyti (write: keisti).

    Šeimininkas mato ir keičia tik savo augintinius. Veterinaras mato tik savo pacientus
    (augintinius, kurie turi pas jį vizitą). Administratorius mato visus, bet nekeičia.
    """
    pet = get_db().execute(
        "SELECT p.*, u.full_name AS owner_name, u.email AS owner_email, u.phone AS owner_phone "
        "FROM pets p JOIN users u ON u.id = p.owner_id WHERE p.id = ?",
        (pet_id,),
    ).fetchone()
    if pet is None:
        abort(404)
    role = g.user["role"]
    if role == "owner" and pet["owner_id"] == g.user["id"]:
        return pet
    if write:
        abort(403)
    if role == "admin":
        return pet
    if role == "vet" and vet_has_patient(g.vet["id"], pet_id):
        return pet
    abort(403)
