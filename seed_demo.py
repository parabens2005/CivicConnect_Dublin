"""Explicit opt-in synthetic dataset. Never use on a live council deployment."""
import random, getpass
from datetime import datetime, timezone, timedelta
from werkzeug.security import generate_password_hash
from app import app, db
from services import DEPARTMENTS, priority

def seed(conn,password):
    if len(password)<12: raise ValueError('Use at least 12 characters')
    rng=random.Random(42); hashed=generate_password_hash(password); now=datetime.now(timezone.utc)
    def user(name,email,role,department=None):
        conn.execute('INSERT OR IGNORE INTO users(name,email,password,role,department) VALUES(?,?,?,?,?)',(name,email,hashed,role,department))
        r=conn.execute('SELECT id,role,department FROM users WHERE email=?',(email,)).fetchone()
        if r[1]!=role or r[2]!=department: raise ValueError('Existing demo account conflicts')
        return r[0]
    citizens=[user(f'Demo Citizen {i}',f'citizen{i}@demo.invalid','citizen') for i in range(1,51)]
    admins=[user(f'Demo Administrator {i}',f'admin{i}@demo.invalid','admin') for i in range(1,3)]
    officers={d:[user(f'Demo {d} Officer {i}',f'officer{j}-{i}@demo.invalid','officer',d) for i in (1,2)] for j,d in enumerate(sorted(set(DEPARTMENTS.values())),1)}
    locations=[('Dublin 1',53.3498,-6.2603),('Dublin 2',53.3415,-6.254),('Dublin 8',53.339,-6.284),('Dublin 7',53.358,-6.282),('Dublin 6',53.322,-6.265),('Dublin 3',53.363,-6.23)]
    for i in range(1,501):
        ref=f'DEMO-{i:04d}'; cat=rng.choice(list(DEPARTMENTS)); d=DEPARTMENTS[cat]; uid=rng.choice(citizens); district,lat,lon=rng.choice(locations); created=now-timedelta(days=rng.randint(2,180),hours=rng.randint(0,23)); score=priority(rng.randint(1,5),rng.randint(1,5)); steps=rng.choices([1,2,3,4,5],[1,1,2,5,1])[0]; states=['Submitted','Assigned','In progress','Resolved','Reopened'][:steps]
        cur=conn.execute('INSERT OR IGNORE INTO complaints(ref,user_id,category,description,latitude,longitude,district,photo,department,status,score,created,synthetic) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,1)',(ref,uid,cat,f'SIMULATED: Example {cat.lower()} report for training only.',lat+rng.uniform(-.003,.003),lon+rng.uniform(-.003,.003),district,'',d,states[-1],score,created.isoformat()))
        if not cur.rowcount: continue
        for j,state in enumerate(states):
            at=min(now,created+timedelta(hours=j*12)).isoformat(); actor=uid if j in (0,4) else officers[d][0]
            conn.execute('INSERT INTO history(complaint_id,actor,status,note,created) VALUES(?,?,?,?,?)',(cur.lastrowid,actor,state,'Simulated progress event',at))
            if j: conn.execute('INSERT INTO notifications(user_id,ref,message,created) VALUES(?,?,?,?)',(uid,ref,'SIMULATED: '+state,at))
    conn.commit()
if __name__=='__main__':
    with app.app_context():
        if db().execute('SELECT 1 FROM users WHERE email NOT LIKE ?',('%@demo.invalid',)).fetchone(): raise SystemExit('Use a separate fresh demo instance; existing non-demo accounts detected.')
        seed(db(),getpass.getpass('Choose password for all demo accounts (12+ characters): ')); print('Demo data ready. Accounts: admin1@demo.invalid, citizen1@demo.invalid, officer1-1@demo.invalid. Re-running does not reset passwords.')
