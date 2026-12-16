"""Groq transcription with mocked HTTP; every failure must fall back locally."""
import io,json,tempfile,unittest,wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import httpx
import numpy as np
import ai_backend_settings as settings
import cloud_stt

KEY='gsk_synthetic_key_1234567890'
SEGMENT={'text':' Zapal światło.','start':0,'end':1.2,'avg_logprob':-.2,'no_speech_prob':.01,'compression_ratio':1.1}
def reply(status,body):return httpx.Response(status,json=body,request=httpx.Request('POST',cloud_stt.API))

class CloudSpeechTests(unittest.TestCase):
 def setUp(self):
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);self.root=Path(folder.name)/'app';self.root.mkdir()
  cloud_stt._paused.clear();self.pcm=np.array([0,.5,-2],dtype='float32')
 def configure(self):
  (self.root/'assistant_backend.json').write_text(json.dumps({'backend':'codex','stt':{'provider':'groq'}}))
  settings._write(settings.secret_path(self.root),{'groq_api_key':KEY},private=True)
 def test_disabled_never_uses_the_network(self):
  with patch('httpx.post') as post:self.assertIsNone(cloud_stt.transcribe(self.root,self.pcm))
  post.assert_not_called()
 def test_request_and_segments(self):
  self.configure()
  with patch('httpx.post',return_value=reply(200,{'text':'x','segments':[SEGMENT]})) as post:
   result=cloud_stt.transcribe(self.root,self.pcm,language='pl',prompt='a'*2000)
   cloud_stt.transcribe(self.root,self.pcm,retry=True)
  self.assertEqual(result[0].text,' Zapal światło.');self.assertEqual(result[0].avg_logprob,-.2)
  first,second=[call.kwargs for call in post.call_args_list]
  self.assertEqual(first['data']['language'],'pl');self.assertLessEqual(len(first['data']['prompt']),400)
  self.assertNotIn('language',second['data']);self.assertNotEqual(first['data']['model'],second['data']['model'])
  with wave.open(io.BytesIO(first['files']['file'][1])) as audio:
   self.assertEqual((audio.getframerate(),audio.getnchannels(),audio.getnframes()),(16000,1,3))
   self.assertEqual(np.frombuffer(audio.readframes(3),'<i2').tolist(),[0,16383,-32767])
 def test_failures_fall_back_and_pause(self):
  self.configure()
  for failure in (httpx.ConnectError('offline'),reply(429,{}),reply(200,{'text':'x'}),reply(200,{'text':'x','segments':[]})):
   cloud_stt._paused.clear()
   with patch('httpx.post',**({'side_effect':failure} if isinstance(failure,Exception) else {'return_value':failure})) as post:
    self.assertIsNone(cloud_stt.transcribe(self.root,self.pcm));self.assertIsNone(cloud_stt.transcribe(self.root,self.pcm))
   self.assertEqual(post.call_count,1,'an outage must not delay every command')
 def test_engine_uses_local_model_only_as_fallback(self):
  import native_engine
  engine=native_engine.Engine.__new__(native_engine.Engine);engine.model=Mock();engine.model.transcribe.return_value=([SimpleNamespace(text='lokalnie')],None)
  with patch.object(cloud_stt,'enabled',return_value=True):
   for cloud,expected,source in (([SimpleNamespace(text='chmura')],'chmura','groq'),(None,'lokalnie','local_fallback')):
    report={}
    with patch.object(cloud_stt,'transcribe',return_value=cloud):self.assertEqual(engine._transcribe(self.pcm,report,beam_size=3)[0].text,expected)
    self.assertEqual(report['stt_engine'],source)
  self.assertEqual(engine.model.transcribe.call_count,1)
 def test_save_checks_key_hides_it_and_survives_backend_changes(self):
  state=settings.public_state(self.root);models=reply(200,{'data':[{'id':cloud_stt.MODEL}]})
  with self.assertRaises(ValueError):cloud_stt.save(self.root,{'provider':'groq','expected_revision':state['revision']})
  with patch('httpx.get',return_value=reply(401,{})),self.assertRaises(ValueError):cloud_stt.save(self.root,{'provider':'groq','api_key':KEY,'expected_revision':state['revision']})
  self.assertFalse(cloud_stt.enabled(self.root))
  with patch('httpx.get',return_value=models):state=cloud_stt.save(self.root,{'provider':'groq','api_key':KEY,'expected_revision':state['revision']})
  self.assertEqual(state['stt'],{'provider':'groq','api_key_saved':True});self.assertNotIn(KEY,json.dumps(state))
  self.assertEqual(settings.secret_path(self.root).stat().st_mode&0o777,0o600)
  state=settings.save(self.root,{'backend':'codex','cli_model':'','expected_revision':state['revision']});self.assertEqual(state['stt']['provider'],'groq')
  state=cloud_stt.save(self.root,{'provider':'local','clear_api_key':True,'expected_revision':state['revision']})
  self.assertEqual(state['stt'],{'provider':'local','api_key_saved':False})
 def test_egress_policy_allows_groq(self):
  source=Path(cloud_stt.__file__).parent
  for name in ('offline_bot.py','device_agent_process.py'):self.assertIn("'api.groq.com'",(source/name).read_text(encoding='utf-8-sig'))

if __name__=='__main__':unittest.main()
