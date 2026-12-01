"""Release-safety checks: blank installs, non-default cwd, and historical secrets."""
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('release_audit',ROOT/'tools/audit_release.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class InstallationTests(unittest.TestCase):
    def test_listener_is_loopback_even_with_old_lan_environment(self):
        env=dict(os.environ)
        env.pop('A1_DAILY_PUBLIC_HOST',None)
        result=subprocess.run([sys.executable,'-c','import config;print(config.HOST)'],cwd=ROOT,
            env=env,capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(),'127.0.0.1')
        env['A1_DAILY_PUBLIC_HOST']='0.0.0.0'
        result=subprocess.run([sys.executable,'-c','import config;print(config.HOST)'],cwd=ROOT,
            env=env,capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(),'127.0.0.1')

    def test_blank_database_initialization_and_repeat_preserves_data(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'nested'/'new.db'
            env=dict(os.environ,A1_DAILY_PUBLIC_DB_PATH=str(db),PYTHONUTF8='1')
            command=[sys.executable,str(ROOT/'main.py'),'--init-db']
            subprocess.run(command,cwd=folder,env=env,check=True,capture_output=True)
            with closing(sqlite3.connect(db)) as c,c:
                for table in ('study_records','vocabulary','state_history','browser_imports'):
                    self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
                self.assertEqual(c.execute("SELECT count(*) FROM app_state WHERE key='deutsch-a1-daily-public-demo-v1'").fetchone()[0],0)
                c.execute("INSERT INTO vocabulary(word,review_count) VALUES ('Test',9)")
            subprocess.run(command,cwd=folder,env=env,check=True,capture_output=True)
            with closing(sqlite3.connect(db)) as c:
                self.assertEqual(c.execute("SELECT review_count FROM vocabulary WHERE word='Test'").fetchone()[0],9)

    def test_version_does_not_create_database(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'never.db'
            result=subprocess.run([sys.executable,str(ROOT/'main.py'),'--version'],cwd=folder,
                env=dict(os.environ,A1_DAILY_PUBLIC_DB_PATH=str(db)),capture_output=True,check=True,text=True)
            self.assertIn('0.1.0',result.stdout);self.assertFalse(db.exists())

    def test_relative_paths_are_project_relative(self):
        result=subprocess.run([sys.executable,'-c','import config;print(config.DB_PATH);print(config.AUDIO_CACHE)'],
            cwd=ROOT,env=dict(os.environ,A1_DAILY_PUBLIC_DB_PATH='private/test.db',A1_DAILY_PUBLIC_AUDIO_CACHE='private/audio'),
            capture_output=True,text=True,check=True)
        self.assertIn(str(ROOT/'private/test.db'),result.stdout)
        self.assertIn(str(ROOT/'private/audio'),result.stdout)

    def test_personal_environment_cannot_select_public_database(self):
        env=dict(os.environ,DEUTSCH_DB_PATH='personal-only.db',DEUTSCH_PORT='8765')
        env.pop('A1_DAILY_PUBLIC_DB_PATH',None);env.pop('A1_DAILY_PUBLIC_PORT',None)
        result=subprocess.run([sys.executable,'-c','import config;print(config.DB_PATH);print(config.PORT)'],
            cwd=ROOT,env=env,capture_output=True,text=True,check=True)
        self.assertIn(str(ROOT/'data/public-study.db'),result.stdout)
        self.assertEqual(result.stdout.strip().splitlines()[-1],'8766')


class AuditTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('git'),'Git is needed to inspect release candidates')
    def test_release_allowlist_rejects_an_unreviewed_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            subprocess.run(['git','-C',folder,'init'],check=True,capture_output=True)
            (root/'public.txt').write_text('Public documentation',encoding='utf-8')
            (root/'RELEASE_FILES.txt').write_text('public.txt\nRELEASE_FILES.txt\n',encoding='utf-8')
            self.assertEqual(audit.audit(root)['status'],'PASS')
            (root/'unreviewed.txt').write_text('This extra file has not been approved.',encoding='utf-8')
            result=audit.audit(root)
            self.assertTrue(any(f['kind']=='outside-approved-release-list' for f in result['findings']))

    def test_secret_values_are_redacted(self):
        value=('sk-'+'proj-'+'x'*40).encode()
        result=audit.inspect_bytes(value,'sample')
        self.assertTrue(result);self.assertNotIn(value.decode(),json.dumps(result))

    def test_inline_json_secret_and_database_credentials_are_found(self):
        value=json.dumps({'password':'fictional-'+'x'*24}).encode()
        self.assertTrue(any(f['kind']=='assigned-secret' for f in audit.inspect_bytes(value,'sample.json')))
        url=('postgresql://test:'+'fictional-'+'x'*20+'@example.invalid/db').encode()
        result=audit.inspect_bytes(url,'settings')
        self.assertTrue(any(f['kind']=='database-credential-url' for f in result))
        self.assertNotIn(url.decode(),json.dumps(result))

    @unittest.skipUnless(shutil.which('git'),'Git is needed to inspect history')
    def test_removed_historical_secret_is_still_found(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            def git(*args):return subprocess.run(['git','-C',folder,*args],check=True,capture_output=True)
            git('init');git('config','user.name','Release Test');git('config','user.email','release@example.invalid')
            secret='gh'+'p_'+'a'*36
            (root/'old.txt').write_text(secret,encoding='utf-8');git('add','old.txt');git('commit','-m','test fixture')
            (root/'old.txt').unlink();git('add','-u');git('commit','-m','remove fixture')
            result=audit.audit(root)
            self.assertEqual(result['reachableCommits'],2)
            self.assertTrue(any(f['kind']=='github-token' and f['location'].startswith('git-blob:') for f in result['findings']))

    def test_personal_database_and_audio_are_rejected(self):
        self.assertTrue(audit.private_path('data/study.db'))
        self.assertTrue(audit.private_path('test.mp3'))
        self.assertTrue(audit.private_path('api_keys.txt'))
        self.assertTrue(audit.private_path('deutsch-a1-old-browser.json'))
        self.assertTrue(audit.private_path('backup_old/main.py'))
        self.assertFalse(audit.private_path('.env.example'))
        self.assertTrue(audit.inspect_bytes(b'SQLite format 3\0'+'fixture'.encode(),'renamed.bin'))
        self.assertTrue(audit.private_path('model.onnx'))
        embedded='data:'+'audio/mpeg;base64,'+'SUQz'
        self.assertTrue(any(f['kind']=='embedded-audio' for f in audit.inspect_bytes(embedded.encode(),'old.html')))

    @unittest.skipUnless(shutil.which('git'),'Git is needed to inspect commit identities')
    def test_exact_github_web_no_reply_is_allowed_and_other_mail_is_flagged(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            env=dict(os.environ,GIT_AUTHOR_NAME='Release Test',
                GIT_AUTHOR_EMAIL='1+fixture@users.noreply.github.com',
                GIT_COMMITTER_NAME='GitHub',GIT_COMMITTER_EMAIL='noreply@github.com')
            def git(*args):
                return subprocess.run(['git','-C',folder,*args],env=env,check=True,capture_output=True)
            git('init')
            (root/'public.txt').write_text('Public fixture',encoding='utf-8')
            git('add','public.txt');git('commit','-m','anonymous web fixture')
            self.assertEqual(audit.audit(root)['status'],'PASS')
            for index,email in enumerate(('fixture@example.org','fixture-person@github.com'),1):
                env['GIT_COMMITTER_EMAIL']=email
                (root/'public.txt').write_text('Public fixture '+str(index),encoding='utf-8')
                git('add','public.txt');git('commit','-m','identity review fixture')
                findings=audit.audit(root)['findings']
                self.assertEqual(sum(f['kind']=='author-email-needs-review' for f in findings),index)


if __name__=='__main__':unittest.main()
