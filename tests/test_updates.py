"""离线测试更新判断。只在临时仓库演练快进，不写真实安装目录。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import updates


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for item in (patch.object(updates,'ROOT',self.root),
                     patch.object(updates,'CATALOG_VERSION','1.2.0')):
            item.start()
            self.addCleanup(item.stop)

    def test_matching_archive_and_new_commit(self):
        (self.root/'revision.txt').write_text('a'*40)
        with patch.object(updates,'remote_head',return_value='a'*40):
            self.assertEqual(updates.check()['status'],'current')
        with patch.object(updates,'remote_head',return_value='b'*40):
            info = updates.check()
            self.assertEqual(info['status'],'available')
            self.assertFalse(info['canApply'])
            self.assertTrue(info['downloadUrl'].endswith('b'*40+'.zip'))
            with self.assertRaises(updates.UpdateError):
                updates.apply(info['latest'])

    def test_missing_archive_stamp_uses_numeric_version(self):
        (self.root/'revision.txt').write_text('$Format:%H$')
        with patch.object(updates,'remote_head',return_value='b'*40):
            for version,status in [('1.1.99','current'),('1.2.0','current'),('1.10.0','available')]:
                with patch.object(updates,'remote_version',return_value=version):
                    self.assertEqual(updates.check()['status'],status)

    def test_bad_reply_or_offline(self):
        for body in (b'{}',b'null',b'not json',json.dumps({'object':{'sha':'bad'}}).encode()):
            with patch.object(updates,'read_remote',return_value=body),self.assertRaises(updates.UpdateError):
                updates.remote_head(force=True)
        with patch.object(updates,'urlopen',side_effect=TimeoutError),self.assertRaises(updates.UpdateError):
            updates.remote_head(force=True)


@unittest.skipUnless(shutil.which('git'),'需要 Git（版本管理工具）')
class GitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.source,self.root = base/'source',base/'copy'
        # 隔离全局身份、签名、代理和钩子。
        settings = patch.dict(os.environ,{'GIT_CONFIG_GLOBAL':os.devnull,'GIT_CONFIG_NOSYSTEM':'1'})
        settings.start()
        self.addCleanup(settings.stop)
        self.git(base,'init','-b','main',str(self.source))
        (self.source/'.gitignore').write_text('runtime/local/\n')
        self.first = self.commit('one')
        self.git(base,'clone','--depth=1',self.source.as_uri(),str(self.root))
        self.latest = self.commit('two')
        self.personal = self.root/'runtime/local/library.sqlite3'
        self.personal.parent.mkdir(parents=True)
        self.personal.write_text('keep')
        for item in (patch.object(updates,'ROOT',self.root),
                     patch.object(updates,'ORIGINS',{self.source.as_uri()}),
                     patch.object(updates,'remote_head',return_value=self.latest)):
            item.start()
            self.addCleanup(item.stop)

    @staticmethod
    def git(folder,*args):
        return subprocess.check_output(['git','-c','user.name=test','-c','user.email=test@example.invalid',*args],
                                       cwd=folder,stderr=subprocess.PIPE,text=True).strip()

    def commit(self,text):
        (self.source/'example').write_text(text)
        self.git(self.source,'add','.')
        self.git(self.source,'commit','-m',text)
        return self.git(self.source,'rev-parse','HEAD')

    def test_check_never_fetches_and_only_confirmed_revision_is_installed(self):
        info = updates.check()
        self.assertTrue(info['canApply'])
        self.assertEqual(self.git(self.root,'rev-parse','origin/main'),self.first)
        self.assertEqual(updates.revision(),self.first)
        for value in (None,'','-v','a'*40):
            with self.assertRaises(updates.UpdateError):
                updates.apply(value)
        self.assertEqual(updates.revision(),self.first)
        self.assertEqual(updates.apply(self.latest)['status'],'restart')
        self.assertEqual(updates.revision(),self.latest)
        self.assertEqual(updates.check()['status'],'current')
        self.assertEqual(self.personal.read_text(),'keep')

    def test_new_push_after_consent(self):
        self.commit('three')
        with self.assertRaises(updates.UpdateError):
            updates.apply(self.latest)
        self.assertEqual(updates.revision(),self.first)

    def test_local_ahead_is_not_an_update(self):
        self.git(self.root,'commit','--allow-empty','-m','ahead')
        with patch.object(updates,'remote_head',return_value=self.first):
            self.assertEqual(updates.check()['status'],'current')

    def test_divergence_cannot_overwrite_local_commit(self):
        self.git(self.root,'commit','--allow-empty','-m','diverged')
        local = updates.revision()
        with self.assertRaises(updates.UpdateError):
            updates.apply(self.latest)
        self.assertEqual(updates.revision(),local)

    def test_even_ignored_personal_files_are_protected(self):
        tracked = self.source/'runtime/local/library.sqlite3'
        tracked.parent.mkdir(parents=True)
        tracked.write_text('wrong')
        self.git(self.source,'add','-f','runtime/local/library.sqlite3')
        newer = self.commit('personal')
        with patch.object(updates,'remote_head',return_value=newer),self.assertRaises(updates.UpdateError):
            updates.apply(newer)
        self.assertEqual(updates.revision(),self.first)
        self.assertEqual(self.personal.read_text(),'keep')

    def test_local_change_branch_and_foreign_remote(self):
        (self.root/'example').write_text('local')
        self.blocked()
        self.assertEqual((self.root/'example').read_text(),'local')
        (self.root/'example').write_text('one')
        self.git(self.root,'switch','-c','work')
        self.blocked()
        self.git(self.root,'switch','main')
        self.git(self.root,'remote','set-url','origin','https://example.invalid/not-this-repo')
        self.blocked()

    def blocked(self):
        self.assertFalse(updates.check()['canApply'])
        with self.assertRaises(updates.UpdateError):
            updates.apply(self.latest)
        self.assertEqual(updates.revision(),self.first)
