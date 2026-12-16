"""Create first-install preferences without importing models or overwriting data."""
import argparse,getpass,json,os,sys
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'app'))
from speech_languages import PROFILES,WHISPER_MODELS,installation_preferences,normalize_language


def choices(argv=None):
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--ai-backend',choices=('codex','claude','openai','deepseek'),default='codex')
 parser.add_argument('--speech-language',default='en')
 parser.add_argument('--whisper-language')
 parser.add_argument('--whisper-model',choices=WHISPER_MODELS,default='base')
 parser.add_argument('--piper-voice')
 parser.add_argument('--yes',action='store_true')
 parser.add_argument('--dry-run',action='store_true')
 argv=list(sys.argv[1:] if argv is None else argv)
 explicit={value.split('=',1)[0] for value in argv if value.startswith('--')}
 args=parser.parse_args(argv)
 if not args.yes and not args.dry_run:
  if '--speech-language' not in explicit:
   print('Speech languages: '+', '.join(code+' = '+p['name'] for code,p in PROFILES.items()))
   args.speech_language=input('Response language ['+args.speech_language+']: ').strip() or args.speech_language
  if '--whisper-model' not in explicit:
   args.whisper_model=input('Whisper model tiny/base/small/medium ['+args.whisper_model+']: ').strip() or args.whisper_model
  if '--whisper-language' not in explicit:
   args.whisper_language=input('Recognition language (or auto) ['+(args.whisper_language or args.speech_language)+']: ').strip() or args.whisper_language
 language=normalize_language(args.speech_language)
 preferences=installation_preferences(language,args.whisper_model,args.whisper_language,args.piper_voice)
 # Require a curated voice in the selected response language.
 catalog=json.loads((PROJECT/'app/piper_catalog.json').read_text(encoding='utf-8-sig'))
 if not any(v['id']==preferences['piper_voice'] and v['language']==language for v in catalog['voices']):parser.error('Choose a catalog voice matching --speech-language')
 if args.dry_run:
  print(json.dumps({'project':str(PROJECT),'preferences':preferences,'ai_backend':args.ai_backend,'writes':False},ensure_ascii=False));return
 if sys.version_info<(3,12):parser.error('Python 3.12+ is required')
 from panel_data import atomic_json
 from speech_preferences import validate
 settings=PROJECT/'app/speech_preferences.json'
 if settings.exists():
  preferences=json.loads(settings.read_text(encoding='utf-8-sig'));validate(preferences)
  print('Keeping existing speech settings. Change them in the dashboard.')
 else:atomic_json(settings,preferences)
 runtime=PROJECT/'runtime';runtime.mkdir(exist_ok=True,mode=0o700)
 auth=runtime/'panel_auth.json'
 if not auth.exists():
  password=os.environ.pop('SPOOFOOGLE_PANEL_PASSWORD','')
  if not password:
   if args.yes:parser.error('First unattended install requires SPOOFOOGLE_PANEL_PASSWORD (at least 12 characters). No default password is used.')
   password=getpass.getpass('New dashboard password (at least 12 characters): ')
   if password!=getpass.getpass('Repeat dashboard password: '):parser.error('Passwords do not match')
  if not 12<=len(password)<=1024:parser.error('Password must contain 12 to 1024 characters')
  from panel_server import password_record
  atomic_json(auth,password_record(password));auth.chmod(0o600)
 # Never create user credentials or home/device identities from examples.
 for name,value in [('assistant_backend.json',{'backend':args.ai_backend}),('timer_settings.json',{'enabled':True,'native_voice':True}),('privacy.json',{'save_transcripts':True,'save_recordings':False,'transcript_retention_minutes':360})]:
  target=PROJECT/'app'/name
  if not target.exists():atomic_json(target,value)
 print(json.dumps({'speech_language':preferences['speech_language'],'whisper_model':preferences['whisper_model'],'piper_voice':preferences['piper_voice'],'configured':True}))

if __name__=='__main__':choices()
