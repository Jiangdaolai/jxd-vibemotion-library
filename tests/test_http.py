"""同源确认、离线提示和新旧目录兼容性。"""
from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen, Request

import server
import store
import updates


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = server.LibraryServer(('127.0.0.1',0),server.LibraryHandler)
        cls.url = 'http://127.0.0.1:%s' % cls.http.server_port
        cls.thread = threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()

    def request(self,origin=None,data=None):
        headers={'Content-Type':'application/json'}
        if origin:
            headers['Origin']=origin
        request=Request(self.url+'/api/updates',headers=headers,
                        data=json.dumps(data).encode() if data is not None else None)
        try:
            response=urlopen(request,timeout=5)
        except HTTPError as exc:
            response=exc
        with response:
            return response.status, response.read()

    def test_must_confirm_from_our_own_page(self):
        with patch.object(updates,'apply',return_value={'status':'restart'}) as apply:
            body={'latest':'b'*40,'confirm':True}
            for origin in (None,'null','http://example.invalid','http://127.0.0.1:1'):
                self.assertEqual(self.request(origin,body)[0],403)
            self.assertEqual(self.request(self.url,dict(body,confirm=False))[0],400)
            apply.assert_not_called()
            status,data=self.request(self.url,body)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(data)['status'],'restart')
            apply.assert_called_once_with(body['latest'])

    def test_offline_and_restart(self):
        with patch.object(updates,'check',side_effect=updates.UpdateError('未连接')):
            error,data=self.request()
            self.assertEqual(error,503)
            self.assertEqual(json.loads(data)['error'],'未连接')
        with patch.object(server,'RUNNING_REVISION','old'):
            self.assertEqual(json.loads(self.request()[1])['status'],'restart')


class CatalogTests(unittest.TestCase):
    def test_updated_templates_keep_decisions_and_local_state(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(store,'DB',Path(folder)/'library.sqlite3'), \
                patch.object(store,'_READY',False),patch.object(store,'load_resources'):
            with closing(store.connect()) as c, c:
                aid,body = c.execute("SELECT id,body FROM assets WHERE kind='template' LIMIT 1").fetchone()
                c.execute("UPDATE assets SET body='{}',deleted=1 WHERE id=?",(aid,))
                c.execute("INSERT INTO choices(project,shot,asset,decision) VALUES('p','s',?,'adopted')",(aid,))
                c.execute("INSERT INTO assets VALUES('user-x','template','user','{}',0)")
            store._READY=False
            with closing(store.connect()) as c:
                found=c.execute("SELECT body,deleted FROM assets WHERE id=?",(aid,)).fetchone()
                self.assertEqual(tuple(found),(body,1))
                self.assertEqual(c.execute("SELECT asset FROM choices").fetchone()[0],aid)
                self.assertEqual(c.execute("SELECT body FROM assets WHERE id='user-x'").fetchone()[0],'{}')
