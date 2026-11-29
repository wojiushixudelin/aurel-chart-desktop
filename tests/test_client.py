import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from desktop.model import sma,ema,rsi,bollinger,broker_time,merge_bars
from desktop.connection import Worker,save_key,load_key


class ModelTests(unittest.TestCase):
    def test_indicators(self):
        self.assertEqual(sma([1,2,3,4],3),[None,None,2,3])
        self.assertEqual(ema([1,2,3,4],3),[None,None,2,3])
        self.assertEqual(rsi([2]*16)[14:],[50,50])
        self.assertEqual(rsi(list(range(16)))[14:],[100,100])
        self.assertEqual(bollinger([5]*20)[0][-1],5)

    def test_time_and_bounded_increment(self):
        self.assertEqual(broker_time(100,'constant_minus_2h'),7300)
        with self.assertRaises(ValueError):broker_time(100,'unsupported')
        self.assertEqual(merge_bars([{'time':1}],[{'time':1,'close':2}]),[{'time':1,'close':2}])
        self.assertEqual(len(merge_bars([{'time':i} for i in range(20)],[],5)),5)


class ConnectionTests(unittest.TestCase):
    def test_dpapi_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'test.connection';save_key(p,'local-test-key')
            self.assertNotIn(b'local-test-key',p.read_bytes());self.assertEqual(load_key(p),'local-test-key')

    def test_refuse_unsafe_origins_before_network(self):
        worker=Worker();results=[];worker.completed.connect(lambda *args:results.append(args))
        with patch('desktop.connection.http.client.HTTPSConnection') as client:
            for origin in ['http://example.com','https://user:pass@example.com','https://example.com/path','https://example.com?query=1']:
                worker.fetch('bars',0,origin,'secret',{})
            client.assert_not_called()
        self.assertEqual(len(results),4);self.assertTrue(all(r[-1] for r in results))

    def test_direct_keepalive_and_origin_change(self):
        worker=Worker();results=[];worker.completed.connect(lambda *args:results.append(args))
        with patch('desktop.connection.http.client.HTTPSConnection') as client:
            response=client.return_value.getresponse.return_value
            response.status=200;response.read.return_value=b'{"bars":[]}'
            worker.fetch('bars',1,'https://example.com:8443','test-key',{'frame':'M15'})
            worker.fetch('bars',1,'https://example.com:8443','test-key',{'frame':'M1'})
            self.assertEqual(client.call_count,1)
            self.assertEqual(client.call_args.kwargs['port'],8443)
            worker.fetch('bars',2,'https://example.org','another-key',{})
            self.assertEqual(client.call_count,2)
            self.assertEqual(results[-1][2],{'bars':[]})


if __name__=='__main__':unittest.main()
