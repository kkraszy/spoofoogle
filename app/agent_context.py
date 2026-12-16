"""Explicit household facts plus supplementary speaker facts; no conversation storage."""
import json
from pathlib import Path
from assistant_instruction_catalog import LANGUAGES
LIMITS={'shared':6000,'speaker':3000}
SHARED_BOUNDARY='# Lokalnie zainstalowana instrukcja Home Assistant Best Practices'

def validate(data):
 import re
 if not isinstance(data,dict) or set(data)-set(LIMITS)-{'instruction_overrides'}:raise ValueError('Nieznane pole kontekstu.')
 for key,limit in LIMITS.items():
  value=data.get(key,'')
  if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 and c not in '\n\r\t' for c in value):raise ValueError('Nieprawidłowy kontekst lub przekroczony limit tekstu.')
 result={key:data.get(key,'').strip() for key in LIMITS}
 if 'instruction_overrides' in data:
  overrides=data['instruction_overrides']
  if not isinstance(overrides,dict) or len(overrides)>12:raise ValueError('Nieprawidłowy kontekst lub przekroczony limit tekstu.')
  clean={}
  for language,value in overrides.items():
   if not isinstance(language,str) or not re.fullmatch('[a-z]{2,3}',language) or value is not None and (not isinstance(value,str) or len(value)>16000 or any(ord(c)<32 and c not in '\n\r\t' for c in value)):raise ValueError('Nieprawidłowy kontekst lub przekroczony limit tekstu.')
   clean[language]=value.strip() if isinstance(value,str) else None
  if sum(len(value or '') for value in clean.values())>48000:raise ValueError('Nieprawidłowy kontekst lub przekroczony limit tekstu.')
  result['instruction_overrides']=clean
 return result


def load(root):
 path=Path(root)/'agent_context.json'
 value=validate(json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {})
 text=raw_instructions(root)
 if SHARED_BOUNDARY in text and not factory_text(text):value['shared']=text.split(SHARED_BOUNDARY,1)[0].strip()
 return value


DEVICE_FIELDS=('standalone','ha_room','ha_area_id','name','room','ip_address','cast_entity_id','music_assistant_entity_id','music_assistant_config_entry_id')
def device(root):
 path=Path(root)/'voice_device.json'
 value=json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
 return {key:value[key] for key in DEVICE_FIELDS if key in value}

def raw_instructions(root):
 path=Path(root)/'voice_agent/AGENTS.md'
 return path.read_text(encoding='utf-8-sig') if path.exists() else ''

def factory_template(language):
 from assistant_instruction_catalog import base
 return base(language)


def factory_text(text):
 from assistant_instruction_catalog import catalog
 import hashlib
 normalized=text.strip()
 known={mark for code in LANGUAGES for mark in catalog(code)['legacy_factory_sha256']}
 return bool(normalized) and (hashlib.sha256(normalized.encode()).hexdigest() in known or any(normalized==factory_template(code).strip() for code in LANGUAGES))

def instructions(root):
 from speech_languages import selected
 code=selected(root);overrides=load(root).get('instruction_overrides',{})
 text=raw_instructions(root);localized=factory_template(code)
 if code in overrides:
  if overrides[code] is not None:return overrides[code]
  from assistant_presentation import preferences
  return localized.replace('Spoofoogle',preferences(root)['assistant_name'],1)
 if factory_text(text) or not text.strip():
  from assistant_presentation import preferences
  return localized.replace('Spoofoogle',preferences(root)['assistant_name'],1)
 if SHARED_BOUNDARY in text:
  prefix,tail=text.split(SHARED_BOUNDARY,1)
  if any(tail.strip()==factory_template(code).split(SHARED_BOUNDARY,1)[-1].strip() for code in LANGUAGES):
   heading=localized.find('\n# ')
   return prefix.rstrip()+'\n\n'+(localized[heading+1:] if heading>=0 else localized)
 return text


def instruction_editor(root):
 from speech_languages import selected
 from assistant_instruction_catalog import catalog
 code=selected(root);overrides=load(root).get('instruction_overrides',{});factory=factory_template(code)
 if code in overrides:
  source='factory' if overrides[code] is None else 'custom';text=factory if overrides[code] is None else overrides[code]
 elif not raw_instructions(root).strip() or factory_text(raw_instructions(root)):
  source='factory';text=factory
 else:source='installation';text=instructions(root)
 return {'language':code,'factory_language':catalog(code)['language'],'source':source,'text':text,'factory_text':factory,'max_length':16000}


def effective(root,*,backend=None):
 from speech_languages import instruction,selected
 from assistant_presentation import instruction as presentation_instruction,preferences
 from ai_backend_settings import config
 from assistant_instruction_catalog import catalog
 backend=backend or config(root)['backend']
 policy=(catalog(selected(root))['api_policy']+'\n\n') if backend in ('openai','deepseek','claude') else ''
 facts=load(root)
 return {'configured_context':{key:facts[key] for key in LIMITS},'current_voice_device':device(root),
         'speech_language':selected(root),'assistant_preferences':preferences(root),'system_instructions':policy+instructions(root)+'\n\n'+instruction(root)+'\n\n'+presentation_instruction(root,selected(root))}


def save_shared(root,value):
 """Edit the actual shared instruction section, preserving technical references."""
 import os,uuid
 path=Path(root)/'voice_agent/AGENTS.md'
 text=raw_instructions(root)
 if SHARED_BOUNDARY not in text or factory_text(text):return
 target=path.resolve();tail=text.split(SHARED_BOUNDARY,1)[1]
 content=(value.strip()+'\n\n' if value.strip() else '')+SHARED_BOUNDARY+tail
 pending=target.with_name(target.name+'.pending-'+uuid.uuid4().hex)
 try:
  pending.write_text(content,encoding='utf-8');os.replace(pending,target)
 finally:pending.unlink(missing_ok=True)

def shared_source(root):
 return 'voice_agent/AGENTS.md' if SHARED_BOUNDARY in raw_instructions(root) and not factory_text(raw_instructions(root)) else 'agent_context.json'
