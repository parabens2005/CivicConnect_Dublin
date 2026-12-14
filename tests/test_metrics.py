import unittest
from services import dashboard_metrics, coordinates, priority

class MetricsTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(dashboard_metrics([]), {'resolution_rate':0,'high_priority':0,'duplicates':0,'departments':[]})
    def test_resolution_rate(self):
        rows=[dict(status='Resolved',score=35,department='Road',duplicate_ref=None),dict(status='Assigned',score=30,department='Road',duplicate_ref='X')]
        self.assertEqual(dashboard_metrics(rows),{'resolution_rate':50.0,'high_priority':1,'duplicates':1,'departments':[('Road',1)]})
    def test_priority_minimum(self): self.assertEqual(priority(1,1),7)
    def test_outside_dublin(self):
        with self.assertRaises(ValueError): coordinates(51,-6)
    def test_infinity(self):
        with self.assertRaises(ValueError): coordinates(float('inf'),-6)
