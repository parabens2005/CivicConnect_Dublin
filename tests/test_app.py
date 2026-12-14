import io, os, tempfile, unittest
from pathlib import Path
from PIL import Image
from werkzeug.security import generate_password_hash
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
TEMP=tempfile.TemporaryDirectory()
os.environ['CIVIC_INSTANCE']=TEMP.name
from app import app, db

class AppTest(unittest.TestCase):
    def setUp(self):
        app.config['TESTING']=True
        with app.app_context():
            for table in ('notifications','history','audit','complaints','users','login_attempts'): db().execute('DELETE FROM '+table)
            db().execute('INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)',('Admin','admin@example.test',generate_password_hash('test-password-123'),'admin'))
            db().commit()
        self.client=app.test_client()
    def post(self,path,data,**kwargs):
        with self.client.session_transaction() as s: data['csrf']=s['csrf']
        return self.client.post(path,data=data,**kwargs)
    def login(self,email):
        self.client.get('/login'); self.assertEqual(self.post('/login',{'email':email,'password':'test-password-123'}).status_code,302)
    def register(self,email):
        self.client.get('/register'); self.assertEqual(self.post('/register',{'name':'Resident','email':email,'password':'test-password-123'}).status_code,302)
    def logout(self):
        self.client.get('/dashboard'); self.post('/logout',{})
    def report(self):
        self.client.get('/report'); img=io.BytesIO(); Image.new('RGB',(20,20),'green').save(img,'PNG'); img.seek(0)
        r=self.post('/report',{'category':'Pothole','description':'Large pothole on the road','district':'Dublin 8','latitude':'53.34','longitude':'-6.28','severity':'4','impact':'4','photo':(img,'test.png')},content_type='multipart/form-data'); self.assertEqual(r.status_code,302); return r.location
    def test_complete_workflow(self):
        self.register('citizen@example.test'); self.login('citizen@example.test'); path=self.report(); self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(self.post(path+'/update',{'status':'Resolved'}).status_code,403)
        self.logout(); self.login('admin@example.test'); self.assertIn(b'Manage',self.client.get('/dashboard').data)
        for status in ('Assigned','In progress','Resolved','Reopened','Resolved'):
            self.client.get(path); r=self.post(path+'/update',{'status':status,'department':'Road Maintenance','note':'Test update'},follow_redirects=True); self.assertEqual(r.status_code,200); self.assertIn(b'Complaint updated successfully',r.data)
            with app.app_context(): self.assertEqual(db().execute('SELECT status FROM complaints').fetchone()[0],status)
        self.assertEqual(self.client.get('/export.csv').status_code,200); self.assertEqual(self.client.get('/audit').status_code,200); self.assertEqual(self.client.get('/api/hotspots').json,[])
        self.logout(); self.login('citizen@example.test'); self.client.get(path); self.assertIn(b'Resolved',self.client.get(path).data); self.assertEqual(self.post(path+'/update',{'status':'Reopened'}).status_code,302)
        self.logout(); self.register('other@example.test'); self.login('other@example.test'); self.assertEqual(self.client.get(path).status_code,403); self.assertEqual(self.client.get(path.replace('/complaint/','/photo/')).status_code,403)
    def test_login_throttle(self):
        self.client.get('/login')
        for _ in range(8):
            self.assertEqual(self.post('/login',{'email':'invalid@example.test','password':'wrong'}).status_code,200)
        self.assertEqual(self.post('/login',{'email':'invalid@example.test','password':'wrong'}).status_code,429)
    def test_citizen_admin_access(self):
        self.register('citizen@example.test'); self.login('citizen@example.test')
        for path in ('/audit','/export.csv'):
            self.assertEqual(self.client.get(path).status_code,403)
    def test_hotspot_privacy(self):
        self.register('citizen@example.test'); self.login('citizen@example.test'); self.report()
        self.assertEqual(self.client.get('/api/hotspots').json,[])
        self.logout(); self.login('admin@example.test')
        self.assertEqual(self.client.get('/api/hotspots').json[0]['count'],1)
    def test_security_headers(self):
        response=self.client.get('/')
        self.assertIn('frame-ancestors',response.headers['Content-Security-Policy'])
        self.assertEqual(response.headers['X-Frame-Options'],'DENY')
    def test_csrf_and_pages(self):
        self.assertEqual(self.client.get('/').status_code,200); self.assertEqual(self.client.get('/missing').status_code,404); self.assertEqual(self.client.post('/login',data={}).status_code,400); self.assertEqual(self.client.get('/dashboard').status_code,302)
