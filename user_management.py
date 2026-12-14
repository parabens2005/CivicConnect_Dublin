"""Administrator-only account management; historical records are retained."""
import csv
import io
import re
import sqlite3
from flask import abort, flash, g, redirect, render_template, request, Response, url_for
from werkzeug.security import generate_password_hash
from database import db
from services import DEPARTMENTS


def install(app, require, audit):
    @app.get('/users')
    @require('admin')
    def users():
        q = request.args.get('q', '').strip().lower()[:254]
        role = request.args.get('role', '')
        rows = db().execute('''SELECT u.id,u.name,u.email,u.role,u.active,u.department,
            (SELECT COUNT(*) FROM complaints c WHERE c.user_id=u.id) AS complaints
            FROM users u ORDER BY u.name COLLATE NOCASE,u.id''').fetchall()
        filtered = [r for r in rows if (not q or q in (r['name']+' '+r['email']).lower()) and (not role or r['role']==role)]
        return render_template('users.html', rows=filtered, departments=sorted(set(DEPARTMENTS.values())), total=len(rows), admins=sum(r['role']=='admin' and r['active'] for r in rows), disabled=sum(not r['active'] for r in rows))

    @app.post('/users/create')
    @require('admin')
    def user_create():
        name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower()
        department=request.form.get('department'); role=request.form.get('role',''); password=request.form.get('password','')
        if not (1<=len(name)<=80 and len(email)<=254 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) and role in ('admin','citizen','officer') and (role!='officer' or department in DEPARTMENTS.values()) and 12<=len(password)<=128):
            flash('Enter a valid name, email, role and password (12–128 characters).')
        else:
            try:
                cur=db().execute('INSERT INTO users(name,email,password,role,department) VALUES(?,?,?,?,?)',(name,email,generate_password_hash(password),role,department if role=='officer' else None))
                audit(f'Created user #{cur.lastrowid} ({role})'); db().commit(); flash('Account created.')
            except sqlite3.IntegrityError:
                db().rollback(); flash('Account could not be created; email may already exist.')
        return redirect(url_for('users'))

    @app.get('/users/<int:uid>')
    @require('admin')
    def user_detail(uid):
        row=db().execute('SELECT id,name,email,role,active,department FROM users WHERE id=?',(uid,)).fetchone()
        if row is None: abort(404)
        complaints=db().execute('SELECT ref,category,status,created FROM complaints WHERE user_id=? ORDER BY created DESC',(uid,)).fetchall()
        return render_template('user_detail.html', row=row, complaints=complaints, departments=sorted(set(DEPARTMENTS.values())))

    @app.post('/users/<int:uid>/update')
    @require('admin')
    def user_update(uid):
        department=request.form.get('department'); role=request.form.get('role'); active=request.form.get('active'); password=request.form.get('password','')
        if role not in ('citizen','admin','officer') or (role=='officer' and department not in DEPARTMENTS.values()) or active not in ('0','1') or (password and not 12<=len(password)<=128): abort(400)
        conn=db(); conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT role,active,department FROM users WHERE id=?',(uid,)).fetchone()
        actor=conn.execute('SELECT role,active,department FROM users WHERE id=?',(g.user['id'],)).fetchone()
        if not actor or actor['role']!='admin' or not actor['active']: conn.rollback(); abort(403)
        if row is None: conn.rollback(); abort(404)
        if uid==g.user['id'] and (role!='admin' or active!='1' or password):
            conn.rollback(); flash('You cannot disable, demote or reset your own account here.'); return redirect(url_for('user_detail',uid=uid))
        if row['role']=='admin' and row['active'] and (role!='admin' or active=='0') and conn.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0]<=1:
            conn.rollback(); flash('The last active administrator must be retained.'); return redirect(url_for('user_detail',uid=uid))
        department=department if role=='officer' else None
        if department!=row['department'] or role!=row['role'] or int(active)!=row['active'] or password:
            conn.execute('UPDATE users SET role=?,active=?,department=?,auth_version=auth_version+1 WHERE id=?',(role,int(active),department,uid))
            if password: conn.execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(password),uid))
            audit(f'Updated user #{uid}: role={role}, active={active}, password reset={bool(password)}'); conn.commit(); flash('Account updated. Existing sessions revoked.')
        else: conn.rollback(); flash('No changes to save.')
        return redirect(url_for('user_detail',uid=uid))

    @app.get('/users.csv')
    @require('admin')
    def users_export():
        out=io.StringIO(); writer=csv.writer(out); writer.writerow(['id','name','email','role','active','department'])
        def safe(value):
            s=str(value); return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
        for row in db().execute('SELECT id,name,email,role,active,department FROM users ORDER BY id'): writer.writerow([safe(v) for v in row])
        audit('Exported user list'); db().commit()
        return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=users.csv'})
