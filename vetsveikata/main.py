"""Pradinis puslapis: suvestinė pagal naudotojo rolę."""
from datetime import date, datetime, timedelta

from flask import Blueprint, g, redirect, render_template, url_for

from .db import get_db

bp = Blueprint("main", __name__)


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@bp.route("/")
def index():
    if g.user is None:
        return redirect(url_for("auth.login"))
    db = get_db()
    role = g.user["role"]

    if role == "owner":
        pets = db.execute("SELECT * FROM pets WHERE owner_id = ? ORDER BY name", (g.user["id"],)).fetchall()
        upcoming = db.execute(
            "SELECT a.*, p.name AS pet_name, u.full_name AS vet_name, c.name AS clinic_name "
            "FROM appointments a JOIN pets p ON p.id = a.pet_id JOIN vets v ON v.id = a.vet_id "
            "JOIN users u ON u.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
            "WHERE p.owner_id = ? AND a.status = 'booked' AND a.starts_at >= ? ORDER BY a.starts_at",
            (g.user["id"], now_str()),
        ).fetchall()
        due = db.execute(
            "SELECT vc.*, p.name AS pet_name FROM vaccinations vc JOIN pets p ON p.id = vc.pet_id "
            "WHERE p.owner_id = ? AND vc.next_due IS NOT NULL AND vc.next_due <= ? ORDER BY vc.next_due",
            (g.user["id"], (date.today() + timedelta(days=30)).isoformat()),
        ).fetchall()
        return render_template("main/owner.html", pets=pets, upcoming=upcoming, due=due, today=date.today().isoformat())

    if role == "vet":
        rows = db.execute(
            "SELECT a.*, p.name AS pet_name, p.species, u.full_name AS owner_name "
            "FROM appointments a JOIN pets p ON p.id = a.pet_id JOIN users u ON u.id = p.owner_id "
            "WHERE a.vet_id = ? AND a.status = 'booked' AND a.starts_at >= ? AND a.starts_at < ? ORDER BY a.starts_at",
            (g.vet["id"], date.today().isoformat(), (date.today() + timedelta(days=7)).isoformat()),
        ).fetchall()
        patients = db.execute(
            "SELECT COUNT(DISTINCT pet_id) FROM appointments WHERE vet_id = ? AND status <> 'cancelled'", (g.vet["id"],)
        ).fetchone()[0]
        return render_template("main/vet.html", rows=rows, patients=patients, today=date.today().isoformat())

    stats = {
        "Naudotojai": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "Klinikos": db.execute("SELECT COUNT(*) FROM clinics").fetchone()[0],
        "Veterinarai": db.execute("SELECT COUNT(*) FROM vets").fetchone()[0],
        "Augintiniai": db.execute("SELECT COUNT(*) FROM pets").fetchone()[0],
        "Rezervuoti vizitai": db.execute("SELECT COUNT(*) FROM appointments WHERE status = 'booked'").fetchone()[0],
        "Išsiųsti priminimai": db.execute("SELECT COUNT(*) FROM reminders").fetchone()[0],
    }
    return render_template("main/admin.html", stats=stats)
