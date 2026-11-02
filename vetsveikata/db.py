import sqlite3
from datetime import date

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))


@click.command("init-db")
def init_db_command():
    """Sukuria tuščią duomenų bazę."""
    init_db()
    click.echo("Duomenų bazė sukurta.")


@click.command("seed-db")
def seed_db_command():
    """Sukuria duomenų bazę ir užpildo ją testiniais duomenimis."""
    from .seed import seed

    init_db()
    seed(get_db(), date.today())
    click.echo("Duomenų bazė užpildyta testiniais duomenimis.")


@click.command("send-reminders")
def send_reminders_command():
    """Išsiunčia priminimus apie artėjančias vakcinacijas ir vizitus."""
    from .reminders import send_due_reminders

    sent = send_due_reminders(date.today())
    click.echo(f"Išsiųsta priminimų: {sent}")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_db_command)
    app.cli.add_command(send_reminders_command)
