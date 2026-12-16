"""Provider errors reduced to safe categories; no raw messages or credentials retained."""
import hashlib,json,logging,time,string
from functools import lru_cache
from pathlib import Path

BALANCE={'credit_balance_exhausted','insufficient_balance'}
SPEND={'billing_hard_limit_reached','organization_spend_limit_exceeded','project_spend_limit_exceeded','api_key_spend_limit_exceeded'}
QUOTA={'insufficient_quota','organization_usage_limit_exceeded'}
RATE={'rate_limit_exceeded','rate_limit_error','slow_down'}
PROVIDER_CODES=BALANCE|SPEND|QUOTA|RATE|{'invalid_api_key','model_not_found','server_is_overloaded'}
CODES={'insufficient_balance','spend_limit','billing_quota','rate_limited','authentication','model_unavailable','timeout','api_unavailable','api_error'}

class ResponseFailure(RuntimeError):
 def __init__(self,code):self.code=code;super().__init__('Provider response failed')

def classify(error,provider='openai'):
 body=getattr(error,'body',None)
 if isinstance(body,dict) and isinstance(body.get('error'),dict):body=body['error']
 if not isinstance(body,dict):body={}
 raw=getattr(error,'code',None) or body.get('code');kind=getattr(error,'type',None) or body.get('type')
 raw=raw if isinstance(raw,str) and raw in PROVIDER_CODES else None
 kind=kind if isinstance(kind,str) and kind in PROVIDER_CODES else None
 status=getattr(error,'status_code',None)
 if status is None:status=getattr(getattr(error,'response',None),'status_code',None)
 status=status if type(status) is int and 100<=status<=599 else None
 name=type(error).__name__
 if raw in BALANCE or provider=='deepseek' and status==402:code='insufficient_balance'
 elif raw in SPEND:code='spend_limit'
 elif raw in QUOTA or kind in QUOTA:code='billing_quota'
 elif raw in RATE or status==429 or name=='RateLimitError':code='rate_limited'
 elif raw=='invalid_api_key' or status==401 or name=='AuthenticationError':code='authentication'
 elif raw=='model_not_found' or status==404:code='model_unavailable'
 elif name in ('APITimeoutError','TimeoutError','ReadTimeout','ConnectTimeout'):code='timeout'
 elif status is not None and status>=500:code='api_unavailable'
 else:code='api_error'
 return {'error_code':code,**({'http_status':status} if status else {}),**({'provider_error_code':raw} if raw else {})}

@lru_cache(maxsize=1)
def message_catalog():
 value=json.loads((Path(__file__).parent/'assets/speech_messages/api_errors.json').read_text(encoding='utf-8-sig'))
 if value.get('schema')!=1 or not isinstance(value.get('languages'),dict) or 'en' not in value['languages']:raise ValueError('Invalid API message catalog')
 for messages in value['languages'].values():
  if not isinstance(messages,dict) or set(messages)!=CODES|{'action_uncertain'}:raise ValueError('Incomplete API message catalog')
  for text in messages.values():
   if not isinstance(text,str) or not text.strip() or len(text)>500:raise ValueError('Invalid API message')
   if any(field is not None and (field!='provider' or spec or conversion) for _,field,spec,conversion in string.Formatter().parse(text)):raise ValueError('Invalid API message placeholder')
 return value['languages']

def message(error,provider='openai',language='pl',action_started=False):
 values=message_catalog();code=language.lower().replace('_','-').split('-')[0] if isinstance(language,str) else 'en'
 messages=values.get(code,values['en']);key='action_uncertain' if action_started else classify(error,provider)['error_code']
 return messages[key].format(provider={'deepseek':'DeepSeek','claude':'Claude'}.get(provider,'OpenAI'))


def _identity(root,provider):
 from ai_backend_settings import credentials
 return hashlib.sha256((provider+'|'+credentials(root,provider)).encode()).hexdigest()

def _path(root,provider):
 from ai_backend_settings import shared_root
 return shared_root(root).parent/('runtime/'+provider+'_last_api_error.json')

def record(root,provider,details=None,expected_key=None):
 if provider not in ('openai','deepseek'):return
 try:
  from ai_backend_settings import shared_root,_write,credentials
  from speaker_settings import config_lock
  safe={key:details[key] for key in ('error_code','http_status','provider_error_code') if key in details} if details else None
  with config_lock(shared_root(root)):
   if expected_key is not None and credentials(root,provider)!=expected_key:return
   _write(_path(root,provider),{'fingerprint':_identity(root,provider),'checked_at':time.time(),'error':safe})
 except (OSError,ValueError,TypeError):logging.warning('[api-status] status could not be saved; details omitted')

def last_error(root,provider):
 from ai_backend_settings import _read
 value=_read(_path(root,provider),{})
 if value.get('fingerprint')!=_identity(root,provider):return None
 error=value.get('error')
 if not isinstance(error,dict) or error.get('error_code') not in CODES:return None
 return {key:error[key] for key in ('error_code','http_status','provider_error_code') if key in error}|{'checked_at':value.get('checked_at')}
