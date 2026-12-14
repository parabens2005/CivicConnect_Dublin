import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import *
class ServicesTest(unittest.TestCase):
    def test_priority(self): self.assertEqual(priority(5,5),35)
    def test_invalid_priority(self):
        with self.assertRaises(ValueError): priority(6,1)
    def test_coordinates(self): self.assertEqual(coordinates('53.35','-6.26'),(53.35,-6.26))
    def test_invalid_coordinates(self):
        with self.assertRaises(ValueError): coordinates('nan',0)
    def test_distance(self): self.assertAlmostEqual(distance(53.35,-6.26,53.35,-6.26),0)
    def test_nearby(self): self.assertLess(distance(53.35,-6.26,53.3501,-6.26),50)
    def test_reference(self): self.assertNotEqual(reference(),reference())
    def test_mapping(self): self.assertEqual(DEPARTMENTS['Pothole'],'Road Maintenance')
    def test_transition(self): self.assertNotIn('Resolved',TRANSITIONS['Submitted'])
    def test_hotspots(self): self.assertEqual(sum(hotspots([{'latitude':53.35,'longitude':-6.26,'status':'Assigned'},{'latitude':53.35,'longitude':-6.26,'status':'Resolved'}]).values()),1)

if __name__ == "__main__":
    unittest.main()
