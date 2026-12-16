"""Optional Groq speech-to-text. Any failure returns None: the local model takes over."""
import io,logging,math,threading,time,wave
from types import SimpleNamespace
from ai_backend_settings import _read,_write,public_state,secret,secret_path,shared_root

API='https://api.groq.com/openai/v1'
MODEL='whisper-large-v3-turbo'
# A repeat of the same model would return the same text, so retries use another.
RETRY_MODEL='whisper-large-v3'
PAUSE_SECONDS=60
_lock=threading.Lock();_paused={}

def enabled(root):
 value=_read(shared_root(root)/'assistant_backend.json',{}).get('stt',{})
 return isinstance(value,dict) and value.get('provider')=='groq'

def wav(pcm):
 import numpy as np
 output=io.BytesIO()
 with wave.open(output,'wb') as target:
  target.setnchannels(1);target.setsampwidth(2);target.setframerate(16000)
  target.writeframes((np.clip(pcm,-1,1)*32767).astype('<i2').tobytes())
 return output.getvalue()

def _segments(body):
 result=[]
 for item in body['segments']:
  numbers={name:float(item[name]) for name in ('start','end','avg_logprob','no_speech_prob','compression_ratio')}
  if not all(math.isfinite(value) for value in numbers.values()):raise ValueError('Invalid transcription metadata')
  result.append(SimpleNamespace(text=str(item['text']),**numbers))
 if not result and str(body.get('text','')).strip():raise ValueError('Transcription without segments')
 return result

def transcribe(root,pcm,*,language=None,prompt='',retry=False):
 """Return Whisper-like segments, or None when the local model should be used."""
 if not enabled(root):return None
 key=secret(root).get('groq_api_key')
 if not key:return None
 with _lock:
  if _paused.get(key,0)>time.monotonic():return None
 import httpx
 # Groq rejects prompts above 224 tokens; the hint is optional vocabulary.
 fields={'model':RETRY_MODEL if retry else MODEL,'response_format':'verbose_json','temperature':'0','prompt':prompt[:400]}
 if language:fields['language']=language
 try:
  response=httpx.post(API+'/audio/transcriptions',headers={'Authorization':'Bearer '+key},data=fields,files={'file':('speech.wav',wav(pcm),'audio/wav')},
   timeout=httpx.Timeout(5,connect=2),trust_env=False)
  response.raise_for_status()
  return _segments(response.json())
 except (httpx.HTTPError,OSError,ValueError,KeyError,TypeError) as error:
  status=getattr(getattr(error,'response',None),'status_code',None)
  logging.warning('[cloud-stt] using local Whisper type=%s http_status=%s',type(error).__name__,status)
  # Do not add the network timeout to every command during an outage.
  with _lock:_paused.clear();_paused[key]=time.monotonic()+PAUSE_SECONDS
  return None

def check_key(key):
 import httpx
 try:response=httpx.get(API+'/models',headers={'Authorization':'Bearer '+key},timeout=10,trust_env=False)
 except httpx.HTTPError:raise ValueError('Nie można połączyć się z Groq API. Sprawdź internet na serwerze.') from None
 if response.status_code in (401,403):raise ValueError('Groq odrzucił klucz API.')
 try:
  response.raise_for_status();models={item['id'] for item in response.json()['data']}
 except (httpx.HTTPError,ValueError,KeyError,TypeError):raise ValueError('Groq API zwróciło błąd. Spróbuj ponownie później.') from None
 if MODEL not in models:raise ValueError('Model Whisper nie jest dostępny dla tego klucza Groq.')

def save(root,data):
 from speaker_settings import config_lock
 if not isinstance(data,dict) or set(data)-{'expected_revision','provider','api_key','clear_api_key'} or data.get('provider') not in ('local','groq') or type(data.get('clear_api_key',False)) is not bool:raise ValueError('Nieprawidłowe ustawienia rozpoznawania mowy.')
 key=data.get('api_key','')
 if not isinstance(key,str) or key and (not key.startswith('gsk_') or not key.isascii() or not key.isprintable() or not 20<=len(key)<=300):raise ValueError('Nieprawidłowy format klucza Groq.')
 clear=data.get('clear_api_key',False)
 if clear and (key or data['provider']=='groq'):raise ValueError('Przed usunięciem klucza Groq wybierz lokalnego Whispera.')
 selected=key or secret(root).get('groq_api_key')
 if data['provider']=='groq' and not selected:raise ValueError('Najpierw podaj klucz Groq API.')
 if key or data['provider']=='groq':check_key(selected)
 with config_lock(shared_root(root)):
  if public_state(root)['revision']!=data.get('expected_revision'):raise ValueError('Ustawienia AI zmieniły się. Odśwież panel przed zapisem.')
  stored=secret(root)
  if clear:stored.pop('groq_api_key',None)
  if key:stored['groq_api_key']=key
  path=shared_root(root)/'assistant_backend.json';raw=_read(path,{});raw['stt']={'provider':data['provider']}
  _write(secret_path(root),stored,private=True);_write(path,raw)
 return public_state(root)
