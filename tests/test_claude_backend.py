"""Claude Code adapter against a synthetic CLI; no account, network or HA."""
import json,os,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
import ai_backend_settings as settings
import claude_backend as claude

CLI='''#!%s
import json,os,sys,time
if sys.argv[1:3]==['auth','status']:
 print(json.dumps({'loggedIn':os.environ.get('CLAUDE_CODE_OAUTH_TOKEN')=='good'}));sys.exit()
args=sys.argv;mcp=args[args.index('--mcp-config')+1]
json.dump({'args':args,'mcp':json.load(open(mcp)),'mode':os.stat(mcp).st_mode&0o777,'env':sorted(os.environ)},open(os.environ['FAKE_LOG'],'w'))
line=sys.stdin.readline()
if not line:sys.exit()
text=json.loads(line)['message']['content']
def say(value):print(json.dumps(value),flush=True)
def tool(name,error=False):
 say({'type':'assistant','message':{'content':[{'type':'tool_use','id':'t','name':name,'input':{'private':1}}]}})
 say({'type':'user','message':{'content':[{'type':'tool_result','tool_use_id':'t','is_error':error}]}})
if 'SLOW' in text:time.sleep(30)
if 'ACTION' in text:tool('mcp__home-assistant__ha_call_service')
if 'CRASH' in text:sys.exit(1)
if 'DENIED' in text:say({'type':'result','subtype':'success','is_error':True,'api_error_status':401,'result':'secret detail'})
else:say({'type':'result','subtype':'success','is_error':False,'result':'Gotowe.','usage':{'input_tokens':2,'cache_read_input_tokens':5,'output_tokens':3}})
'''
CONNECTION={'url':'http://127.0.0.1:1/private_x','headers':{'Authorization':'Bearer synthetic-token'}}

class ClaudeTests(unittest.TestCase):
 def setUp(self):
  self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
  base=Path(self.folder.name);self.root=base/'app';self.root.mkdir();self.log=base/'log.json'
  cli=base/'claude';cli.write_text(CLI%sys.executable);cli.chmod(0o700)
  self.metrics=[]
  for item in (patch.dict(os.environ,{'MINI_CLAUDE_EXE':str(cli),'FAKE_LOG':str(self.log),'CLAUDE_CODE_OAUTH_TOKEN':'good','ANTHROPIC_API_KEY':'must-not-leak','CLAUDECODE':'1'}),
    patch.object(claude,'ROOT',self.root),patch.object(claude,'temp_root',lambda root:base),
    patch.object(claude,'settings',lambda:dict(self.options)),patch.object(claude,'warm'),
    patch.object(claude,'metric',lambda root,kind,value:self.metrics.append(value)),
    patch('openai_api_backend.prompt',lambda root,question,history:('',[{'role':'user','content':json.dumps({'current_user_request':question})}],{}))):
   item.start();self.addCleanup(item.stop)
  self.options={'model':'haiku','effort':'low','connection':CONNECTION,'hidden':['ha_remove_device'],'instructions':'Be brief.'}
  self.addCleanup(claude.close)

 def test_turn_is_restricted_and_keeps_credentials_out_of_arguments(self):
  self.assertEqual(claude.answer('ACTION'),'Gotowe.')
  seen=json.loads(self.log.read_text());args=seen['args']
  self.assertEqual(args[args.index('--tools')+1],'WebSearch')
  self.assertEqual(args[args.index('--permission-mode')+1],'dontAsk')
  self.assertNotIn('ha_remove_device',args[args.index('--allowedTools')+1])
  self.assertEqual(args[args.index('--disallowedTools')+1],'mcp__home-assistant__ha_remove_device')
  self.assertNotIn('synthetic-token',' '.join(args));self.assertNotIn('private_x',' '.join(args))
  self.assertEqual(seen['mcp']['mcpServers']['home-assistant']['headers'],CONNECTION['headers']);self.assertEqual(seen['mode'],0o600)
  self.assertNotIn('ANTHROPIC_API_KEY',seen['env']);self.assertNotIn('CLAUDECODE',seen['env'])
  report=self.metrics[-1];self.assertTrue(report['success']);self.assertEqual(report['input_tokens'],7)
  self.assertEqual(report['tools'],[{'type':'mcp_tool_call','server':'home-assistant','tool':'ha_call_service','status':'completed'}])
  self.assertEqual(list(Path(self.folder.name).glob('claude-*')),[],'the MCP secret file is removed')

 def test_failures_are_localized_and_never_retried(self):
  check=settings.claude_check_path(self.root);check.parent.mkdir(exist_ok=True);check.write_text('{}')
  text=claude.answer('DENIED');self.assertIn('Claude',text);self.assertNotIn('secret detail',text)
  self.assertEqual(self.metrics[-1]['error_code'],'authentication');self.assertFalse(check.exists(),'the panel stops reporting a working sign-in')
  claude.answer('ACTION then CRASH');self.assertTrue(self.metrics[-1]['action_unconfirmed'])

 def test_prewarmed_process_is_used_only_for_unchanged_settings(self):
  ready=claude.Turn(dict(self.options));claude._swap(ready);self.assertIs(claude.take(),ready);ready.close()
  stale=claude.Turn(dict(self.options));claude._swap(stale);self.options['model']='sonnet'
  fresh=claude.take();self.assertIsNot(fresh,stale);self.assertIsNotNone(stale.process.poll());fresh.close()

 def test_cancelled_question_stops_the_process(self):
  from voice_agent_budget import VoiceTurnCancelled,cancellation_scope
  stop=threading.Event();threading.Timer(.5,stop.set).start();started=time.monotonic()
  with cancellation_scope(stop.is_set),self.assertRaises(VoiceTurnCancelled):claude.answer('SLOW')
  self.assertLess(time.monotonic()-started,5)

 def test_saving_requires_sign_in_and_preserves_other_settings(self):
  path=self.root/'assistant_backend.json';path.write_text(json.dumps({'backend':'codex','codex':{'model':'kept'}}))
  revision=settings.public_state(self.root)['revision']
  with patch.dict(os.environ,{'CLAUDE_CODE_OAUTH_TOKEN':'bad'}),self.assertRaisesRegex(ValueError,'auth login'):settings.save(self.root,{'backend':'claude','expected_revision':revision})
  self.assertEqual(json.loads(path.read_text())['backend'],'codex')
  for bad in ({'claude_model':'--dangerously-skip-permissions'},{'api_key':'x'}):
   with self.assertRaises(ValueError):settings.save(self.root,{'backend':'claude','expected_revision':revision,**bad})
  state=settings.save(self.root,{'backend':'claude','claude_model':'sonnet','expected_revision':revision})
  self.assertTrue(state['connection_check']['ok']);self.assertEqual(state['claude']['model'],'sonnet')
  self.assertEqual(json.loads(path.read_text())['codex'],{'model':'kept'})
  from installation_wizard import ai_ready
  self.assertTrue(ai_ready(self.root,state))

if __name__=='__main__':unittest.main()
