from test_app import AppTest, app, db
from unittest.mock import patch
from datetime import datetime, timezone
from operations import can_access, service_state
import unittest

class RulesTest(unittest.TestCase):
    def test_scope(self):
        row={'department':'Road Maintenance','user_id':1}
        self.assertTrue(can_access({'role':'officer','department':'Road Maintenance'},row))
        self.assertFalse(can_access({'role':'officer','department':'Public Lighting'},row))
        self.assertFalse(can_access({'role':'citizen','id':2},row))
    def test_target(self):
        row={'created':'2026-01-01T00:00:00+00:00','score':28,'status':'Assigned'}
        self.assertTrue(service_state(row,datetime(2026,1,3,tzinfo=timezone.utc))['overdue'])
        row['status']='Resolved'; self.assertFalse(service_state(row,datetime(2026,1,3,tzinfo=timezone.utc))['overdue'])

class OperationsTest(AppTest):
    def test_officer_scope_and_notification(self):
        self.register('citizen@example.test'); self.login('citizen@example.test'); path=self.report(); self.logout()
        self.login('admin@example.test'); self.client.get('/users')
        for email,dept in [('road@example.test','Road Maintenance'),('light@example.test','Public Lighting')]:
            self.post('/users/create',{'name':'Officer','email':email,'role':'officer','department':dept,'password':'test-password-123'})
        self.logout(); self.login('light@example.test'); self.assertEqual(self.client.get(path).status_code,403); self.assertEqual(self.client.get(path.replace('/complaint/','/photo/')).status_code,403); self.assertNotIn(b'Pothole',self.client.get('/export.csv').data); self.logout()
        self.login('road@example.test'); self.assertEqual(self.client.get(path).status_code,200); self.assertEqual(self.client.get('/users').status_code,403)
        self.assertEqual(self.post(path+'/update',{'status':'Assigned','department':'Public Lighting'}).status_code,403)
        self.assertEqual(self.post(path+'/update',{'status':'Resolved'}).status_code,403)
        for status in ('Assigned','In progress','Resolved'):
            self.assertEqual(self.post(path+'/update',{'status':status}).status_code,302)
        self.logout(); self.login('citizen@example.test'); self.assertIn(b'Resolved',self.client.get('/notifications').data); self.post('/notifications/read',{})
        with app.app_context(): self.assertEqual(db().execute('SELECT COUNT(*) FROM notifications WHERE seen=0').fetchone()[0],0)
    def test_removed_routes_and_trends(self):
        self.login('admin@example.test')
        for path in ('/open-data','/assets','/api/assets','/api/reverse'):
            self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.get('/trends').status_code,200)
        page=self.client.get('/dashboard').data
        self.assertNotIn(b'Data imports',page)
        self.assertNotIn(b'Open data',page)
for name in list(vars(AppTest)):
    if name.startswith('test_'): setattr(OperationsTest,name,None)
del AppTest
