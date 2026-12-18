"""Optional Azure neural text-to-speech. Any failure falls back to local Piper."""
import io,logging,re,threading,time,wave
from pathlib import Path
from xml.sax.saxutils import escape
from ai_backend_settings import _read,_write,public_state,secret,secret_path,shared_root

# A fixed region list keeps the egress allowlist static: no restart after a change.
REGIONS=('westeurope','northeurope','germanywestcentral','swedencentral','francecentral','uksouth','switzerlandnorth',
 'norwayeast','italynorth','polandcentral','eastus','eastus2','westus','westus2','westus3','centralus','canadacentral',
 'eastasia','southeastasia','japaneast','australiaeast','centralindia')
HOSTS=tuple(region+'.tts.speech.microsoft.com' for region in REGIONS)
DEFAULT_REGION='westeurope'
DEFAULT_VOICE='pl-PL-ZofiaNeural'
SUGGESTED_VOICES=('pl-PL-ZofiaNeural','pl-PL-AgnieszkaNeural','pl-PL-MarekNeural')
OUTPUT_FORMAT='riff-24khz-16bit-mono-pcm'
PAUSE_SECONDS=60
VOICE_PATTERN=r'[a-z]{2,3}-[A-Z]{2,4}-[A-Za-z0-9]{2,60}Neural'
_lock=threading.Lock();_paused={}

def settings(root):
 value=_read(shared_root(root)/'assistant_backend.json',{}).get('tts',{})
 value=value if isinstance(value,dict) else {}
 region=value.get('region') if value.get('region') in REGIONS else DEFAULT_REGION
 voice=value.get('voice') if isinstance(value.get('voice'),str) and re.fullmatch(VOICE_PATTERN,value['voice']) else DEFAULT_VOICE
 return {'provider':'azure' if value.get('provider')=='azure' else 'piper','region':region,'voice':voice}

def enabled(root):return settings(root)['provider']=='azure'

def ssml(text,voice,speed=1.0):
 language=voice.rsplit('-',1)[0]
 rate='{:+d}%'.format(round((max(.5,min(2.,float(speed)))-1)*100))
 return (f"<speak version='1.0' xml:lang='{language}'><voice name='{voice}'>"
  f"<prosody rate='{rate}'>{escape(text)}</prosody></voice></speak>").encode('utf-8')

def _endpoint(region):return f'https://{region}.tts.speech.microsoft.com/cognitiveservices'

def synthesize(root,text,*,speed=1.0):
 """Return 24 kHz mono 16-bit WAV bytes, or None when Piper should speak."""
 config=settings(root)
 if config['provider']!='azure':return None
 key=secret(root).get('azure_speech_key')
 if not key or not isinstance(text,str) or not text.strip() or len(text)>12000:return None
 with _lock:
  if _paused.get(key,0)>time.monotonic():return None
 import httpx
 try:
  response=httpx.post(_endpoint(config['region'])+'/v1',content=ssml(text,config['voice'],speed),
   headers={'Ocp-Apim-Subscription-Key':key,'Content-Type':'application/ssml+xml','X-Microsoft-OutputFormat':OUTPUT_FORMAT,'User-Agent':'spoofoogle'},
   timeout=httpx.Timeout(8,connect=2),trust_env=False)
  response.raise_for_status()
  audio=response.content
  with wave.open(io.BytesIO(audio)) as check:
   if check.getnchannels()!=1 or check.getsampwidth()!=2 or check.getnframes()<=0:raise ValueError('Unexpected Azure audio')
  return audio
 except (httpx.HTTPError,OSError,ValueError,EOFError,wave.Error) as error:
  status=getattr(getattr(error,'response',None),'status_code',None)
  logging.warning('[cloud-tts] using local Piper type=%s http_status=%s',type(error).__name__,status)
  # Do not add the network timeout to every answer during an outage.
  with _lock:_paused.clear();_paused[key]=time.monotonic()+PAUSE_SECONDS
  return None

def pcm(audio):
 import numpy as np
 with wave.open(io.BytesIO(audio)) as source:
  rate=source.getframerate();frames=source.readframes(source.getnframes())
 return np.frombuffer(frames,'<i2').astype('float32')/32768.,rate

class CloudSpeechWorker:
 """Azure first, the wrapped local Piper worker as fallback; same interface."""
 def __init__(self,local,root=None):
  self.local=local;self.root=Path(root) if root else Path(__file__).resolve().parent
  self.voice_id=getattr(local,'voice_id',None)
 def _speed(self):
  from speech_preferences import load
  try:return load(self.root)['piper_speed']
  except (OSError,ValueError,KeyError):return 1.0
 def _cloud(self,text):
  audio=synthesize(self.root,text,speed=self._speed())
  if audio is not None:self.voice_id='azure:'+settings(self.root)['voice']
  return audio
 def speak(self,text_file,output_path):
  audio=self._cloud(Path(text_file).read_text(encoding='utf-8-sig'))
  if audio is not None:Path(output_path).write_bytes(audio);return
  self.local.speak(text_file,output_path);self.voice_id=getattr(self.local,'voice_id',None)
 def chunks(self,text):
  audio=self._cloud(text)
  if audio is not None:
   samples,rate=pcm(audio);yield samples,rate;return
  self.voice_id=getattr(self.local,'voice_id',None)
  yield from self.local.chunks(text)
 def warm(self):self.local.warm()
 def close(self):self.local.close()

def check_key(key,region,voice):
 import httpx
 try:response=httpx.get(_endpoint(region)+'/voices/list',headers={'Ocp-Apim-Subscription-Key':key},timeout=10,trust_env=False)
 except httpx.HTTPError:raise ValueError('Nie można połączyć się z Azure. Sprawdź internet na serwerze i region.') from None
 if response.status_code in (401,403):raise ValueError('Azure odrzucił klucz. Sprawdź klucz i region zasobu Speech.')
 try:
  response.raise_for_status();voices={item['ShortName'] for item in response.json()}
 except (httpx.HTTPError,ValueError,KeyError,TypeError):raise ValueError('Azure zwrócił błąd. Spróbuj ponownie później.') from None
 if voice not in voices:raise ValueError('Ten głos nie jest dostępny w wybranym regionie Azure.')

def save(root,data):
 from speaker_settings import config_lock
 allowed={'expected_revision','provider','api_key','clear_api_key','region','voice'}
 if not isinstance(data,dict) or set(data)-allowed or data.get('provider') not in ('piper','azure') or type(data.get('clear_api_key',False)) is not bool:raise ValueError('Nieprawidłowe ustawienia głosu.')
 current=settings(root);region=data.get('region',current['region']);voice=data.get('voice',current['voice'])
 if region not in REGIONS:raise ValueError('Nieobsługiwany region Azure.')
 if not isinstance(voice,str) or not re.fullmatch(VOICE_PATTERN,voice):raise ValueError('Nieprawidłowa nazwa głosu Azure, np. pl-PL-ZofiaNeural.')
 key=data.get('api_key','')
 if not isinstance(key,str) or key and (not key.isascii() or not key.isalnum() or not 20<=len(key)<=200):raise ValueError('Nieprawidłowy format klucza Azure.')
 clear=data.get('clear_api_key',False)
 if clear and (key or data['provider']=='azure'):raise ValueError('Przed usunięciem klucza Azure wybierz lokalnego Pipera.')
 selected=key or secret(root).get('azure_speech_key')
 if data['provider']=='azure' and not selected:raise ValueError('Najpierw podaj klucz Azure Speech.')
 if key or data['provider']=='azure':check_key(selected,region,voice)
 with config_lock(shared_root(root)):
  if public_state(root)['revision']!=data.get('expected_revision'):raise ValueError('Ustawienia AI zmieniły się. Odśwież panel przed zapisem.')
  stored=secret(root)
  if clear:stored.pop('azure_speech_key',None)
  if key:stored['azure_speech_key']=key
  path=shared_root(root)/'assistant_backend.json';raw=_read(path,{});raw['tts']={'provider':data['provider'],'region':region,'voice':voice}
  _write(secret_path(root),stored,private=True);_write(path,raw)
 with _lock:_paused.clear()
 return public_state(root)
