"""Account management integration tests using the existing isolated test database."""
from test_app import AppTest, app, db

class UserManagementTest(AppTest):
    def citizen(self):
        self.register('citizen@example.test')
        with app.app_context(): return db().execute('SELECT id FROM users WHERE email=?',('citizen@example.test',)).fetchone()[0]

    def test_directory_permissions(self):
        self.assertEqual(self.client.get('/users').status_code,302)
        self.citizen(); self.login('citizen@example.test')
        for path in ('/users','/users.csv','/users/1'):
            self.assertEqual(self.client.get(path).status_code,403)
        self.assertEqual(self.post('/users/create',{}).status_code,403)
        self.assertEqual(self.post('/users/1/update',{}).status_code,403)

    def test_create_filter_export(self):
        self.login('admin@example.test'); self.client.get('/users')
        data={'name':'New Citizen','email':'new@example.test','role':'citizen','password':'test-password-123'}
        self.assertEqual(self.post('/users/create',data).status_code,302)
        self.post('/users/create',data)
        page=self.client.get('/users?role=citizen&q=new')
        self.assertIn(b'new@example.test',page.data); self.assertNotIn(b'admin@example.test',page.data)
        export=self.client.get('/users.csv'); self.assertIn(b'new@example.test',export.data); self.assertNotIn(b'password',export.data)
        with app.app_context(): self.assertEqual(db().execute('SELECT COUNT(*) FROM users').fetchone()[0],2)

    def test_disable_and_reset(self):
        uid=self.citizen(); self.login('citizen@example.test'); self.client.get('/dashboard'); citizen=self.client
        self.client=app.test_client(); self.login('admin@example.test'); self.client.get('/users')
        path=f'/users/{uid}/update'
        self.post(path,{'role':'citizen','active':'0'}); self.assertEqual(citizen.get('/dashboard').status_code,302)
        citizen.get('/login')
        with citizen.session_transaction() as s: csrf=s['csrf']
        self.assertEqual(citizen.post('/login',data={'csrf':csrf,'email':'citizen@example.test','password':'test-password-123'}).status_code,200)
        self.post(path,{'role':'admin','active':'1','password':'replacement-123'})
        with app.app_context():
            row=db().execute('SELECT role,active,password FROM users WHERE id=?',(uid,)).fetchone()
            self.assertEqual((row['role'],row['active']),('admin',1)); self.assertNotEqual(row['password'],'replacement-123')
        self.assertIn(b'Updated user',self.client.get('/audit').data)
        citizen.get('/login')
        with citizen.session_transaction() as s: csrf=s['csrf']
        self.assertEqual(citizen.post('/login',data={'csrf':csrf,'email':'citizen@example.test','password':'replacement-123'}).status_code,302)
        self.assertEqual(citizen.get('/users').status_code,200)

    def test_self_protection(self):
        self.login('admin@example.test'); self.client.get('/users')
        with app.app_context(): uid=db().execute('SELECT id FROM users WHERE role=?',('admin',)).fetchone()[0]
        self.post(f'/users/{uid}/update',{'role':'citizen','active':'0'})
        with app.app_context(): self.assertEqual(tuple(db().execute('SELECT role,active FROM users WHERE id=?',(uid,)).fetchone()),('admin',1))
        self.assertEqual(self.client.post(f'/users/{uid}/update',data={}).status_code,400)

# Avoid collecting the imported base class twice or inheriting its test methods.
for name in list(vars(AppTest)):
    if name.startswith('test_'): setattr(UserManagementTest,name,None)
del AppTest
