"""Persistent Paulina WAV synthesizer over private stdio; no playback/network."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import tempfile
from privacy import temp_root


class SpeechWorker:
    def __new__(cls):
        if os.name != 'nt':
            from piper_worker import PiperSpeechWorker
            from cloud_tts import CloudSpeechWorker
            return CloudSpeechWorker(PiperSpeechWorker())
        return super().__new__(cls)

    def warm(self):
        def prime():
            try:
                with tempfile.TemporaryDirectory(prefix='mini-paulina-warm-',dir=temp_root(Path(__file__).parent)) as directory:
                    root=Path(directory)
                    text=root/'text.txt'
                    text.write_text('Gotowe.',encoding='utf-8')
                    self.speak(text,root/'warm.wav')
            except Exception:
                pass
        threading.Thread(target=prime,name='paulina-prewarm',daemon=True).start()

    def __init__(self):
        self.responses=queue.Queue()
        self.lock=threading.Lock()
        self.ready=False
        self.process=subprocess.Popen(['powershell','-NoProfile','-NonInteractive','-File',
            str(Path(__file__).with_suffix('.ps1'))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        def read():
            try:
                for line in self.process.stdout:
                    try: self.responses.put(json.loads(line))
                    except ValueError: pass
            finally: self.responses.put({'closed':True})
        threading.Thread(target=read,name='paulina-worker-reader',daemon=True).start()

    def speak(self,text_file,output_path):
        with self.lock:
            if not self.ready:
                if not self.responses.get(timeout=15).get('ready'):
                    raise RuntimeError('Paulina worker not ready')
                self.ready=True
            request={'text_file':str(text_file),'output_path':str(output_path)}
            self.process.stdin.write(json.dumps(request).encode()+b'\n')
            self.process.stdin.flush()
            if not self.responses.get(timeout=30).get('ok'):
                raise RuntimeError('Paulina worker failed')

    def close(self):
        if self.process.poll() is not None: return
        self.process.stdin.close()
        try: self.process.wait(timeout=2)
        except subprocess.TimeoutExpired: self.process.kill()
