# Aktualisieren

Im Ordner mit der `docker-compose.yml`:

```bash
docker compose pull && docker compose up -d
```

Wer Signal nutzt, hängt `--profile signal` an beide Befehle:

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
**Update verfügbar**. Der Elite-Admin sieht auf der Seite „Über Elite“ zusätzlich den Befehl
zum Aktualisieren. Was sich geändert hat, steht dort und im
[Changelog](https://github.com/siliconserver/fire-elite/blob/main/CHANGELOG.md).
