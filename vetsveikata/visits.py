"""3 modulis: registracija vizitams (klinikos, laisvi laikai, rezervavimas, atšaukimas, kalendorius)."""
import sqlite3
from datetime import date, datetime, time, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import get_db
from .security import login_required

bp = Blueprint("visits", __name__)

WORK_START = time(9, 0)
WORK_END = time(17, 0)
SLOT_MINUTES = 30
BOOKING_HORIZON_DAYS = 30


def day_slots(day: date):
    """Visi darbo dienos laikai (pirmadienis-penktadienis, 09:00-16:30 kas 30 min.)."""
    if day.weekday() >= 5:
        return []
    slots, t = [], datetime.combine(day, WORK_START)
    end = datetime.combine(day, WORK_END)
    while t < end:
        slots.append(t)
        t += timedelta(minutes=SLOT_MINUTES)
    return slots


def free_slots(vet_id, day: date):
    taken = {
        r["starts_at"]
        for r in get_db().execute(
            "SELECT starts_at FROM appointments WHERE vet_id = ? AND status <> 'cancelled' AND starts_at LIKE ?",
            (vet_id, f"{day.isoformat()}%"),
        )
    }
    now = datetime.now()
    return [s for s in day_slots(day) if s > now and s.strftime("%Y-%m-%d %H:%M") not in taken]


def is_valid_slot(starts_at: str):
    try:
        t = datetime.strptime(starts_at, "%Y-%m-%d %H:%M")
    except ValueError:
        return False
    return (t in day_slots(t.date()) and t > datetime.now()
            and t.date() <= date.today() + timedelta(days=BOOKING_HORIZON_DAYS))


def all_vets():
    return get_db().execute(
        "SELECT v.id, v.specialization, u.full_name, c.name AS clinic_name, c.address, c.phone "
        "FROM vets v JOIN users u ON u.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
        "WHERE u.active = 1 ORDER BY c.name, u.full_name"
    ).fetchall()


@bp.route("/klinikos")
@login_required()
def clinics():
    db = get_db()
    clinic_rows = db.execute("SELECT * FROM clinics ORDER BY name").fetchall()
    return render_template("visits/clinics.html", clinics=clinic_rows, vets=all_vets())


@bp.route("/vizitai/rezervuoti", methods=("GET", "POST"))
@login_required("owner")
def book():
    db = get_db()
    pets = db.execute("SELECT * FROM pets WHERE owner_id = ? ORDER BY name", (g.user["id"],)).fetchall()
    if request.method == "POST":
        f = request.form
        pet_id = f.get("pet_id", type=int)
        vet_id = f.get("vet_id", type=int)
        starts_at = f.get("starts_at", "")
        pet = db.execute("SELECT * FROM pets WHERE id = ? AND owner_id = ?", (pet_id, g.user["id"])).fetchone()
        vet = db.execute("SELECT * FROM vets WHERE id = ?", (vet_id,)).fetchone()
        if pet is None or vet is None:
            flash("Pasirinkite savo augintinį ir veterinarą.", "danger")
        elif not is_valid_slot(starts_at):
            flash("Pasirinktas laikas negalimas.", "danger")
        else:
            try:
                db.execute("INSERT INTO appointments (pet_id, vet_id, starts_at, reason) VALUES (?, ?, ?, ?)",
                           (pet_id, vet_id, starts_at, f.get("reason", "").strip() or None))
                db.commit()
                flash(f"Vizitas rezervuotas: {starts_at}.", "success")
                return redirect(url_for("visits.my_appointments"))
            except sqlite3.IntegrityError:
                flash("Šis laikas ką tik buvo užimtas. Pasirinkite kitą.", "danger")
        return redirect(url_for("visits.book", vet_id=vet_id, day=starts_at[:10], pet_id=pet_id))

    vet_id = request.args.get("vet_id", type=int)
    try:
        day = date.fromisoformat(request.args.get("day", ""))
    except ValueError:
        day = date.today()
    day = min(max(day, date.today()), date.today() + timedelta(days=BOOKING_HORIZON_DAYS))
    slots = free_slots(vet_id, day) if vet_id else []
    return render_template(
        "visits/book.html", pets=pets, vets=all_vets(), vet_id=vet_id, day=day, slots=slots,
        pet_id=request.args.get("pet_id", type=int), min_day=date.today().isoformat(),
        max_day=(date.today() + timedelta(days=BOOKING_HORIZON_DAYS)).isoformat(),
    )


@bp.route("/vizitai")
@login_required("owner")
def my_appointments():
    rows = get_db().execute(
        "SELECT a.*, p.name AS pet_name, u.full_name AS vet_name, c.name AS clinic_name, c.address "
        "FROM appointments a JOIN pets p ON p.id = a.pet_id JOIN vets v ON v.id = a.vet_id "
        "JOIN users u ON u.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
        "WHERE p.owner_id = ? ORDER BY a.starts_at DESC",
        (g.user["id"],),
    ).fetchall()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return render_template("visits/my.html", upcoming=[r for r in reversed(rows) if r["starts_at"] >= now],
                           past=[r for r in rows if r["starts_at"] < now], now=now)


@bp.route("/vizitai/<int:appointment_id>/atsaukti", methods=("POST",))
@login_required("owner")
def cancel(appointment_id):
    db = get_db()
    a = db.execute(
        "SELECT a.* FROM appointments a JOIN pets p ON p.id = a.pet_id WHERE a.id = ? AND p.owner_id = ?",
        (appointment_id, g.user["id"]),
    ).fetchone()
    if a is None:
        abort(404)
    if a["status"] != "booked" or a["starts_at"] < datetime.now().strftime("%Y-%m-%d %H:%M"):
        flash("Atšaukti galima tik būsimą rezervuotą vizitą.", "warning")
    else:
        db.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appointment_id,))
        db.commit()
        flash("Vizitas atšauktas, laikas atlaisvintas.", "info")
    return redirect(url_for("visits.my_appointments"))


@bp.route("/kalendorius")
@login_required("vet")
def calendar():
    """Veterinaro savaitės vizitų kalendorius."""
    week = request.args.get("savaite", 0, type=int)
    monday = date.today() - timedelta(days=date.today().weekday()) + timedelta(weeks=week)
    days = [monday + timedelta(days=i) for i in range(5)]
    rows = get_db().execute(
        "SELECT a.*, p.name AS pet_name, p.species, u.full_name AS owner_name, u.phone AS owner_phone "
        "FROM appointments a JOIN pets p ON p.id = a.pet_id JOIN users u ON u.id = p.owner_id "
        "WHERE a.vet_id = ? AND a.starts_at >= ? AND a.starts_at < ? ORDER BY a.starts_at",
        (g.vet["id"], monday.isoformat(), (monday + timedelta(days=7)).isoformat()),
    ).fetchall()
    by_day = {d: [r for r in rows if r["starts_at"].startswith(d.isoformat())] for d in days}
    return render_template("visits/calendar.html", by_day=by_day, week=week, monday=monday,
                           today=date.today())
