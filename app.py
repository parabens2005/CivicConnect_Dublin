import os, sqlite3, secrets, io, csv, hmac
from pathlib import Path
from functools import wraps
from datetime import datetime, timezone, timedelta
import time
from database import db, close, init
from flask import Flask, render_template, request, session, redirect, url_for, abort, flash, g, send_from_directory, jsonify, Response
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image, ImageOps
from services import DEPARTMENTS, TRANSITIONS, reference, coordinates, priority, distance, hotspots, dashboard_metrics

BASE = Path(__file__).resolve().parent
app = Flask(__name__, instance_path=os.environ.get('CIVIC_INSTANCE',str(BASE/'instance')))
Path(app.instance_path).mkdir(exist_ok=True)
UPLOADS = Path(app.instance_path)/'uploads'; UPLOADS.mkdir(exist_ok=True)
keyfile = Path(app.instance_path)/'secret.key'
if not keyfile.exists():
    with keyfile.open('xb') as f: f.write(secrets.token_bytes(32))
app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or keyfile.read_bytes(), MAX_CONTENT_LENGTH=6*1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('HTTPS')=='1')
DB = Path(app.instance_path)/'civic.sqlite3'
Image.MAX_IMAGE_PIXELS = 12000000
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30)

app.teardown_appcontext(close)

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def audit(action): db().execute('INSERT INTO audit(actor,action,created) VALUES(?,?,?)',(session.get('uid'),action,now()))
@app.before_request
def security():
    g.user = db().execute('SELECT id,name,email,role,auth_version,department FROM users WHERE id=? AND active=1',(session.get('uid'),)).fetchone() if session.get('uid') else None
    if session.get('uid') and (not g.user or session.get('auth_version') != g.user['auth_version']):
        session.clear(); g.user=None
    session.setdefault('csrf',secrets.token_urlsafe(32))
    if request.method=='POST' and not hmac.compare_digest(session['csrf'],request.form.get('csrf','')): abort(400)

@app.after_request
def headers(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['X-Frame-Options'] = 'DENY'
    resp.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    resp.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' https://unpkg.com; style-src 'self' https://unpkg.com 'unsafe-inline'; img-src 'self' data: https://unpkg.com https://tile.openstreetmap.org; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    resp.headers['Cache-Control'] = 'no-store'
    return resp


def require(role=None):
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            if not g.user: return redirect(url_for('login'))
            if role and g.user['role'] not in ((role,) if isinstance(role,str) else role): abort(403)
            return fn(*args,**kwargs)
        return wrapper
    return decorate

def owned(ref):
    row=db().execute('SELECT * FROM complaints WHERE ref=?',(ref,)).fetchone()
    if not row: abort(404)
    if not can_access(g.user,row): abort(403)
    return row
@app.route('/')
def home(): return render_template('home.html')
@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if not (1<=len(name)<=80 and '@' in email and len(email)<=254 and 12<=len(password)<=128): flash('Enter a valid name, email and password of 12–128 characters.')
        else:
            try:
                db().execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',(name,email,generate_password_hash(password),'citizen')); db().commit(); flash('Account created. Sign in.'); return redirect(url_for('login'))
            except sqlite3.IntegrityError: flash('Account could not be created.')
    return render_template('auth.html',register=True)
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        ip=request.remote_addr or 'unknown'
        cutoff=int(time.time())-300
        db().execute('DELETE FROM login_attempts WHERE created<?',(cutoff,))
        if db().execute('SELECT COUNT(*) FROM login_attempts WHERE ip=?',(ip,)).fetchone()[0]>=8:
            db().commit(); abort(429)
        db().execute('INSERT INTO login_attempts(ip,created) VALUES(?,?)',(ip,int(time.time())))
        db().commit()
        user=db().execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        if user and user['active'] and len(password)<=128 and check_password_hash(user['password'],password):
            session.clear(); session.permanent=True; session['uid']=user['id']; session['auth_version']=user['auth_version']; audit('login'); db().commit(); return redirect(url_for('dashboard'))
        flash('Invalid credentials.')
    return render_template('auth.html',register=False)
@app.post('/logout')
@require()
def logout(): session.clear(); return redirect(url_for('home'))
@app.route('/dashboard')
@require()
def dashboard():
    rows=visible_rows()
    status=request.args.get('status',''); category=request.args.get('category',''); q=request.args.get('q','').lower()
    filtered=[r for r in rows if (not status or r['status']==status) and (not category or r['category']==category) and (not q or q in (r['ref']+' '+r['description']+' '+r['district']).lower())]
    return render_template('dashboard.html',rows=filtered,total=len(rows),open_count=sum(r['status']!='Resolved' for r in rows),resolved=sum(r['status']=='Resolved' for r in rows),categories=DEPARTMENTS,statuses=list(TRANSITIONS.keys()),metrics=dashboard_metrics(rows),sla=sla_summary(rows,db()))
@app.route('/report',methods=['GET','POST'])
@require('citizen')
def report():
    if request.method=='POST':
        saved=None
        try:
            category=request.form.get('category',''); desc=request.form.get('description','').strip(); district=request.form.get('district','').strip()
            if category not in DEPARTMENTS or not 10<=len(desc)<=2000 or not 1<=len(district)<=40: raise ValueError('Check category, description and district.')
            lat,lon=coordinates(request.form.get('latitude'),request.form.get('longitude')); score=priority(request.form.get('severity'),request.form.get('impact'))
            upload=request.files.get('photo')
            if not upload: raise ValueError('A photograph is required.')
            raw=upload.read(5*1024*1024+1)
            if len(raw)>5*1024*1024: raise ValueError('Photograph exceeds 5 MB.')
            with Image.open(io.BytesIO(raw)) as im:
                if im.format not in ('JPEG','PNG'): raise ValueError('Use JPEG or PNG.')
                if im.width*im.height > 12000000: raise ValueError('Image pixel limit exceeded.')
                im.load(); clean=ImageOps.exif_transpose(im).convert('RGB'); clean.thumbnail((1600,1600))
            ref=reference(); photo=ref+'.jpg'; saved=UPLOADS/photo; clean.save(saved,'JPEG',quality=85)
            candidates=db().execute("SELECT ref,latitude,longitude FROM complaints WHERE category=? AND status!='Resolved' AND datetime(created) >= datetime('now','-7 days')",(category,)).fetchall()
            duplicate=next((r['ref'] for r in candidates if distance(lat,lon,r['latitude'],r['longitude'])<=50),None)
            cur=db().execute('INSERT INTO complaints(ref,user_id,category,description,latitude,longitude,district,photo,department,status,score,created,duplicate_ref) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(ref,g.user['id'],category,desc,lat,lon,district,photo,DEPARTMENTS[category],'Submitted',score,now(),duplicate))
            db().execute('INSERT INTO history(complaint_id,actor,status,note,created) VALUES(?,?,?,?,?)',(cur.lastrowid,g.user['id'],'Submitted','Report received',now())); audit('submit '+ref); db().execute('UPDATE complaints SET address=? WHERE id=?',(request.form.get('address','').strip()[:300],cur.lastrowid)); db().commit()
            flash('Report submitted successfully.'); return redirect(url_for('detail',ref=ref))
        except (ValueError,TypeError,OSError,Image.DecompressionBombError,sqlite3.Error) as e:
            db().rollback()
            if saved: saved.unlink(missing_ok=True)
            flash('Unable to submit. Check location, ratings and JPEG/PNG photo (maximum 5 MB).')
    return render_template('report.html',categories=DEPARTMENTS)
@app.get('/complaint/<ref>')
@require()
def detail(ref):
    row=owned(ref); history=db().execute('SELECT * FROM history WHERE complaint_id=? ORDER BY id DESC',(row['id'],)).fetchall()
    return render_template('detail.html',row=row,history=history,transitions=list(TRANSITIONS) if g.user['role']=='admin' else sorted(TRANSITIONS.get(row['status'],set()) | ({row['status']} if g.user['role']=='officer' else set())),departments=sorted(set(DEPARTMENTS.values())),sla=service_state(row))
@app.get('/photo/<ref>')
@require()
def photo(ref): return send_from_directory(UPLOADS,owned(ref)['photo'],mimetype='image/jpeg')
@app.post('/complaint/<ref>/update')
@require()
def update(ref):
    row=owned(ref)
    status=request.form.get('status',''); note=request.form.get('note','').strip()
    department=request.form.get('department',row['department'])
    if g.user['role']=='citizen':
        if row['status']!='Resolved' or status!='Reopened': abort(403)
        department=row['department']
    elif g.user['role']=='officer':
        if department!=row['department'] or status not in (TRANSITIONS.get(row['status'],set()) | {row['status']}) or status=='Reopened' and row['status']!='Reopened' or row['status']=='Resolved': abort(403)
    elif status not in TRANSITIONS or department not in DEPARTMENTS.values():
        flash('Select a valid status and department.'); return redirect(url_for('detail',ref=ref))
    if len(note)>500:
        flash('Progress note must not exceed 500 characters.'); return redirect(url_for('detail',ref=ref))
    if status==row['status'] and department==row['department'] and not note:
        flash('No changes to save.'); return redirect(url_for('detail',ref=ref))
    cur=db().execute('UPDATE complaints SET status=?,department=? WHERE id=? AND status=? AND department=?',(status,department,row['id'],row['status'],row['department']))
    if cur.rowcount!=1:
        db().rollback(); flash('This report changed. Review the latest details and try again.'); return redirect(url_for('detail',ref=ref))
    details=f"{row['status']} → {status} | {department}"
    db().execute('INSERT INTO history(complaint_id,actor,status,note,created) VALUES(?,?,?,?,?)',(row['id'],g.user['id'],status,details + (' — '+note if note else ''),now()))
    audit('update '+ref+' '+details);
    if status!=row['status'] or department!=row['department'] or note:
        db().execute('INSERT INTO notifications(user_id,ref,message,created) VALUES(?,?,?,?)',(row['user_id'],ref,details+(' — '+note if note else ''),now()))
    db().commit()
    flash('Complaint updated successfully.'); return redirect(url_for('detail',ref=ref))
@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
@app.errorhandler(429)
@app.errorhandler(500)
def error_page(error):
    return render_template('error.html',code=error.code,message={400:'Invalid request. Refresh the page and try again.',403:'You do not have permission to access this resource.',404:'This page or report could not be found.',413:'The upload is too large. Choose a photograph under 5 MB.',429:'Too many sign-in attempts. Try again in five minutes.',500:'Something went wrong. Please try again.'}.get(error.code)),error.code

@app.get('/map')
@require()
def map_page(): return render_template('map.html')
@app.get('/api/hotspots')
@require()
def map_data():
    rows=visible_rows() if g.user['role']=='officer' else db().execute('SELECT latitude,longitude,status FROM complaints').fetchall()
    return jsonify([{'lat':k[0],'lon':k[1],'count':v} for k,v in hotspots(rows).items() if g.user['role'] in ('admin','officer') or v>=3])
@app.get('/export.csv')
@require(('admin','officer'))
def export():
    out=io.StringIO(); writer=csv.writer(out); writer.writerow(['reference','category','district','department','status','score','created'])
    def safe(v):
        s=str(v); return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
    for r in visible_rows(): writer.writerow([safe(r[k]) for k in ('ref','category','district','department','status','score','created')])
    return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=complaints.csv'})
@app.get('/audit')
@require('admin')
def audit_page(): return render_template('audit.html',rows=db().execute('SELECT * FROM audit ORDER BY id DESC LIMIT 200').fetchall())
@app.cli.command('create-admin')
def create_admin():
    import getpass
    email=input('Admin email: ').strip().lower(); password=getpass.getpass('Password (12+ characters): ')
    if len(password)<12 or '@' not in email: raise SystemExit('Invalid credentials')
    db().execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',('Administrator',email,generate_password_hash(password),'admin')); db().commit(); print('Administrator created.')
from operations import can_access, visible_rows, service_state, sla_summary, install as install_operations
install_operations(app,require)
from user_management import install
install(app, require, audit)
from trends import install as install_trends
install_trends(app, require)
with app.app_context():
    init()
if __name__=='__main__': app.run(host='127.0.0.1',port=5000,debug=False)
