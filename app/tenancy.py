"""Mandantentrennung (Issue #27).

Jede Datenbank-Session kennt ihren Mandanten in session.info["tenant_id"].
Alle ORM-Abfragen auf mandantenbezogene Tabellen bekommen dann automatisch
"tenant_id = <Mandant>" angehängt, neue Zeilen bekommen den Mandanten beim
Speichern gesetzt. So kann eine vergessene Filterbedingung keine fremden
Daten zeigen.

- Webanfragen: current_user() in main.py setzt den Mandanten des Logins.
  Beim Elite-Admin ist er None, er sieht damit nur Zeilen ohne Mandant (die
  globalen Einstellungen und andere Elite-Admins), aber keine Mandantendaten.
- Ohne gesetzten Mandanten liefert jede Abfrage nichts (sicherer Standard).
- Systemcode (Start, Migration, Scheduler, Mandantenverwaltung) öffnet eine
  Session mit system_session() oder nutzt .execution_options(all_tenants=True)
  für einzelne Abfragen.
"""
from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria

import models
from database import SessionLocal

TENANT_MODELS = (
    models.Einsatz, models.Einsatzmittel, models.Settings, models.User,
    models.AtemschutzPass, models.AtemschutzEintrag,
    models.Personalakte, models.AkteEintrag, models.Uebung, models.Funktion,
)
_NO_TENANT = -1  # gibt es nie: ohne Mandant keine Treffer

ALL_TENANTS = {"all_tenants": True}


@event.listens_for(Session, "do_orm_execute")
def _add_tenant_filter(state):
    if not (state.is_select or state.is_update or state.is_delete):
        return
    if state.execution_options.get("all_tenants") or state.session.info.get("all_tenants"):
        return
    tid = state.session.info.get("tenant_id", _NO_TENANT)
    for model in TENANT_MODELS:
        if tid is None:
            # Elite-Admin: nur Zeilen ohne Mandant ("= NULL" wäre nie wahr)
            criteria = lambda cls: cls.tenant_id.is_(None)  # noqa: E731
        else:
            criteria = lambda cls: cls.tenant_id == tid  # noqa: E731
        state.statement = state.statement.options(
            with_loader_criteria(model, criteria, include_aliases=True, track_closure_variables=True)
        )


@event.listens_for(Session, "before_flush")
def _set_tenant_on_new_rows(session, flush_context, instances):
    if session.info.get("all_tenants"):
        return
    tid = session.info.get("tenant_id", _NO_TENANT)
    for obj in session.new:
        if isinstance(obj, TENANT_MODELS) and getattr(obj, "tenant_id", None) is None:
            if tid == _NO_TENANT:
                if not isinstance(obj, (models.Settings, models.User)):
                    raise RuntimeError("Kein Mandant gesetzt")
                continue
            obj.tenant_id = tid


def set_tenant(db: Session, tenant_id):
    """Mandant für alle folgenden Abfragen dieser Session (None = Elite-Admin)."""
    db.info.pop("all_tenants", None)
    db.info["tenant_id"] = tenant_id


def tenant_session(tenant_id) -> Session:
    db = SessionLocal()
    set_tenant(db, tenant_id)
    return db


def system_session() -> Session:
    """Session ohne Mandantenfilter, nur für Systemaufgaben."""
    db = SessionLocal()
    db.info["all_tenants"] = True
    return db
