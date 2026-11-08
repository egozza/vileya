import copy
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('project',Path(__file__).resolve().parents[1]/'tools/project.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class MeshValidation(unittest.TestCase):
    def setUp(self):
        self.m={'metadata':{'units':'mm'},'elements':[{'id':'a','status':'original','source':'test fixture','inferred':True,'vertices':[[0,0,0],[1,0,0],[0,1,0]],'faces':[[0,1,2]]}]}
    def test_valid_mesh(self):
        self.assertEqual(p.validate_mesh(self.m),1)
    def test_duplicate_ids_rejected(self):
        self.m['elements'].append(copy.deepcopy(self.m['elements'][0]))
        with self.assertRaises(AssertionError):p.validate_mesh(self.m)
    def test_nonfinite_rejected(self):
        self.m['elements'][0]['vertices'][0][0]=float('nan')
        with self.assertRaises(AssertionError):p.validate_mesh(self.m)
    def test_bad_indices_rejected(self):
        self.m['elements'][0]['faces']=[[0,1,8]]
        with self.assertRaises(AssertionError):p.validate_mesh(self.m)
    def test_degenerate_face_rejected(self):
        self.m['elements'][0]['faces']=[[0,0,2]]
        with self.assertRaises(AssertionError):p.validate_mesh(self.m)
    def test_source_required(self):
        self.m['elements'][0]['source']=''
        with self.assertRaises(AssertionError):p.validate_mesh(self.m)
    def test_actual_baseline(self):
        self.assertEqual(p.validate_mesh(p.read('model/house.json')),146)
    def test_rejected_not_active(self):
        self.assertIsNone(p.read('project.json')['active_structural_alternative'])
        self.assertEqual(p.read('variants/rejected-mixed-pk/status.json')['status'],'rejected')

if __name__=='__main__':unittest.main()
