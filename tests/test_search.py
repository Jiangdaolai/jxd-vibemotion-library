"""使用小型内存目录，检索测试不读写用户的素材记录。"""
import json
import sqlite3
import unittest
from unittest.mock import patch

import motion_search
import server
import store


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
          CREATE TABLE catalog_assets(id, kind, origin, body);
          CREATE TABLE choices(asset, project, shot, context, style, decision);
          INSERT INTO choices VALUES('a','p','s','c','','adopted');
        """)
        for key,title in [('a','转场'),('b','两幅画交叠'),('c','掠过')]:
            row = dict(id=key, title=title, origin='studio', category='镜头',
                       kind='template', version='1', status='source', tags=[])
            self.db.execute('INSERT INTO catalog_assets VALUES(?,?,?,?)',
                            (key,'template','studio',json.dumps(row)))

    def query(self, **options):
        return server.search_response(self.db, dict(kind='template', q='转场',
                                                     mode='semantic') | options)

    def test_short_query_uses_cosine_only(self):
        def scores(query,docs):
            self.assertEqual(query,'转场')
            return {d[0]:n for d,n in zip(docs,[.2,.8031,.8034])}
        with patch.object(motion_search,'similarities',scores):
            result = self.query(limit='2')
            self.assertEqual(result['total'],3)
            self.assertEqual(result['mode'],'semantic')
            self.assertEqual([x['id'] for x in result['items']],['c','b'])
            self.assertEqual(result['items'][0]['searchEvidence']['semantic'],.8034)
            self.assertEqual(result['items'][0]['config']['asset'],'c')
            self.assertEqual(self.query(offset='2')['items'][0]['id'],'a')
            self.assertEqual(self.query(category='未命中')['items'],[])

    def test_default_mode_unchanged(self):
        with patch.object(motion_search,'similarities',side_effect=AssertionError):
            data = self.query(mode='')
            self.assertEqual(data['items'][0]['id'],'a')
            self.assertNotIn('mode',data)
            self.assertNotIn('searchEvidence',data['items'][0])

    def test_no_silent_fallback(self):
        with patch.object(motion_search,'similarities',return_value={}):
            with self.assertRaises(motion_search.SemanticUnavailable):
                self.query()

    def test_invalid_input(self):
        for opt in ({'q':' '},{'kind':'style'},{'mode':'typo'}):
            with self.subTest(opt=opt),self.assertRaises(ValueError):
                self.query(**opt)
