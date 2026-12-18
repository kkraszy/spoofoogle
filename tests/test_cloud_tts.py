"""Azure speech synthesis with mocked HTTP; every failure must fall back to Piper."""
import io,json,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import Mock,patch
import httpx
import numpy as np
import ai_backend_settings as settings
import cloud_tts

KEY='a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6'
def audio(frames=(0,16384,-16384)):
 output=io.BytesIO()
 with wave.open(output,'wb') as target:
  target.setnchannels(1);target.setsampwidth(2);target.setframerate(24000);target.writeframes(np.array(frames,'<i2').tobytes())
 return output.getvalue()
def reply(status,content=b'',body=None):
 request=httpx.Request('POST','https://westeurope.tts.speech.microsoft.com/cognitiveservices/v1')
 return httpx.Response(status,json=body,request=request) if body is not None else httpx.Response(status,content=content,request=request)

class CloudVoiceTests(unittest.TestCase):
 def setUp(self):
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);self.root=Path(folder.name)/'app';self.root.mkdir()
  cloud_tts._paused.clear()
 def configure(self,voice='pl-PL-MarekNeural',region='northeurope'):
  (self.root/'assistant_backend.json').write_text(json.dumps({'backend':'claude','tts':{'provider':'azure','region':region,'voice':voice}}))
  settings._write(settings.secret_path(self.root),{'azure_speech_key':KEY},private=True)
 def test_disabled_never_uses_the_network(self):
  with patch('httpx.post') as post:self.assertIsNone(cloud_tts.synthesize(self.root,'Dzień dobry.'))
  post.assert_not_called();self.assertEqual(cloud_tts.settings(self.root)['provider'],'piper')
 def test_request_uses_region_voice_escaped_ssml_and_speed(self):
  self.configure()
  with patch('httpx.post',return_value=reply(200,audio())) as post:
   result=cloud_tts.synthesize(self.root,'Kot & <pies>',speed=1.2)
  self.assertEqual(result,audio());call=post.call_args
  self.assertEqual(call.args[0],'https://northeurope.tts.speech.microsoft.com/cognitiveservices/v1')
  self.assertEqual(call.kwargs['headers']['Ocp-Apim-Subscription-Key'],KEY)
  self.assertEqual(call.kwargs['headers']['X-Microsoft-OutputFormat'],'riff-24khz-16bit-mono-pcm')
  body=call.kwargs['content'].decode()
  self.assertIn("xml:lang='pl-PL'",body);self.assertIn("name='pl-PL-MarekNeural'",body);self.assertIn("rate='+20%'",body)
  self.assertIn('Kot &amp; &lt;pies&gt;',body);self.assertNotIn('<pies>',body)
 def test_failures_fall_back_and_pause(self):
  self.configure()
  for failure in (httpx.ConnectError('offline'),reply(401),reply(200,b'not audio'),reply(200,audio(()))):
   cloud_tts._paused.clear()
   with patch('httpx.post',**({'side_effect':failure} if isinstance(failure,Exception) else {'return_value':failure})) as post:
    self.assertIsNone(cloud_tts.synthesize(self.root,'Tekst.'));self.assertIsNone(cloud_tts.synthesize(self.root,'Tekst.'))
   self.assertEqual(post.call_count,1,'an outage must not delay every answer')
 def test_worker_prefers_azure_and_falls_back_to_piper(self):
  self.configure();local=Mock(voice_id='pl_PL-gosia-medium');local.chunks.return_value=iter([(np.zeros(3,'float32'),22050)])
  worker=cloud_tts.CloudSpeechWorker(local,self.root)
  with tempfile.TemporaryDirectory() as folder:
   text=Path(folder)/'text.txt';wav=Path(folder)/'speech.wav';text.write_text('Gotowe.',encoding='utf-8')
   with patch.object(cloud_tts,'synthesize',return_value=audio()):worker.speak(text,wav)
   self.assertEqual(wav.read_bytes(),audio());local.speak.assert_not_called();self.assertEqual(worker.voice_id,'azure:pl-PL-MarekNeural')
   with patch.object(cloud_tts,'synthesize',return_value=None):worker.speak(text,wav)
   local.speak.assert_called_once_with(text,wav);self.assertEqual(worker.voice_id,'pl_PL-gosia-medium')
  with patch.object(cloud_tts,'synthesize',return_value=audio()):(samples,rate),=list(worker.chunks('Gotowe.'))
  self.assertEqual(rate,24000);self.assertEqual(samples.dtype,np.float32);self.assertAlmostEqual(float(samples[1]),.5)
  with patch.object(cloud_tts,'synthesize',return_value=None):self.assertEqual(len(list(worker.chunks('Gotowe.'))),1)
  local.chunks.assert_called_once_with('Gotowe.')
 def test_save_checks_key_and_voice_hides_key_and_survives_backend_changes(self):
  state=settings.public_state(self.root);voices=reply(200,body=[{'ShortName':'pl-PL-ZofiaNeural'},{'ShortName':'pl-PL-MarekNeural'}])
  self.assertEqual(state['tts']['provider'],'piper');self.assertIn('westeurope',state['tts']['regions'])
  with self.assertRaises(ValueError):cloud_tts.save(self.root,{'provider':'azure','expected_revision':state['revision']})
  for bad in ({'region':'mars'},{'voice':'Zofia'},{'api_key':'short'}):
   with self.assertRaises(ValueError):cloud_tts.save(self.root,{'provider':'azure','api_key':KEY,'expected_revision':state['revision'],**bad})
  with patch('httpx.get',return_value=reply(401)),self.assertRaises(ValueError):cloud_tts.save(self.root,{'provider':'azure','api_key':KEY,'expected_revision':state['revision']})
  with patch('httpx.get',return_value=voices),self.assertRaises(ValueError):cloud_tts.save(self.root,{'provider':'azure','api_key':KEY,'voice':'pl-PL-AgnieszkaNeural','expected_revision':state['revision']})
  self.assertFalse(cloud_tts.enabled(self.root))
  with patch('httpx.get',return_value=voices) as get:
   state=cloud_tts.save(self.root,{'provider':'azure','api_key':KEY,'region':'swedencentral','voice':'pl-PL-MarekNeural','expected_revision':state['revision']})
  self.assertTrue(get.call_args.args[0].startswith('https://swedencentral.tts.speech.microsoft.com/'))
  self.assertEqual({k:state['tts'][k] for k in ('provider','region','voice','api_key_saved')},{'provider':'azure','region':'swedencentral','voice':'pl-PL-MarekNeural','api_key_saved':True})
  self.assertNotIn(KEY,json.dumps(state));self.assertEqual(settings.secret_path(self.root).stat().st_mode&0o777,0o600)
  with self.assertRaises(ValueError):cloud_tts.save(self.root,{'provider':'piper','expected_revision':'stale'})
  state=settings.save(self.root,{'backend':'codex','cli_model':'','expected_revision':state['revision']});self.assertEqual(state['tts']['provider'],'azure')
  state=cloud_tts.save(self.root,{'provider':'piper','clear_api_key':True,'expected_revision':state['revision']})
  self.assertEqual((state['tts']['provider'],state['tts']['api_key_saved']),('piper',False))
 def test_egress_policy_allows_every_selectable_region(self):
  source=Path(cloud_tts.__file__).parent
  self.assertEqual(len(cloud_tts.HOSTS),len(cloud_tts.REGIONS));self.assertIn('westeurope.tts.speech.microsoft.com',cloud_tts.HOSTS)
  for name in ('offline_bot.py','device_agent_process.py'):self.assertIn('TTS_HOSTS',(source/name).read_text(encoding='utf-8-sig'))
  from egress_policy import EgressPolicy
  policy=EgressPolicy(lan='192.168.0.0/24',api_host='localhost',extra_api_hosts=cloud_tts.HOSTS)
  policy.check_dns('polandcentral.tts.speech.microsoft.com')
  with self.assertRaises(PermissionError):policy.check_dns('evil.tts.speech.microsoft.com.example.org')

if __name__=='__main__':unittest.main()
