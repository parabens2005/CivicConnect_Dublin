"""Independent business rules for the local CivicConnect demonstration."""
from math import radians, sin, cos, asin, sqrt
from datetime import datetime, timezone
from collections import Counter
from uuid import uuid4

DEPARTMENTS = {'Pothole':'Road Maintenance','Damaged footpath':'Road Maintenance','Damaged cycle lane':'Active Travel','Broken streetlight':'Public Lighting','Overflowing bin':'Waste Management','Illegal dumping':'Environmental Services','Damaged infrastructure':'Public Realm'}
TRANSITIONS = {'Submitted': {'Assigned'}, 'Assigned': {'In progress'}, 'In progress': {'Resolved'}, 'Resolved': {'Reopened'}, 'Reopened': {'Assigned'}}
def reference():
    return 'CCD-' + datetime.now(timezone.utc).strftime('%Y') + '-' + uuid4().hex[:12].upper()
def coordinates(lat, lon):
    lat, lon = float(lat), float(lon)
    if not (53.15 <= lat <= 53.55 and -6.60 <= lon <= -5.95):
        raise ValueError('Choose a location within the Dublin demonstration area.')
    return lat, lon

def priority(severity, impact):
    severity, impact = int(severity), int(impact)
    if not (1 <= severity <= 5 and 1 <= impact <= 5):
        raise ValueError('Ratings must be between 1 and 5.')
    return 4*severity + 3*impact

def distance(lat1, lon1, lat2, lon2):
    a,b,c,d = map(radians,(lat1,lon1,lat2,lon2))
    h = sin((c-a)/2)**2 + cos(a)*cos(c)*sin((d-b)/2)**2
    return 6371000*2*asin(sqrt(min(1,h)))

def hotspots(rows):
    return Counter((round(r['latitude'],3),round(r['longitude'],3)) for r in rows if r['status'] != 'Resolved')

def dashboard_metrics(rows):
    """Calculate indicators over the visible register, not the filtered view."""
    total = len(rows)
    resolved = sum(r['status'] == 'Resolved' for r in rows)
    departments = Counter(r['department'] for r in rows if r['status'] != 'Resolved')
    return {'resolution_rate': round(100 * resolved / total, 1) if total else 0,
            'high_priority': sum(r['score'] >= 25 and r['status'] != 'Resolved' for r in rows),
            'duplicates': sum(bool(r['duplicate_ref']) for r in rows),
            'departments': sorted(departments.items(), key=lambda item: (-item[1], item[0]))}
