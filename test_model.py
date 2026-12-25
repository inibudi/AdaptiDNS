import tempfile,unittest
from train import train,COUNTS,Path,np
from predict import predict,load

class TestModel(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/'test'
            y=np.repeat(list(COUNTS),20)
            train(np.array([k+' contoh' for k in y]),y,d,'SYNTHETIC TEST ONLY')
            for k in COUNTS:
                self.assertEqual(predict(d,k)['label'],k)
            self.assertFalse(predict(d,'judi','monitor')['candidate'])
            self.assertFalse(predict(d,'whitelist')['candidate'])
            self.assertFalse(predict(d,'')['candidate'])
            (d/'Data_TFIDF.pkl').write_bytes(b'broken')
            load.cache_clear()
            with self.assertRaises(ValueError):
                predict(d,'judi')
