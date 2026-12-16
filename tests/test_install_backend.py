import contextlib,importlib.util,io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

class FirstInstallBackendTests(unittest.TestCase):
 def module(self,root):
  source=Path(__file__).resolve().parents[1]
  spec=importlib.util.spec_from_file_location('configure_backend_test',source/'linux/configure_install.py')
  module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.PROJECT=root
  return module
 def invoke(self,module,args):
  output=io.StringIO()
  with patch.dict(os.environ,{'SPOOFOOGLE_PANEL_PASSWORD':'synthetic-dashboard-password'}),contextlib.redirect_stdout(output):module.choices(args)
  return json.loads(output.getvalue().splitlines()[-1])
 def prepare(self,folder):
  root=Path(folder);(root/'app').mkdir()
  source=Path(__file__).resolve().parents[1]/'app/piper_catalog.json'
  (root/'app/piper_catalog.json').write_bytes(source.read_bytes())
  return root
 def test_fresh_install_defaults_to_codex(self):
  with tempfile.TemporaryDirectory() as d:
   root=self.prepare(d);module=self.module(root)
   self.invoke(module,['--yes'])
   self.assertEqual(json.loads((root/'app/assistant_backend.json').read_text()),{'backend':'codex'})
 def test_new_install_enables_panel_transcripts_with_six_hour_retention_but_no_recordings(self):
  from privacy import settings
  with tempfile.TemporaryDirectory() as d:
   root=self.prepare(d);module=self.module(root);self.invoke(module,['--yes'])
   actual=settings(root/'app')
   self.assertTrue(actual['save_transcripts']);self.assertFalse(actual['save_recordings'])
   self.assertEqual(actual['transcript_retention_minutes'],360)
 def test_reinstall_preserves_explicitly_disabled_transcripts_and_retention(self):
  with tempfile.TemporaryDirectory() as d:
   root=self.prepare(d);module=self.module(root);self.invoke(module,['--yes'])
   path=root/'app/privacy.json';configured={'save_transcripts':False,'save_recordings':False,'transcript_retention_minutes':60}
   path.write_text(json.dumps(configured));self.invoke(module,['--yes'])
   self.assertEqual(json.loads(path.read_text()),configured)
 def test_api_requires_explicit_selection_and_is_preserved_on_rerun(self):
  for backend in ('openai','deepseek'):
   with self.subTest(backend=backend),tempfile.TemporaryDirectory() as d:
    root=self.prepare(d);module=self.module(root)
    self.invoke(module,['--yes','--ai-backend',backend])
    auth=(root/'runtime/panel_auth.json').read_bytes()
    self.invoke(module,['--yes'])
    self.assertEqual(json.loads((root/'app/assistant_backend.json').read_text())['backend'],backend)
    self.assertEqual((root/'runtime/panel_auth.json').read_bytes(),auth)
 def test_existing_codex_is_not_changed_by_install_options(self):
  with tempfile.TemporaryDirectory() as d:
   root=self.prepare(d);module=self.module(root)
   self.invoke(module,['--yes'])
   self.invoke(module,['--yes','--ai-backend','openai'])
   self.assertEqual(json.loads((root/'app/assistant_backend.json').read_text())['backend'],'codex')
 def test_fresh_language_profiles_do_not_inherit_legacy_room_aliases(self):
  from speech_preferences import load
  from speech_languages import PROFILES
  from speaker_settings import initialize
  for language in ('en','de','pl'):
   with self.subTest(language=language),tempfile.TemporaryDirectory() as d:
    root=self.prepare(d);module=self.module(root)
    self.invoke(module,['--yes','--speech-language',language]);initialize(root/'app')
    actual=load(root/'app')
    self.assertEqual(actual['room_aliases'],{})
    self.assertEqual(actual['whisper_prompt'],PROFILES[language]['prompt'])
 def test_dry_run_reports_backend_without_creating_configuration(self):
  with tempfile.TemporaryDirectory() as d:
   root=self.prepare(d);module=self.module(root)
   for option,expected in [([], 'codex'),(['--ai-backend','openai'],'openai'),(['--ai-backend','deepseek'],'deepseek'),(['--ai-backend','claude'],'claude')]:
    report=self.invoke(module,['--dry-run',*option]);self.assertEqual(report['ai_backend'],expected);self.assertFalse(report['writes'])
   self.assertFalse((root/'runtime').exists());self.assertFalse((root/'app/assistant_backend.json').exists())
