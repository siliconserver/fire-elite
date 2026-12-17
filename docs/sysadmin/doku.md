# Doku bauen

Diese Doku liegt als Markdown im Ordner `docs/` des Repositorys und wird mit
[MkDocs](https://www.mkdocs.org/) und dem Theme
[Material for MkDocs](https://squidfunk.github.io/mkdocs-material/) gebaut. Der Docker-Build
erledigt das automatisch; die App liefert die fertigen Seiten unter `/docs` aus, ohne
Anmeldung und ohne Inhalte von fremden Servern.

Lokal ansehen und bearbeiten:

```bash
pip install -r docs/requirements.txt
mkdocs serve
```

Dann `http://127.0.0.1:8000` öffnen. `mkdocs build` legt die Seiten in `site/` ab; startet
man die App danach lokal aus `app/`, liefert sie diese ebenfalls unter `/docs` aus.

Welche Doku-Seite der Link **Hilfe** im Footer öffnet, steht in
`app/rechtliches.py` (`DOKU_SEITEN`). Verbesserungen an der Doku gern als Pull Request.
