"""Department scope, service targets, notifications."""
from datetime import datetime, timezone, timedelta
from flask import g, request, render_template, redirect, url_for, jsonify
from database import db

def can_access(user,row):
    return user['role']=='admin' or (user['role']=='officer' and bool(user['department']) and user['department']==row['department']) or (user['role']=='citizen' and user['id']==row['user_id'])

def visible_rows():
    role=g.user['role']; sql='SELECT * FROM complaints'; args=()
    if role=='officer': sql+=' WHERE department=?'; args=(g.user['department'],)
    elif role!='admin': sql+=' WHERE user_id=?'; args=(g.user['id'],)
    return db().execute(sql+' ORDER BY score DESC,created ASC',args).fetchall()

def service_state(row, at=None):
    at=at or datetime.now(timezone.utc)
    created=datetime.fromisoformat(row['created']); created=created.replace(tzinfo=timezone.utc) if created.tzinfo is None else created
    hours=24 if row['score']>=25 else 72 if row['score']>=15 else 168
    due=created+timedelta(hours=hours)
    return {'due':due.isoformat(timespec='minutes'), 'hours':hours,'overdue':row['status']!='Resolved' and at>due}

def sla_summary(rows,conn):
    durations=[]
    for r in rows:
        if r['status']=='Resolved':
            end=conn.execute("SELECT created FROM history WHERE complaint_id=? AND status='Resolved' ORDER BY id DESC LIMIT 1",(r['id'],)).fetchone()
            if end:
                a=datetime.fromisoformat(r['created']); b=datetime.fromisoformat(end[0]); durations.append(max(0,(b-a).total_seconds()/3600))
    return {'overdue':sum(service_state(r)['overdue'] for r in rows),'average':round(sum(durations)/len(durations),1) if durations else None}

def install(app,require):
    @app.get('/notifications')
    @require()
    def notifications():
        return render_template('notifications.html',rows=db().execute('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC',(g.user['id'],)).fetchall())
    @app.post('/notifications/read')
    @require()
    def notifications_read():
        db().execute('UPDATE notifications SET seen=1 WHERE user_id=?',(g.user['id'],)); db().commit(); return redirect(url_for('notifications'))
