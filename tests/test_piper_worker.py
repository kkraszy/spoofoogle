import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock,patch
import wave
import threading
import piper_worker
import speech_worker

class PiperTests(unittest.TestCase):
    def test_streaming_generator_releases_voice_lock_when_consumer_closes_it(self):
        import numpy as np
        worker=piper_worker.PiperSpeechWorker.__new__(piper_worker.PiperSpeechWorker)
        worker.lock=threading.Lock();worker.closed=False;worker._ensure_voice=Mock()
        chunk=SimpleNamespace(audio_float_array=np.zeros(1600,dtype='float32'),sample_rate=16000)
        worker.voice=SimpleNamespace(synthesize=lambda *args,**kwargs:iter([chunk,chunk]))
        with patch.object(piper_worker,'load_speech_preferences',return_value={'piper_speed':1}),patch.dict(sys.modules,{'piper':SimpleNamespace(SynthesisConfig=Mock())}):
            iterator=worker.chunks('Test.');self.assertEqual(next(iterator)[1],16000)
            iterator.close()
        self.assertTrue(worker.lock.acquire(blocking=False));worker.lock.release()

    def test_voice_is_loaded_once_for_multiple_wavs_and_close_releases_it(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); model=root/'voice.onnx'; model.write_bytes(b'test')
            Path(str(model)+'.json').write_text('{}')
            def synthesize(text,output):
                output.setnchannels(1); output.setsampwidth(2); output.setframerate(22050)
                output.writeframes(b'\x00\x00'*100)
            voice=Mock(); voice.synthesize_wav.side_effect=synthesize
            factory=Mock(); factory.load.return_value=voice
            with patch.object(piper_worker,'ROOT',root),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=factory)}),patch.dict(
                    piper_worker.os.environ,{'MINI_PIPER_MODEL':str(model)}):
                worker=piper_worker.PiperSpeechWorker()
                text=root/'text.txt'; text.write_text('Synthetic test')
                for i in range(2):
                    output=root/f'{i}.wav'; worker.speak(text,output)
                    with wave.open(str(output)) as wav: self.assertEqual(wav.getframerate(),22050)
                factory.load.assert_called_once_with(str(model))
                self.assertEqual(voice.synthesize_wav.call_count,2)
                worker.close()
                with self.assertRaises(RuntimeError): worker.speak(text,root/'closed.wav')

    def test_missing_model_never_downloads_or_loads(self):
        factory=Mock()
        with tempfile.TemporaryDirectory() as d,patch.object(piper_worker,'ROOT',Path(d)),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=factory)}),patch.dict(
                piper_worker.os.environ,{'MINI_PIPER_MODEL':str(Path(d)/'missing.onnx')}):
            with self.assertRaises(RuntimeError): piper_worker.PiperSpeechWorker()
            factory.load.assert_not_called()

    def test_linux_selects_piper_without_powershell(self):
        factory=Mock()
        with patch.object(speech_worker,'os',SimpleNamespace(name='posix')),patch.dict(
                sys.modules,{'piper_worker':SimpleNamespace(PiperSpeechWorker=factory)}),patch.object(
                speech_worker.subprocess,'Popen',side_effect=AssertionError('No PowerShell')):
            worker=speech_worker.SpeechWorker()
        # Piper stays the local voice behind the optional Azure cloud voice.
        from cloud_tts import CloudSpeechWorker
        self.assertIsInstance(worker,CloudSpeechWorker);self.assertIs(worker.local,factory.return_value)

    def test_tuning_is_scoped_to_voice_session(self):
        ort=Mock();factory=Mock()
        with tempfile.TemporaryDirectory() as d:
            model=Path(d)/'voice.onnx';model.write_bytes(b'test')
            Path(str(model)+'.json').write_text('{}')
            with patch.object(piper_worker,'ROOT',Path(d)),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=factory),'onnxruntime':ort}),patch.dict(
                    piper_worker.os.environ,{'MINI_PIPER_MODEL':str(model),'MINI_PIPER_NO_SPIN':'1'}):
                worker=piper_worker.PiperSpeechWorker()
                opts=ort.SessionOptions.return_value
                self.assertEqual(opts.inter_op_num_threads,1)
                opts.add_session_config_entry.assert_any_call('session.intra_op.allow_spinning','0')
                opts.add_session_config_entry.assert_any_call('session.inter_op.allow_spinning','0')
                ort.InferenceSession.assert_called_once_with(str(model),sess_options=opts,providers=['CPUExecutionProvider'])
                self.assertIs(worker.voice.session,ort.InferenceSession.return_value)

    def test_voice_and_speed_can_change_without_restarting_worker(self):
        factory=Mock();config=Mock()
        def synth(text,output,**kwargs):
            output.setnchannels(1);output.setsampwidth(2);output.setframerate(22050);output.writeframes(b'\x00\x00'*100)
        voices=[Mock(),Mock()]
        for voice in voices:voice.synthesize_wav.side_effect=synth
        factory.load.side_effect=voices
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'app';root.mkdir();folder=Path(d)/'models/piper';folder.mkdir(parents=True)
            for name in ('pl_PL-gosia-medium','pl_PL-darkman-medium'):
                (folder/(name+'.onnx')).write_bytes(b'model');(folder/(name+'.onnx.json')).write_text('{}')
            (root/'text.txt').write_text('Synthetic test')
            settings={'piper_voice':'pl_PL-gosia-medium','piper_speed':1.0}
            with patch.object(piper_worker,'ROOT',root),patch.object(piper_worker,'load_speech_preferences',side_effect=lambda root:dict(settings)),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=factory,SynthesisConfig=config)}),patch.dict(piper_worker.os.environ,{'MINI_PIPER_NO_SPIN':'0'}):
                worker=piper_worker.PiperSpeechWorker();worker.speak(root/'text.txt',root/'one.wav')
                self.assertEqual(factory.load.call_count,1)
                settings.update(piper_voice='pl_PL-darkman-medium',piper_speed=1.15)
                worker.speak(root/'text.txt',root/'two.wav')
                self.assertEqual(factory.load.call_count,2)
                self.assertEqual(worker.voice_id,'pl_PL-darkman-medium')
                self.assertIs(worker.voice,voices[1]);config.assert_called_once_with(length_scale=1/1.15)

    def test_explicit_panel_voice_cannot_be_overridden_by_environment(self):
        factory=Mock()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'app';root.mkdir();models=Path(d)/'models/piper';models.mkdir(parents=True)
            model=models/'pl_PL-gosia-medium.onnx';model.write_bytes(b'model');Path(str(model)+'.json').write_text('{}')
            (root/'speech_preferences.json').write_text('{"piper_voice":"pl_PL-gosia-medium"}')
            with patch.object(piper_worker,'ROOT',root),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=factory)}),patch.dict(piper_worker.os.environ,{'MINI_PIPER_MODEL':str(Path(d)/'wrong.onnx')}):
                worker=piper_worker.PiperSpeechWorker()
            factory.load.assert_called_once_with(str(model))

if __name__=='__main__':unittest.main()
