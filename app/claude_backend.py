"""Claude Code CLI voice backend: one prewarmed, single-turn process per question.

A fresh process per turn needs no session reset logic; the conversation history
travels in the prompt. Built-in file/shell tools are never enabled.
"""
import atexit,hashlib,json,logging,os,queue,shutil,subprocess,tempfile,threading,time
from pathlib import Path
from ai_backend_settings import CLAUDE_MODELS,claude_check_path,claude_fingerprint,claude_model,config,optional_mcp_connection
from privacy import metric,temp_root
from voice_agent_budget import attach_session,bounded_voice_answer

ROOT=Path(__file__).resolve().parent
SERVER='home-assistant'
TOOLS=('ha_search','ha_get_state','ha_call_service','ha_list_floors_areas','ha_get_skill_guide')
TURN_SECONDS=18
RENEW_SECONDS=1800

class ClaudeFailure(RuntimeError):
 def __init__(self,status=None):self.status_code=status;super().__init__('Claude Code turn failed')

def executable():
 configured=os.environ.get('MINI_CLAUDE_EXE')
 if configured and Path(configured).is_file():return configured
 for folder in ('.local/bin','bin','.npm-global/bin'):
  candidate=Path.home()/folder/'claude'
  if candidate.is_file():return str(candidate)
 found=shutil.which('claude')
 if found:return found
 raise ValueError('Nie znaleziono Claude Code na serwerze. Zainstaluj go i zaloguj się poleceniem claude auth login.')

def environment():
 """Use the CLI sign-in only: an inherited API key would silently bill the API."""
 keep=('CLAUDE_CODE_OAUTH_TOKEN','CLAUDE_CONFIG_DIR')
 result={key:value for key,value in os.environ.items() if key in keep or not key.startswith(('CLAUDE','ANTHROPIC_')) and key not in ('OPENAI_API_KEY','DEEPSEEK_API_KEY','CODEX_ACCESS_TOKEN')}
 result.update(CLAUDE_CODE_MAX_RETRIES='1',DISABLE_AUTOUPDATER='1')
 return result

_hidden={}
def hidden_tools(connection):
 """Other MCP tools are already denied; removing their schemas saves plan usage."""
 key=json.dumps(connection,sort_keys=True)
 if key not in _hidden:
  try:
   from ha_entity_catalog import Client
   client=Client(timeout=5);names=[];cursor=None
   for _ in range(10):
    page=client.rpc('tools/list',{'cursor':cursor} if cursor else {})
    names.extend(tool['name'] for tool in page.get('tools',[]));cursor=page.get('nextCursor')
    if not cursor:break
   _hidden.clear();_hidden[key]=sorted(set(names)-set(TOOLS))
  except Exception:
   logging.warning('[claude-agent] HA tool list unavailable');return []
 return _hidden[key]

def settings():
 from agent_context import effective
 from agent_preferences import load
 connection=optional_mcp_connection(ROOT)
 return {'model':claude_model(ROOT),'effort':load(ROOT)['reasoning_effort'],'connection':connection,
  'hidden':hidden_tools(connection) if connection else [],
  'instructions':effective(ROOT,backend='claude')['system_instructions']+'\n\nha_discover_tools is not available. Use only the tools provided to you.'}

def command(options,mcp_file):
 prefix='mcp__'+SERVER+'__';allowed=['WebSearch']+([prefix+name for name in TOOLS] if options['connection'] else [])
 return [executable(),'-p','--input-format','stream-json','--output-format','stream-json','--verbose',
  '--model',options['model'],'--effort',options['effort'],'--system-prompt',options['instructions'],
  '--tools','WebSearch','--allowedTools',','.join(allowed),
  *(['--disallowedTools',','.join(prefix+name for name in options['hidden'])] if options['hidden'] else []),
  '--permission-mode','dontAsk','--strict-mcp-config','--mcp-config',str(mcp_file),
  '--setting-sources','','--disable-slash-commands','--no-session-persistence','--no-chrome']

class Turn:
 def __init__(self,options):
  self.options=options;self.created=time.monotonic();self.messages=queue.Queue();self.tools=[];self.action_started=False
  servers={SERVER:{'type':'http','url':options['connection']['url'],'headers':options['connection']['headers']}} if options['connection'] else {}
  # A private directory: the MCP URL and token must not appear in process arguments.
  self.folder=tempfile.TemporaryDirectory(prefix='claude-',dir=temp_root(ROOT))
  try:
   path=Path(self.folder.name)/'mcp.json'
   with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as output:json.dump({'mcpServers':servers},output)
   self.process=subprocess.Popen(command(options,path),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=self.folder.name,env=environment())
  except Exception:self.folder.cleanup();raise
  threading.Thread(target=self._read,name='claude-reader',daemon=True).start()

 def _read(self):
  try:
   for line in self.process.stdout:
    try:self.messages.put(json.loads(line))
    except ValueError:continue
  except (OSError,ValueError):pass
  finally:self.messages.put(None)

 def usable(self,options):return self.process.poll() is None and self.options==options

 def ask(self,prompt):
  deadline=time.monotonic()+TURN_SECONDS;pending={}
  self.process.stdin.write(json.dumps({'type':'user','message':{'role':'user','content':prompt}},ensure_ascii=False).encode()+b'\n');self.process.stdin.flush()
  while True:
   try:event=self.messages.get(timeout=max(.01,deadline-time.monotonic()))
   except queue.Empty:raise TimeoutError('Claude voice turn exceeded deadline') from None
   if event is None:raise ClaudeFailure()
   if event.get('type') in ('assistant','user'):
    content=event.get('message',{}).get('content')
    for block in content if isinstance(content,list) else []:
     if block.get('type')=='tool_use':
      name=str(block.get('name','')).removeprefix('mcp__'+SERVER+'__')
      if name=='ha_call_service':self.action_started=True
      item={'type':'web_search' if name=='WebSearch' else 'mcp_tool_call','server':SERVER,'tool':name,'status':'started'}
      pending[block.get('id')]=item;self.tools.append(item)
     elif block.get('type')=='tool_result' and block.get('tool_use_id') in pending:
      pending[block['tool_use_id']]['status']='failed' if block.get('is_error') else 'completed'
   elif event.get('type')=='result':
    if event.get('is_error') or event.get('subtype')!='success':raise ClaudeFailure(event.get('api_error_status'))
    text=str(event.get('result') or '').strip()
    if not text or len(text)>12000:raise ClaudeFailure()
    self.usage=event.get('usage') or {}
    return text

 def close(self):
  if self.process.poll() is None:self.process.kill()
  try:self.process.wait(timeout=3)
  except subprocess.TimeoutExpired:logging.warning('[claude-agent] process did not stop')
  self.folder.cleanup()

_lock=threading.Lock();_spare=None;_timer=None;_closed=False

def _swap(turn):
 global _spare
 with _lock:previous,_spare=_spare,turn
 if previous is not None:previous.close()

def warm():
 """Prepare the next process in the background and renew it while idle."""
 global _closed
 _closed=False
 def start():
  global _timer
  try:
   if config(ROOT)['backend']!='claude':_swap(None);return
   _swap(Turn(settings()))
  except Exception as error:logging.warning('[claude-agent] prewarm failed type=%s',type(error).__name__)
  with _lock:
   if _timer is not None:_timer.cancel()
   _timer=None
   if not _closed:_timer=threading.Timer(RENEW_SECONDS,warm);_timer.daemon=True;_timer.start()
  if _closed:_swap(None)
 threading.Thread(target=start,name='claude-prewarm',daemon=True).start()

def take():
 global _spare
 options=settings()
 with _lock:turn,_spare=_spare,None
 if turn is not None:
  if turn.usable(options):return turn
  turn.close()
 return Turn(options)

def close():
 global _closed,_timer
 _closed=True
 with _lock:
  if _timer is not None:_timer.cancel();_timer=None
 _swap(None)
atexit.register(close)

@bounded_voice_answer(root=lambda:ROOT)
def answer(question,history=None):
 if not isinstance(question,str) or not question.strip():raise ValueError('Expected nonempty question')
 from openai_api_backend import prompt
 from api_provider_errors import classify,message
 from speech_languages import selected
 started=time.monotonic();turn=None;report={'success':False}
 _,messages,_=prompt(ROOT,question,history)
 text=json.dumps({'conversation_history':messages[:-1],**json.loads(messages[-1]['content'])},ensure_ascii=False)
 try:
  turn=take();attach_session(turn)
  result=turn.ask(text);report['success']=True
  return result
 except TimeoutError:raise
 except Exception as error:
  details=classify(error,'claude');report.update(details,action_unconfirmed=bool(turn and turn.action_started))
  if details['error_code']=='authentication':claude_check_path(ROOT).unlink(missing_ok=True)
  logging.warning('[claude-agent] request failed code=%s type=%s',details['error_code'],type(error).__name__)
  return message(error,'claude',selected(ROOT),report['action_unconfirmed'])
 finally:
  if turn is not None:
   usage=getattr(turn,'usage',{})
   report.update(tools=turn.tools,tool_calls=len(turn.tools),output_tokens=usage.get('output_tokens',0),cached_input_tokens=usage.get('cache_read_input_tokens',0),
    input_tokens=sum(usage.get(key) or 0 for key in ('input_tokens','cache_creation_input_tokens','cache_read_input_tokens')))
   turn.close()
  metric(ROOT,'codex',{**report,'backend':'claude','transport':'claude_code_cli','model':claude_model(ROOT),'elapsed_seconds':round(time.monotonic()-started,3)})
  if not _closed:warm()

def check_connection(root,model):
 """Confirm the CLI and its sign-in without spending plan usage."""
 if model not in CLAUDE_MODELS:raise ValueError('Wybierz model Claude z listy.')
 try:
  result=subprocess.run([executable(),'auth','status'],capture_output=True,timeout=20,env=environment())
  status=json.loads(result.stdout)
 except (OSError,subprocess.SubprocessError,UnicodeDecodeError,json.JSONDecodeError):raise ValueError('Claude Code nie uruchomił się poprawnie na serwerze. Sprawdź polecenie claude auth status.') from None
 if not isinstance(status,dict) or status.get('loggedIn') is not True:raise ValueError('Claude Code nie jest zalogowany. Na serwerze uruchom: claude auth login, na koncie użytkownika, który uruchamia Spoofoogle.')
 return {'ok':True,'checked_at':time.time(),'model':model,'provider':'claude','fingerprint':claude_fingerprint(model)}
