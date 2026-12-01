"""Run with python -m unittest discover -s tests -v. Never writes the user's DB."""
import copy
import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

TEST_ROOT = tempfile.TemporaryDirectory()
os.environ['A1_DAILY_PUBLIC_DB_PATH'] = str(Path(TEST_ROOT.name)/'study.db')
import database
import study_storage as storage
import main
import voice_service


def state():
    return {**{k:{} for k in storage.MAPS},'minutes':30,'day':0,'contentPackId':'public-demo-library-20261201'}


class StorageTests(unittest.TestCase):
    def setUp(self):
        with closing(sqlite3.connect(database.DB_PATH)) as c, c:
            for table in ('app_state','state_history','browser_imports','study_records','vocabulary'):
                c.execute(f'DELETE FROM {table}')
        database.init_db()

    def test_additive_migration_preserves_original(self):
        old=state();old['known']['0-1']=True
        stored=json.dumps({'revision':5,'state':old},ensure_ascii=False)
        with closing(sqlite3.connect(database.DB_PATH)) as c, c:
            c.execute('INSERT INTO app_state(key,value) VALUES (?,?)',(storage.KEY,stored))
            c.execute("INSERT INTO vocabulary(word,review_count) VALUES ('Hallo',3)")
        database.init_db()
        with closing(sqlite3.connect(database.DB_PATH)) as c:
            self.assertEqual(c.execute('SELECT value FROM app_state WHERE key=?',(storage.KEY,)).fetchone()[0],stored)
            self.assertEqual(c.execute("SELECT review_count FROM vocabulary WHERE word='Hallo'").fetchone()[0],3)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_compare_and_swap_and_history(self):
        a=state();first=storage.write_state(0,a)
        b=copy.deepcopy(a);b['drafts']['essay0']='Guten Tag'
        self.assertIsNone(storage.write_state(0,b))
        self.assertEqual(storage.read_state()['state'],a)
        self.assertEqual(storage.write_state(first['revision'],b)['revision'],2)
        with closing(sqlite3.connect(database.DB_PATH)) as c:
            self.assertEqual(json.loads(c.execute('SELECT state FROM state_history').fetchone()[0]),a)
        self.assertEqual(storage.read_state()['state']['drafts']['essay0'],'Guten Tag')

    def test_two_parallel_writers_only_one_commits(self):
        storage.write_state(0,state());results=[];barrier=threading.Barrier(2)
        def writer(day):
            value=state();value['day']=day;barrier.wait();results.append(storage.write_state(1,value))
        threads=[threading.Thread(target=writer,args=(n,)) for n in (1,2)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertEqual(storage.read_state()['revision'],2)

    def test_legacy_merge_deduplicates_and_archives_conflicts(self):
        current=state();current['drafts']['essay0']='new';current['known']['0-0']=False
        storage.write_state(0,current)
        old=state();old['drafts']={'essay0':'old','essay1':'extra'};old['known']['0-0']=True
        imported=storage.import_legacy(old)
        self.assertEqual(imported['state']['drafts'],{'essay0':'new','essay1':'extra'})
        self.assertIs(imported['state']['known']['0-0'],False)
        self.assertEqual(imported['skippedFields'],2)
        again=storage.import_legacy(old)
        self.assertTrue(again['alreadyImported']);self.assertEqual(again['revision'],imported['revision'])
        with closing(sqlite3.connect(database.DB_PATH)) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM browser_imports').fetchone()[0],1)
            self.assertEqual(json.loads(c.execute('SELECT original_state FROM browser_imports').fetchone()[0]),old)

    def test_empty_phone_cannot_overwrite_existing(self):
        old=state();old['days']={'0':{'vocab':5}};storage.write_state(0,old)
        self.assertIsNone(storage.write_state(0,state()))
        self.assertEqual(storage.import_legacy(state())['state']['days'],old['days'])

    def test_rejects_bad_state(self):
        for value in ({}, {**state(),'day':True}, {**state(),'minutes':16},
                      {**state(),'drafts':{'__proto__':{}}}, {**state(),'actualSeconds':{'2026-12-01':{'a':-1}}}):
            with self.assertRaises(ValueError):storage.write_state(0,value)


class ApiTests(unittest.TestCase):
    setUp = StorageTests.setUp
    @classmethod
    def setUpClass(cls):
        cls.server=main.create_server('127.0.0.1',0)
        cls.port=cls.server.server_address[1];cls.url=f'http://127.0.0.1:{cls.port}'
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()

    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()

    def api(self,path,payload=None,origin=None,host=None,headers=None):
        headers=dict(headers or {})
        if origin:headers['Origin']=origin
        if host:headers['Host']=host
        if payload is not None:headers['Content-Type']='application/json'
        request=Request(self.url+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers)
        try:
            with urlopen(request,timeout=5) as response:return response.status,response.headers,response.read()
        except HTTPError as error:
            with error:return error.code,error.headers,error.read()

    def test_api_round_trip_conflict_export(self):
        value=state();value['drafts']['essay0']='Hallo aus Sitzung A'
        code,_,body=self.api('/api/study-state',{'clientVersion':2,'revision':0,'state':value},self.url)
        self.assertEqual(code,200);saved=json.loads(body)
        code,_,body=self.api('/api/study-state',{'clientVersion':2,'revision':0,'state':state()},self.url)
        self.assertEqual(code,409);self.assertEqual(json.loads(body)['state'],value)
        code,_,body=self.api('/api/study-export');self.assertEqual(code,200);self.assertEqual(json.loads(body)['revision'],saved['revision'])

    def test_lan_and_foreign_origin_rejected(self):
        host=f'192.0.2.10:{self.port}'
        self.assertEqual(self.api('/api/study-state',{'clientVersion':2,'revision':0,'state':state()},'http://'+host,host)[0],403)
        self.assertEqual(self.api('/api/study-state',{},'https://evil.example')[0],403)
        self.assertEqual(self.api('/api/study-state',host='evil.example')[0],403)

    def test_cross_site_read_write_and_framing_are_blocked(self):
        self.assertEqual(self.api('/api/study-export',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
        self.assertEqual(self.api('/api/study-state',{'clientVersion':2,'revision':0,'state':state()},headers={'Sec-Fetch-Site':'cross-site'})[0],403)
        headers=self.api('/')[1]
        self.assertEqual(headers['X-Frame-Options'],'DENY')
        self.assertIn("frame-ancestors 'none'",headers['Content-Security-Policy'])

    def test_lan_bind_is_rejected(self):
        for host in ('0.0.0.0','192.0.2.10','::'):
            with self.assertRaises(ValueError):main.create_server(host,0)

    def test_stale_client_rejected(self):
        self.assertEqual(self.api('/api/study-state',{'revision':0,'state':state()},self.url)[0],426)

    def test_static_and_status(self):
        self.assertEqual(self.api('/')[0],200)
        code,_,body=self.api('/api/status');self.assertEqual(code,200);self.assertFalse(json.loads(body)['pwaEnabled'])
        self.assertEqual(self.api('/../data/study.db')[0],404)

    def test_personal_backup_rejected_without_state_change(self):
        before=storage.read_state()
        personal=state();personal.pop('contentPackId');personal['drafts']['essay0']='private fixture'
        for path in ('/api/study-state','/api/study-import'):
            code,_,body=self.api(path,{'clientVersion':2,'revision':before['revision'],'state':personal},self.url)
            self.assertEqual(code,400);self.assertIn('拒绝',json.loads(body)['error'])
        self.assertEqual(storage.read_state(),before)

    def test_real_default_speech_endpoint_is_disabled_without_network(self):
        # HTTP request is local; forbid outbound synthesis inside the provider.
        with patch.object(voice_service,'_provider',voice_service.DisabledProvider()):
            code,_,body=self.api('/api/tts?text=Hallo')
        self.assertEqual(code,503);self.assertIn('关闭',json.loads(body)['error'])
        status=json.loads(self.api('/api/status')[2])
        self.assertEqual(status['speechProvider'],'disabled');self.assertEqual(status['lanUrls'],[])

    def test_resolved_file_outside_web_is_rejected(self):
        outside=main.ROOT/'data'/'study.db'
        with patch.object(main.Handler,'translate_path',return_value=str(outside)):
            self.assertEqual(self.api('/pretend-public-file')[0],403)

    def test_audio_text_not_in_access_logs(self):
        with patch.object(main, 'get_audio', return_value=b'ID3test'), patch.object(main.Handler, 'log_message') as log:
            self.api('/api/tts?text=PRIVATE-DRAFT-MARKER')
        self.assertNotIn('PRIVATE-DRAFT-MARKER', str(log.call_args_list))
        self.assertIn('/api/tts', str(log.call_args_list))

    def test_audio_routes_and_specific_failure(self):
        with patch.object(main,'get_audio',return_value=b'ID3test'):
            code,headers,body=self.api('/api/tts?text=Hallo');self.assertEqual(code,200);self.assertEqual(headers['Content-Type'],'audio/mpeg')
        with patch.object(main,'get_audio',side_effect=main.SpeechUnavailable('语音默认关闭')):
            code,_,body=self.api('/api/tts?text=Hallo');self.assertEqual(code,503);self.assertIn('关闭',json.loads(body)['error'])
        self.assertEqual(self.api('/api/tts?text=Hallo&voice=bad')[0],400)

    def test_safari_audio_range(self):
        with patch.object(main,'get_audio',return_value=b'ID3test'):
            code,headers,body=self.api('/api/tts?text=Hallo',headers={'Range':'bytes=0-1'})
            self.assertEqual(code,206);self.assertEqual(body,b'ID');self.assertEqual(headers['Content-Range'],'bytes 0-1/7')
            self.assertEqual(self.api('/api/tts?text=Hallo',headers={'Range':'bytes=-4'})[2],b'test')
            self.assertEqual(self.api('/api/tts?text=Hallo',headers={'Range':'bytes=8-9'})[0],416)


class ProviderTests(unittest.TestCase):
    def test_default_provider_never_creates_audio(self):
        with tempfile.TemporaryDirectory() as folder, patch('socket.create_connection',side_effect=AssertionError('No network allowed')):
            with self.assertRaises(voice_service.SpeechUnavailable):
                voice_service.get_audio('New demo text','default','-15%')
            self.assertEqual(list(Path(folder).iterdir()),[])

    def test_provider_contract_can_use_a_local_stub(self):
        class Stub:
            provider_id='test-local'
            def synthesize(self,request):
                self.request=request
                return b'ID3-test-only'
        provider=Stub()
        with patch.object(voice_service,'_provider',provider):
            self.assertEqual(voice_service.get_audio('Test','default','-25%'),b'ID3-test-only')
            self.assertEqual(provider.request.language,'de-DE')
            self.assertEqual(provider.request.rate,'-25%')


database.init_db()
if __name__=='__main__':unittest.main()
