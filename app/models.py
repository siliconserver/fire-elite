import enum

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base


class Role(str, enum.Enum):
    admin = "admin"
    viewer = "viewer"


class Tenant(Base):
    """Mandant (Issue #27): eigene Einsätze, Fahrzeuge, Einstellungen, Benutzer
    und Bilder. Mandanten sehen gegenseitig nichts, siehe tenancy.py."""

    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True)
    name = Column(String(128), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    # Benutzernamen sind über alle Mandanten eindeutig, der Login braucht keinen Mandanten
    username = Column(String(64), unique=True, nullable=False, index=True)
    # Mandant des Benutzers; leer nur beim Elite-Admin
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, index=True)
    # Elite-Admin: verwaltet nur Mandanten und Backups, sieht keine Mandantendaten
    elite = Column(Boolean, nullable=False, default=False, server_default="false")
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum(Role), nullable=False, default=Role.viewer)

    totp_secret = Column(String(32), nullable=True)
    totp_enabled = Column(Boolean, nullable=False, default=False)

    # Farbschema: "system" folgt der Einstellung des Betriebssystems
    theme = Column(String(8), nullable=False, default="system", server_default="system")
    # Akzentfarbe (Buttons, Links, Diagramme), siehe ACCENTS in main.py
    accent = Column(String(16), nullable=False, default="orange", server_default="orange")
    # Design (1.34): Formen, Schrift und Dichte, unabhängig von Hell/Dunkel und Akzentfarbe
    design = Column(String(16), nullable=False, default="standard", server_default="standard")

    # Handynummer im internationalen Format (+491701234567)
    phone = Column(String(20), nullable=True)
    # Chat-ID nach „Telegram verbinden“ im Profil
    telegram_chat_id = Column(String(32), nullable=True)
    # E-Mail-Adresse für Benachrichtigungen (Issue #43)
    email = Column(String(255), nullable=True)
    # eingeschaltete Benachrichtigungskanäle, kommagetrennt (z.B. "telegram,signal"), siehe notifier.py
    notify_channels = Column(String(255), nullable=False, default="", server_default="")

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Art(str, enum.Enum):
    th = "TH"
    brand = "Brand"
    dienstleistung = "Dienstleistung"
    gefahrstoffe = "Gefahrstoffe"


# Funktionen im Einsatz und in der Übung sind seit 1.36 je Mandant einstellbar
# (Issue #72, Tabelle funktionen). Zwei davon steuern Logik und tragen deshalb
# eine feste Kennung: „AGT“ (Atemschutzpass, Zeit unter Atemschutz) und „In
# Bereitstellung“ (Einsatz ohne eingesetzt). Sie lassen sich umbenennen, aber
# nicht löschen.
FUNKTION_AGT = "agt"
FUNKTION_BEREITSTELLUNG = "bereitstellung"
# Grundausstattung eines neuen Mandanten, in dieser Reihenfolge
STANDARD_FUNKTIONEN = (
    ("TM", None),
    ("AGT", FUNKTION_AGT),
    ("MA", None),
    ("FEZ", None),
    ("GF", None),
    ("EL", None),
    ("In Bereitstellung", FUNKTION_BEREITSTELLUNG),
)


class Funktion(Base):
    __tablename__ = "funktionen"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_funktionen_tenant_name"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(64), nullable=False)
    # FUNKTION_AGT, FUNKTION_BEREITSTELLUNG oder leer (eigene Funktion)
    kennung = Column(String(16), nullable=True)
    # Reihenfolge in den Auswahllisten
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    @property
    def is_agt(self):
        return self.kennung == FUNKTION_AGT

    @property
    def is_bereitstellung(self):
        return self.kennung == FUNKTION_BEREITSTELLUNG


# Reserviertes Einsatzmittel für Einsätze mit eingesetzt == False. Wird beim
# Start angelegt und serverseitig erzwungen, damit es nicht gelöscht werden kann.
BEREITSTELLUNG_EINSATZMITTEL = "In Bereitstellung"


class AgtGeraet(str, enum.Enum):
    pa = "PA"
    filter = "Filter"
    csa = "CSA"


class Einsatzmittel(Base):
    __tablename__ = "einsatzmittel"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_einsatzmittel_tenant_name"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    einsaetze = relationship("Einsatz", back_populates="einsatzmittel")


class Einsatz(Base):
    __tablename__ = "einsaetze"
    __table_args__ = (UniqueConstraint("tenant_id", "nummer", name="uq_einsaetze_tenant_nummer"),)

    # id ist der reine Datenbank-Primärschlüssel, unveränderlich.
    # nummer ist die fortlaufende, vom Nutzer sichtbare/editierbare
    # Einsatznummer - getrennt voneinander, damit ein nachträglich
    # eingefügter Einsatz alle folgenden Nummern verschieben kann,
    # ohne dass sich die interne Identität der Zeilen ändert.
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    # eindeutig je Mandant (uq_einsaetze_tenant_nummer)
    nummer = Column(Integer, nullable=False, index=True)

    start = Column(DateTime(timezone=True), nullable=False)
    ende = Column(DateTime(timezone=True), nullable=False)

    ort = Column(String(255), nullable=False)
    # genaue Einsatzstelle für die Karte (#35): Adresse wie eingegeben, Position
    # aus der Suche oder von Hand verschobenen Stecknadel
    adresse = Column(String(255), nullable=True)
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)
    art = Column(Enum(Art), nullable=False)
    funktion_id = Column(Integer, ForeignKey("funktionen.id", ondelete="RESTRICT"), nullable=False)
    funktion = relationship("Funktion", lazy="joined")
    eingesetzt = Column(Boolean, nullable=False, default=True)
    alarmierung = Column(String(255), nullable=False)
    bemerkungen = Column(Text, nullable=True)

    einsatzmittel_id = Column(
        Integer, ForeignKey("einsatzmittel.id", ondelete="RESTRICT"), nullable=True
    )
    einsatzmittel = relationship("Einsatzmittel", back_populates="einsaetze")

    # nur befüllt, wenn die Funktion AGT ist
    angeschnauft = Column(Boolean, nullable=True)
    # nur befüllt, wenn angeschnauft == True
    agt = Column(Enum(AgtGeraet), nullable=True)
    # Zeit unter Atemschutz in Minuten, nur wenn angeschnauft (Atemschutzpass, #32)
    agt_dauer_min = Column(Integer, nullable=True)

    # Ordner der Erinnerungsbilder relativ zu PICTURES_DIR (siehe pictures.py),
    # leer solange es keine Bilder gibt
    bilder_ordner = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


DEFAULT_WEEKLY_REPORT_SUBJECT = "Wöchentlicher Einsatz-Report"
DEFAULT_WEEKLY_REPORT_INTRO = (
    "Hallo,\n\nhier der wöchentliche Überblick über die Einsätze der letzten 7 Tage:\n"
)


class Settings(Base):
    """Einstellungen: eine Zeile je Mandant (Wochenreport) und eine Zeile ohne
    Mandant für den Elite-Admin (Backup-Zeit und -Aufbewahrung)."""

    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, autoincrement=False)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, unique=True)

    # Empfänger des wöchentlichen Reports
    admin_email = Column(String(255), nullable=True)
    # Bundesland für Dienstgrade/Funktionen der Personalakte (Issue #41): RP, BW
    bundesland = Column(String(4), nullable=True)

    # SMTP-Server, nur in der globalen Zeile (Elite-Admin, Issue #43); leer = .env
    smtp_host = Column(String(255), nullable=True)
    smtp_port = Column(Integer, nullable=True)
    smtp_user = Column(String(255), nullable=True)
    smtp_password = Column(String(255), nullable=True)
    smtp_from = Column(String(255), nullable=True)
    smtp_from_name = Column(String(255), nullable=True)  # Anzeigename, z. B. „ELITE“
    smtp_tls = Column(String(8), nullable=True)  # starttls, ssl, none
    # Footer (Issue #51), nur in der globalen Zeile: Impressum und Datenschutz
    # als eigene Seite (Text) oder Link (URL), Freitext direkt im Footer
    footer_impressum = Column(Text, nullable=True)
    footer_datenschutz = Column(Text, nullable=True)
    footer_freitext = Column(Text, nullable=True)
    # Jahresrückblick (Issue #43): zuletzt automatisch verschicktes Jahr je Mandant
    rueckblick_gesendet = Column(Integer, nullable=True)

    # Zeitplan (jeweils "HH:MM", 24h)
    weekly_report_day = Column(String(3), nullable=False, default="mon")  # mon..sun
    weekly_report_time = Column(String(5), nullable=False, default="07:00")
    backup_time = Column(String(5), nullable=False, default="03:00")
    backup_retention = Column(Integer, nullable=False, default=14)

    # E-Mail-Texte
    weekly_report_subject = Column(Text, nullable=False, default=DEFAULT_WEEKLY_REPORT_SUBJECT)
    weekly_report_intro = Column(Text, nullable=False, default=DEFAULT_WEEKLY_REPORT_INTRO)

    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# ------------------------------------------------ Atemschutzpass (Issue #32)

class AtemschutzPass(Base):
    """Stammdaten des Atemschutzpasses, einer je Mandant."""

    __tablename__ = "atemschutz_pass"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True)
    name = Column(String(128), nullable=True)
    geburtsdatum = Column(Date, nullable=True)
    feuerwehr = Column(String(255), nullable=True)
    agt_lehrgang = Column(Date, nullable=True)
    csa_lehrgang = Column(Date, nullable=True)
    # bereits verschickte Erinnerungen, je Prüfpunkt "<stufe>:<gültig bis>", JSON
    erinnerungen = Column(Text, nullable=False, default="{}", server_default="{}")

    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# Eintragsarten im Pass. Realeinsätze kommen nicht aus dieser Tabelle, sondern
# direkt aus den Einsätzen (Funktion AGT, angeschnauft).
EINTRAG_ARTEN = {
    "einsatzuebung": "Einsatzübung",
    "belastungsuebung": "Belastungsübung",
    "uvv": "UVV-Unterweisung",
    "g26": "G26 (Eignungsuntersuchung)",
    "fortbildung": "Atemschutz-Fortbildung",
    "sonstiges": "Sonstiges",
}


class AtemschutzEintrag(Base):
    __tablename__ = "atemschutz_eintraege"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    art = Column(String(32), nullable=False)
    # Datum der Übung bzw. bei G26 das Ausstellungsdatum
    datum = Column(Date, nullable=False)
    # nur bei G26: Ablaufdatum laut Bescheinigung
    gueltig_bis = Column(Date, nullable=True)
    ort = Column(String(255), nullable=True)
    geraet = Column(Enum(AgtGeraet), nullable=True)
    dauer_min = Column(Integer, nullable=True)
    bemerkung = Column(Text, nullable=True)
    # Nachweis (Foto oder PDF), z. B. die G26-Bescheinigung (1.34), im Ordner
    # personalakte/nachweise/atemschutz/ des Mandanten
    nachweis = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------- Personalakte (Issue #41)

class Personalakte(Base):
    """Stammdaten der Personalakte, eine je Mandant. Name, Geburtsdatum und
    Feuerwehr standen bis 1.18 im Atemschutzpass."""

    __tablename__ = "personalakten"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, unique=True)
    name = Column(String(128), nullable=True)
    geburtsdatum = Column(Date, nullable=True)
    feuerwehr = Column(String(255), nullable=True)
    eintritt = Column(Date, nullable=True)
    # Dateiname des Fotos im Ordner personalakte/ des Mandanten
    foto = Column(String(255), nullable=True)
    # bereits verschickte Erinnerungen (Führerscheine), JSON wie beim Atemschutzpass
    erinnerungen = Column(Text, nullable=False, default="{}", server_default="{}")

    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# Bereiche der Akte. Atemschutz-Nachweise (G26, UVV, …) bleiben in
# atemschutz_eintraege und werden in der Akte nur gepflegt.
AKTE_BEREICHE = {
    "lehrgang": "Lehrgang / Qualifikation",
    "fuehrerschein": "Führerschein",
    "verpflichtung": "Verpflichtung",
    "befoerderung": "Beförderung",
    "bestellung": "Bestellung / Funktion",
    "auszeichnung": "Auszeichnung / Ehrung",
}
LAUFBAHN_BEREICHE = ("verpflichtung", "befoerderung", "bestellung", "auszeichnung")


class AkteEintrag(Base):
    __tablename__ = "akte_eintraege"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    bereich = Column(String(32), nullable=False)
    # Lehrgang, Führerscheinklasse, Dienstgrad, Funktion oder Auszeichnung
    titel = Column(String(255), nullable=False)
    # Lehrgang am / Erwerb / befördert am / bestellt ab / verliehen am
    datum = Column(Date, nullable=True)
    # Führerschein gültig bis / Bestellung bis
    bis = Column(Date, nullable=True)
    # Ort bzw. bei Auszeichnungen „verliehen von“
    ort = Column(String(255), nullable=True)
    bemerkung = Column(Text, nullable=True)
    # Nachweis (Foto oder PDF) im Ordner personalakte/nachweise/ des Mandanten
    nachweis = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ------------------------------------------------------- Übungen (Issue #42)

UEBUNG_ARTEN = {
    "uebungsdienst": "Übungsdienst",
    "atemschutzuebung": "Atemschutzübung",
    "einsatzuebung": "Einsatzübung",
    "sonderdienst": "Sonderdienst",
    "sonstiges": "Sonstiges",
}


class Uebung(Base):
    """Übungen und Dienste, getrennt von den Einsätzen. Eine Übung mit Funktion
    AGT und „angeschnauft“ zählt im Atemschutzpass als Einsatzübung."""

    __tablename__ = "uebungen"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    start = Column(DateTime(timezone=True), nullable=False, index=True)
    ende = Column(DateTime(timezone=True), nullable=False)
    thema = Column(String(255), nullable=False)
    art = Column(String(32), nullable=False, default="uebungsdienst")
    ort = Column(String(255), nullable=True)
    funktion_id = Column(Integer, ForeignKey("funktionen.id", ondelete="RESTRICT"), nullable=True)
    funktion = relationship("Funktion", lazy="joined")
    angeschnauft = Column(Boolean, nullable=False, default=False)
    agt = Column(Enum(AgtGeraet), nullable=True)
    agt_dauer_min = Column(Integer, nullable=True)
    bemerkung = Column(Text, nullable=True)
    # Bilderordner relativ zum Ordner des Mandanten, z.B. uebungen/2026/03/14/12
    bilder_ordner = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def art_label(self):
        return UEBUNG_ARTEN.get(self.art, self.art)

    @property
    def zaehlt_atemschutz(self):
        return bool(self.funktion and self.funktion.is_agt and self.angeschnauft)
