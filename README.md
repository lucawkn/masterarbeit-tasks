# Masterarbeit · Tasks

Kleine Desktop-App (Windows), um Aufgaben aus den wöchentlichen Betreuer-Meetings festzuhalten,
Antworten/Ergebnisse einzutragen und offene, spätere und erledigte Tasks im Blick zu behalten.

## Installation (einmal pro Gerät)

1. [Python 3](https://www.python.org) installieren (Haken bei „Add python.exe to PATH“).
2. Repository herunterladen: `git clone <URL>`
3. Im Ordner **`Installieren.bat`** doppelklicken.
   - Fragt nach dem Datenordner. Für denselben Stand auf mehreren Geräten einen
     synchronisierten Ordner angeben (z. B. OneDrive) – auf allen Geräten denselben.
4. Starten über **„Masterarbeit Tasks“** im Startmenü oder auf dem Desktop.
   Anheften: im Startmenü Rechtsklick → „An Taskleiste anheften“.

## Update

```
git pull
```
Danach die App einfach neu starten. Nur wenn sich `requirements.txt` geändert hat,
nochmal `Installieren.bat` ausführen.

## Daten

- Die Tasks liegen in `tasks.json` im Datenordner (eingestellt in `config.json`,
  Standard: `data/`). Sie sind **nicht** im Repository.
- Tägliche Sicherungen pro Gerät in `data/backups/`.
- Ist die App auf zwei Geräten offen, werden Änderungen pro Task zusammengeführt
  (die neuere Änderung gewinnt); die App lädt fremde Änderungen automatisch nach.
