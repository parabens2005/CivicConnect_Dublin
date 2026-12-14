# CivicConnect Dublin — V9 Simplified

Independent educational complaint-reporting prototype, not an official council service. This edition removes the external catalogue, dataset imports, asset matching and optional reverse geocoder. It keeps the original complaint workflow, three user roles, security controls, maps, notifications and analytics. The bundled instance-demo database contains the uploaded project's 64 synthetic accounts and 500 synthetic complaints. No real infrastructure dataset is included or claimed.

## Windows setup (PowerShell)
Open the extracted project directory in VS Code. Run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:CIVIC_INSTANCE = Join-Path (Get-Location) 'instance-demo'
python reset_passwords.py
python app.py
```

Choose a new password of at least 12 characters. Reset updates demo accounts only and preserves complaints. Existing demo passwords are not documented. Use the same terminal for app.py. Visit http://127.0.0.1:5000. For a fresh demo database instead, set CIVIC_INSTANCE to a new absolute directory and run `python seed_demo.py` before starting. Never use shared demo passwords in public deployments. Back up the instance directory before changes. For a separate normal empty database, unset CIVIC_INSTANCE and run `python -m flask --app app create-admin`.

| Role | Demo email |
|---|---|
| Administrator | admin1@demo.invalid |
| Citizen | citizen1@demo.invalid |
| Road Maintenance officer | officer5-1@demo.invalid |

Use the newly selected password for each. Admin Users shows exact departmental assignments. Do not publish the instance directory or passwords.

## Demonstration
1. Sign in as citizen; submit a pothole with a non-sensitive JPEG/PNG, district and coordinates (e.g. 53.339, -6.282). Select a point on the map or enter coordinates manually. Address is optional and manually entered. Note the reference.
2. Sign in as admin, search by reference, view priority and automatic department, update status or assign department. Users manages accounts and Audit shows administrative events.
3. Sign in as the Road Maintenance officer; find the report and progress it through Assigned, In progress and Resolved (start at its current status). Other departments cannot access it.
4. Return to the citizen account, view notifications and history, and optionally reopen the resolved report.
5. Show Hotspots, Trends and CSV export as administrator. Figures include simulated data, not official council statistics.

## Code and architecture
- `app.py`: Flask routes, authentication, report submission/update, internal hotspot JSON API and CSV export.
- `database.py`: SQLite connection and schema migration.
- `services.py`: category-to-department dictionary, UUID reference, coordinate validation, priority = 4 × severity + 3 × safety impact, Haversine distance for potential duplicates (same category, unresolved, within 50 m, last 7 days), coordinate rounding and Counter for hotspots.
- `operations.py`: role/department scope, in-app notifications, illustrative 24/72/168-hour service targets and resolution time. Reopening retains original deadline.
- `user_management.py`: admin account management and session revocation.
- `trends.py`: role-scoped monthly and category counts.
- `templates/`, `static/`: HTML/Jinja, CSS, JavaScript and Leaflet. Maps use OpenStreetMap tiles; browser geolocation asks permission. No API key is used. Manual coordinates work without maps. Data formats: SQLite, HTML, JSON, CSV and JPEG/PNG.
- `docs/DESIGN.md`: Mermaid design diagrams; `docs/VERIFICATION.md`: acceptance checklist.

## Testing
Run `python -m unittest discover -s tests -v`. Tests use a temporary database. All 29 tests passed in the build environment (Flask dependencies extracted from the uploaded virtual environment for verification; Pillow from local Linux environment). See test-results.txt. Windows execution, live tiles, browser geolocation and visual rendering still need local verification. This is not a production-ready public service.

## External resources and attribution
- Flask: https://flask.palletsprojects.com/
- SQLite: https://docs.python.org/3/library/sqlite3.html
- Pillow: https://pillow.readthedocs.io/
- Leaflet: https://leafletjs.com/
- OpenStreetMap: https://www.openstreetmap.org/copyright and https://operations.osmfoundation.org/policies/tiles/
- Browser Geolocation: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API
- AI-assisted implementation and revisions: retain full prompts and responses for the assignment and distinguish actual personal contributions. No repository history or demonstration evidence is fabricated.
