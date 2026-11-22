"""4 modulis: priminimai el. paštu, svorio kitimo grafikas, sveikatos kortelės eksportas į PDF."""
import os
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage

from flask import Blueprint, Response, current_app, flash, g, redirect, render_template, url_for
from markupsafe import Markup, escape

from .db import get_db
from .security import get_pet_or_403, login_required

bp = Blueprint("reminders", __name__)


# ---------------------------------------------------------------- priminimai

def deliver(recipient, subject, body):
    """Išsiunčia laišką per SMTP. Grąžina True, jei išsiųsta; False, jei SMTP nesukonfigūruotas."""
    cfg = current_app.config
    if not cfg.get("MAIL_SERVER"):
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg["MAIL_SENDER"], recipient, subject
    msg.set_content(body)
    with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=10) as smtp:
        smtp.starttls()
        if cfg.get("MAIL_USERNAME"):
            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
        smtp.send_message(msg)
    return True


def send_due_reminders(today: date):
    """Siunčia po vieną priminimą apie kiekvieną artėjančią vakcinaciją ir vizitą. Grąžina naujų skaičių."""
    db = get_db()
    cfg = current_app.config
    vacc_until = (today + timedelta(days=cfg["VACCINATION_REMINDER_DAYS"])).isoformat()
    appt_until = (today + timedelta(days=cfg["APPOINTMENT_REMINDER_DAYS"] + 1)).isoformat()
    candidates = []

    for r in db.execute(
        "SELECT vc.id, vc.name, vc.next_due, p.name AS pet_name, u.id AS user_id, u.email, u.full_name "
        "FROM vaccinations vc JOIN pets p ON p.id = vc.pet_id JOIN users u ON u.id = p.owner_id "
        "WHERE vc.next_due BETWEEN ? AND ? AND u.active = 1 "
        "AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.kind = 'vaccination' AND r.ref_id = vc.id)",
        (today.isoformat(), vacc_until),
    ):
        candidates.append((r["user_id"], "vaccination", r["id"], r["email"],
                           f"Priminimas: {r['pet_name']} vakcinacija {r['next_due']}",
                           f"Sveiki, {r['full_name']},\n\n{r['next_due']} sueina terminas pakartotinei "
                           f"vakcinacijai „{r['name']}“ jūsų augintiniui {r['pet_name']}.\n"
                           f"Užsiregistruokite vizitui VetSveikata sistemoje.\n\nVetSveikata"))

    for r in db.execute(
        "SELECT a.id, a.starts_at, p.name AS pet_name, u.id AS user_id, u.email, u.full_name, "
        "vu.full_name AS vet_name, c.name AS clinic_name, c.address "
        "FROM appointments a JOIN pets p ON p.id = a.pet_id JOIN users u ON u.id = p.owner_id "
        "JOIN vets v ON v.id = a.vet_id JOIN users vu ON vu.id = v.user_id JOIN clinics c ON c.id = v.clinic_id "
        "WHERE a.status = 'booked' AND a.starts_at >= ? AND a.starts_at < ? AND u.active = 1 "
        "AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.kind = 'appointment' AND r.ref_id = a.id)",
        (today.isoformat(), appt_until),
    ):
        candidates.append((r["user_id"], "appointment", r["id"], r["email"],
                           f"Priminimas: vizitas {r['starts_at']}",
                           f"Sveiki, {r['full_name']},\n\nprimename apie vizitą {r['starts_at']} "
                           f"su augintiniu {r['pet_name']} pas veterinarą {r['vet_name']} "
                           f"({r['clinic_name']}, {r['address']}).\n\nVetSveikata"))

    for user_id, kind, ref_id, email, subject, body in candidates:
        try:
            delivered = deliver(email, subject, body)
        except (OSError, smtplib.SMTPException) as e:
            current_app.logger.warning("Nepavyko išsiųsti laiško %s: %s", email, e)
            delivered = False
        db.execute(
            "INSERT INTO reminders (user_id, kind, ref_id, recipient, subject, body, delivered) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, kind, ref_id, email, subject, body, int(delivered)),
        )
    db.commit()
    return len(candidates)


@bp.route("/priminimai")
@login_required("owner")
def my_reminders():
    db = get_db()
    rows = db.execute("SELECT * FROM reminders WHERE user_id = ? ORDER BY sent_at DESC", (g.user["id"],)).fetchall()
    due = db.execute(
        "SELECT vc.*, p.name AS pet_name FROM vaccinations vc JOIN pets p ON p.id = vc.pet_id "
        "WHERE p.owner_id = ? AND vc.next_due IS NOT NULL ORDER BY vc.next_due",
        (g.user["id"],),
    ).fetchall()
    return render_template("reminders/mine.html", rows=rows, due=due, today=date.today().isoformat())


@bp.route("/admin/laiskai")
@login_required("admin")
def outbox():
    rows = get_db().execute(
        "SELECT r.*, u.full_name FROM reminders r JOIN users u ON u.id = r.user_id ORDER BY r.sent_at DESC, r.id DESC"
    ).fetchall()
    return render_template("reminders/outbox.html", rows=rows, smtp=bool(current_app.config.get("MAIL_SERVER")))


@bp.route("/admin/laiskai/siusti", methods=("POST",))
@login_required("admin")
def send_now():
    count = send_due_reminders(date.today())
    flash(f"Išsiųsta naujų priminimų: {count}.", "success" if count else "info")
    return redirect(url_for("reminders.outbox"))


# ---------------------------------------------------------------- svorio grafikas

def weight_chart_svg(weights, width=560, height=220):
    """Svorio kitimo grafikas kaip SVG (be išorinių bibliotekų)."""
    if len(weights) < 2:
        return None
    pad_l, pad_r, pad_t, pad_b = 48, 36, 16, 36
    values = [w["weight_kg"] for w in weights]
    lo, hi = min(values), max(values)
    if hi == lo:
        lo, hi = lo * 0.9, hi * 1.1
    span = hi - lo
    lo, hi = lo - span * 0.1, hi + span * 0.1
    n = len(weights)

    def xy(i, v):
        x = pad_l + (width - pad_l - pad_r) * i / (n - 1)
        y = pad_t + (height - pad_t - pad_b) * (1 - (v - lo) / (hi - lo))
        return round(x, 1), round(y, 1)

    pts = [xy(i, v) for i, v in enumerate(values)]
    parts = [f'<svg viewBox="0 0 {width} {height}" class="w-100" role="img" aria-label="Svorio kitimo grafikas">']
    for k in range(3):
        v = lo + (hi - lo) * k / 2
        _, y = xy(0, v)
        parts.append(f'<line x1="{pad_l}" y1="{y}" x2="{width - pad_r}" y2="{y}" stroke="#dee2e6"/>')
        parts.append(f'<text x="{pad_l - 6}" y="{y + 4}" font-size="11" text-anchor="end" fill="#6c757d">{v:.1f}</text>')
    parts.append(f'<polyline fill="none" stroke="#0d6efd" stroke-width="2.5" points="{" ".join(f"{x},{y}" for x, y in pts)}"/>')
    for (x, y), w in zip(pts, weights):
        parts.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#0d6efd"><title>{escape(w["measured_on"])}: {w["weight_kg"]} kg</title></circle>')
        parts.append(f'<text x="{x}" y="{height - 12}" font-size="10" text-anchor="middle" fill="#6c757d">{escape(w["measured_on"][2:])}</text>')
    parts.append(f'<text x="4" y="12" font-size="11" fill="#6c757d">kg</text></svg>')
    return Markup("".join(parts))


# ---------------------------------------------------------------- PDF kortelė

def build_health_card(pet, records, vaccinations, weights):
    from fpdf import FPDF

    fonts = os.path.join(current_app.root_path, "static", "fonts")
    pdf = FPDF()
    pdf.add_font("DejaVu", "", os.path.join(fonts, "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", os.path.join(fonts, "DejaVuSans-Bold.ttf"))
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_font("DejaVu", "B", 16)
    pdf.cell(0, 10, f"Augintinio sveikatos kortelė: {pet['name']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 9)
    pdf.cell(0, 6, f"Sugeneruota VetSveikata sistemoje {datetime.now():%Y-%m-%d %H:%M}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    def section(title):
        pdf.ln(2)
        pdf.set_font("DejaVu", "B", 12)
        pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DejaVu", "", 10)

    def line(label, value):
        pdf.set_font("DejaVu", "B", 10)
        pdf.cell(45, 6, label)
        pdf.set_font("DejaVu", "", 10)
        pdf.multi_cell(0, 6, str(value or "-"), new_x="LMARGIN", new_y="NEXT")

    section("Augintinis ir šeimininkas")
    line("Rūšis:", pet["species"])
    line("Veislė:", pet["breed"])
    line("Gimimo data:", pet["birth_date"])
    line("Mikroschema:", pet["microchip"])
    line("Šeimininkas:", f"{pet['owner_name']} ({pet['owner_email']})")
    if weights:
        last = weights[-1]
        line("Paskutinis svoris:", f"{last['weight_kg']} kg ({last['measured_on']})")

    section("Vakcinacijos")
    if vaccinations:
        with pdf.table(col_widths=(60, 30, 30, 50), text_align="LEFT") as table:
            table.row(["Vakcina", "Data", "Kita", "Veterinaras"])
            for v in vaccinations:
                table.row([v["name"], v["given_on"], v["next_due"] or "-", v["vet_name"]])
    else:
        pdf.cell(0, 6, "Įrašų nėra.", new_x="LMARGIN", new_y="NEXT")

    section("Sveikatos istorija")
    if not records:
        pdf.cell(0, 6, "Įrašų nėra.", new_x="LMARGIN", new_y="NEXT")
    for r in records:
        pdf.set_font("DejaVu", "B", 10)
        pdf.multi_cell(0, 6, f"{r['record_date']}  {r['vet_name']} ({r['clinic_name']})", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DejaVu", "", 10)
        for label, key in (("Aprašymas", "description"), ("Diagnozė", "diagnosis"),
                           ("Vaistai", "medications"), ("Tyrimai", "test_results")):
            if r[key]:
                pdf.multi_cell(0, 5, f"{label}: {r[key]}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
    return bytes(pdf.output())


@bp.route("/augintiniai/<int:pet_id>/kortele.pdf")
@login_required()
def health_card(pet_id):
    from .health import load_history, load_vaccinations

    pet = get_pet_or_403(pet_id)
    weights = get_db().execute("SELECT * FROM weights WHERE pet_id = ? ORDER BY measured_on", (pet_id,)).fetchall()
    data = build_health_card(pet, load_history(pet_id), load_vaccinations(pet_id), weights)
    filename = f"sveikatos_kortele_{pet_id}.pdf"
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
