# Aktualisieren

## Aus der App (ab 1.38)

Als Elite-Admin öffnest du im Menü **Über Fire Elite**. Neben dem Stand steht
**Auf Updates prüfen**; gibt es eine neue Version, wird daraus **Update installieren**.
Ein Klick lädt das neue Image und startet Elite neu, die Seite lädt danach von selbst.
Andere Benutzer sehen nur den Hinweis „Update verfügbar“, aber keine Knöpfe.

Dafür braucht es einmalig den kleinen Container `updater` aus der `docker-compose.yml`. Er
startet nur mit dem Profil `updater`, am einfachsten dauerhaft in der `.env`:

```bash
COMPOSE_PROFILES=updater          # mit Signal: COMPOSE_PROFILES=updater,signal
```

Danach einmal `docker compose up -d`. Wer schon länger dabei ist, holt sich vorher die
neue `docker-compose.yml` aus dem [Release](https://github.com/siliconserver/fire-elite/releases/latest).

So funktioniert es:

- Die App selbst bekommt keinen Zugriff auf Docker. Sie legt beim Klick nur eine Anforderung
  in `./data/update` ab.
- Der Updater schaut alle fünf Sekunden nach. Er startet dann einen kurzlebigen Container, der
  im Projektordner `docker compose pull && docker compose up -d` ausführt, also genau das,
  was du sonst von Hand tippst, mit derselben `.env`.
- Die Ausgabe steht danach auf der Seite (und in `./data/update/update.log`), ein
  fehlgeschlagenes Update wird rot angezeigt.

!!! warning "Docker-Socket"
    Der Updater hat Zugriff auf `/var/run/docker.sock` und damit volle Rechte auf dem Server.
    Wer das nicht möchte, lässt das Profil weg und aktualisiert wie unten von Hand. Die Seite
    zeigt dann den Befehl statt des Knopfs.

Läuft der Updater nicht (`docker compose ps`), zeigt „Über Fire Elite“ wie bisher den Befehl
zum Kopieren. Ist in der `.env` eine feste Version bei `ELITE_TAG` eingetragen, holt auch der
Knopf nichts Neueres; die Seite weist darauf hin.

## Von Hand

Im Ordner mit der `docker-compose.yml`:

```bash
docker compose pull && docker compose up -d
```

Wer Signal nutzt und es nicht in `COMPOSE_PROFILES` eingetragen hat, hängt `--profile signal`
an beide Befehle:

```bash
docker compose --profile signal pull && docker compose --profile signal up -d
```

Änderungen an der Datenbank spielt Elite beim Start selbst ein (seit 1.33 mit Alembic);
es gibt keine manuellen Migrationsschritte. Den Stand zeigt
`docker compose exec app alembic current`. Das gilt auch nach dem Einspielen eines älteren
Backups: Elite bringt die Datenbank danach wieder auf den neuesten Stand.

!!! tip "Vorher sichern"
    Lass vor einem Update als Elite-Admin unter Backups **Jetzt sichern** laufen. Dann kannst
    du notfalls auf den alten Stand zurück.

## Feste Version

Standardmäßig läuft das neueste Release (`ELITE_TAG=latest`). Für eine feste Version trägst
du sie in der `.env` ein, z.B. `ELITE_TAG=1.22`, und führst die Befehle oben aus. So geht es
auch zurück auf eine ältere Version, solange die Datenbank zu ihr passt. Für den Schritt zurück
spielst du am sichersten das Backup ein, das vor dem Update entstanden ist.

## Woher weiß ich, dass es ein Update gibt?

Die App fragt höchstens alle sechs Stunden bei GitHub nach und zeigt dann oben
**Update verfügbar**. Der Elite-Admin kann auf „Über Fire Elite“ mit **Auf Updates prüfen**
sofort nachsehen und sieht dort den Knopf **Update installieren** bzw. den Befehl zum
Aktualisieren. Was sich geändert hat, steht dort und im
[Changelog](https://github.com/siliconserver/fire-elite/blob/main/CHANGELOG.md).
