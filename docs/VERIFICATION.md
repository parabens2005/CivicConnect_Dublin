# Local acceptance checklist
1. Install requirements; run `python -m unittest discover -s tests -v`. Save actual output.
2. Create admin; register citizen; submit a report with photo and Dublin coordinates.
3. Create two officers in different departments. Verify each register, export, photograph, detail and update permission; attempt cross-department URL access (403).
4. Update Assigned → In progress → Resolved; verify citizen notifications and read action. Reopen as citizen; verify officer sees new state.
5. Check deadline and overdue metrics against creation timestamp. Targets are illustrative elapsed hours, not council commitments.
6. Verify manual address entry, map selection, browser geolocation and the JSON hotspot endpoint.
7. Check desktop/mobile navigation, keyboard focus, map loading and location permissions. Capture actual screenshots.
8. Back up existing instance directory before migration; verify account/complaint counts and login after upgrade.
9. Record repository URL, actual video URL, individual contributions and full AI chats. Do not invent evidence.
