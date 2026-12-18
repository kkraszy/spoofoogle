import tempfile,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch,Mock
import speech_pipeline

class UnresolvedActionTests(unittest.TestCase):
    def test_short_unresolved_control_is_clarified_without_ai_or_replay(self):
        with tempfile.TemporaryDirectory() as directory,ExitStack() as stack:
            root=Path(directory);stack.enter_context(patch.object(speech_pipeline,'ROOT',root))
            stack.enter_context(patch('local_music.handle',return_value=None))
            stack.enter_context(patch('mini_timers.handle',return_value=None))
            def no_match(*args,**kwargs):kwargs['outcome']['route']='fallback';return None
            native=stack.enter_context(patch('ha_local_assist.handle',side_effect=no_match))
            ai=stack.enter_context(patch.object(speech_pipeline,'_deepseek_answer',return_value='wrong'))
            retry=Mock(return_value='Wyłącz stajmy.')
            response=speech_pipeline.answer('Wyłącz stajmy.',retry_transcription=retry)
            self.assertIn('Nie rozpoznałam',response);ai.assert_not_called();retry.assert_called_once()
            self.assertEqual(native.call_count,1)

    def test_short_unresolved_control_goes_to_claude_backend(self):
        with tempfile.TemporaryDirectory() as directory,ExitStack() as stack:
            root=Path(directory);stack.enter_context(patch.object(speech_pipeline,'ROOT',root))
            (root/'assistant_backend.json').write_text('{"backend":"claude"}',encoding='utf-8')
            stack.enter_context(patch('local_music.handle',return_value=None))
            stack.enter_context(patch('mini_timers.handle',return_value=None))
            def no_match(*args,**kwargs):kwargs['outcome']['route']='fallback';return None
            stack.enter_context(patch('ha_local_assist.handle',side_effect=no_match))
            claude=stack.enter_context(patch('claude_backend.answer',return_value='Otwieram.'))
            response=speech_pipeline.answer('Otwórz logetę w biurze.')
            self.assertEqual(response,'Otwieram.');claude.assert_called_once()

    def test_complex_actions_and_general_questions_keep_existing_backend_route(self):
        for text in ('włącz światło i zamknij rolety','ile to dwa plus dwa','jaka jest temperatura w łazience'):
            self.assertFalse(speech_pipeline.short_unresolved_action(text))
        self.assertTrue(speech_pipeline.short_unresolved_action('Proszę wyłącz światło.'))
