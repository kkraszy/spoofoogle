"""Allowlisted local dashboard data. No raw logs, credentials or model replies."""
import datetime,json,math,os,re,shutil,subprocess,threading,time,tomllib
from pathlib import Path
from agent_preferences import load as preferences
from speech_preferences import load as speech_preferences
ROOT=Path(__file__).resolve().parent
_LOCK=threading.RLock()

def read_json(path,default):
    try:return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return default

def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    pending=path.with_suffix('.pending')
    try:
        pending.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        os.replace(pending,path)
    finally:
        if pending.exists():pending.unlink()

def tail_lines(path,limit=200,byte_limit=262144):
    try:
        with Path(path).open('rb') as f:
            f.seek(0,2);size=f.tell();start=max(0,size-byte_limit);f.seek(start)
            raw=f.read(byte_limit)
        if start:raw=raw.partition(b'\n')[2]
        return raw.decode('utf-8',errors='replace').splitlines()[-limit:]
    except OSError:return []

def rows(path):
    result=[]
    for line in tail_lines(path):
        try:
            row=json.loads(line)
            if isinstance(row,dict):result.append(row)
        except ValueError:pass
    return result

def services():
    names=('mini-voice.service','mini-network.service','mini-panel.service','mini-device-manager.service')
    result={name:{'id':name,'state':'unknown','memory_bytes':None} for name in names}
    if os.name=='nt':return result
    try:
        p=subprocess.run(['systemctl','show',*names,'--property=Id,ActiveState,SubState,MainPID,MemoryCurrent,NRestarts'],
            capture_output=True,text=True,timeout=3,check=True)
        for block in p.stdout.split('\n\n'):
            data=dict(line.split('=',1) for line in block.splitlines() if '=' in line)
            name=data.get('Id')
            if name not in result:continue
            memory=data.get('MemoryCurrent','')
            result[name]={'id':name,'state':data.get('ActiveState','unknown'),
                'detail':data.get('SubState'),'memory_bytes':int(memory) if memory.isdigit() else None,
                'restarts':int(data.get('NRestarts','0'))}
    except (OSError,ValueError,subprocess.SubprocessError):pass
    return result

def capture_times(root):
    result=[]
    pattern=re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}).*\[s3-timing\] capture stream=(\d+) elapsed_seconds=([\d.]+)')
    for line in tail_lines(root.parent/'logs/assistant.log',2000):
        match=pattern.search(line)
        if match:
            try:result.append((datetime.datetime.strptime(match[1],'%Y-%m-%d %H:%M:%S,%f').timestamp(),int(match[2]),float(match[3])))
            except ValueError:pass
    return result

def diagnostic_transcripts(root):
    from privacy import settings,TRANSCRIPT_ENTRIES,TRANSCRIPT_BYTES
    policy=settings(root);now=time.time()
    if not policy['save_transcripts'] or (policy['transcript_until']!=0 and now>=policy['transcript_until']):return []
    return [{k:row.get(k) for k in ('recorded_utc_seconds','transcript','route','error_code')}
        for row in transcript_rows(Path(root).parent/'logs/transcript_diagnostics.jsonl',TRANSCRIPT_ENTRIES,TRANSCRIPT_BYTES)
        if isinstance(row.get('transcript'),str) and isinstance(row.get('recorded_utc_seconds'),(int,float))
        and 0<=now-row['recorded_utc_seconds']<policy['transcript_retention_minutes']*60]


def transcript_rows(path,limit,byte_limit):
    result=[]
    for line in tail_lines(path,limit=limit,byte_limit=byte_limit):
        try:
            row=json.loads(line)
            if isinstance(row,dict):result.append(row)
        except ValueError:pass
    return result

def transcription_status(row,transcript,event,policy,now):
    if transcript:return 'available'
    if event in ('speaker_suppressed','silence','empty_recognition'):return 'not_expected'
    saved=row.get('transcript_saved_at');expires=row.get('transcript_expires_at')
    if isinstance(saved,(int,float)):
        if now>=saved+policy['transcript_retention_minutes']*60 or isinstance(expires,(int,float)) and now>=expires:return 'expired'
        return 'removed'
    if not policy['save_transcripts'] or policy['transcript_until'] and now>=policy['transcript_until']:return 'disabled'
    if now-row.get('recorded_utc_seconds',now)>=policy['transcript_retention_minutes']*60:return 'retention_elapsed'
    return 'unavailable'


def turns(root=ROOT,include_devices=True,limit=30):
    root=Path(root);logs=root.parent/'logs';native=rows(logs/'native_turns.jsonl');local=rows(logs/'local_ha_turns.jsonl')
    from privacy import settings as privacy_settings
    policy=privacy_settings(root);now=time.time()
    captures=capture_times(root);result=[];transcripts=diagnostic_transcripts(root);ai_rows=rows(logs/'codex_turns.jsonl')
    for row in native:
        ending=row.get('quiet_end_reason')=='conversation end command'
        begin=row.get('started',0);end=row.get('recorded_utc_seconds',begin)
        matches=[x for x in local if begin<=x.get('recorded_utc_seconds',0)<=end]
        ha=matches[-1] if matches else {}
        text_matches=[t for t in transcripts if begin<=t['recorded_utc_seconds']<=end]
        transcript=text_matches[-1] if text_matches else None
        ai_matches=[item for item in ai_rows if begin<=item.get('recorded_utc_seconds',0)<=end]
        ai=ai_matches[-1] if ai_matches else {}
        timing=row.get('times_seconds',{})
        route='end' if ending else 'local' if ha.get('route') in ('handled','handled_error') else ('ai' if ha.get('route')=='fallback' or ai else 'unknown')
        event='voice_cancelled' if row.get('delivery')=='cancelled' else 'speaker_suppressed' if row.get('quiet_end_reason')=='speaker arbitration lost' else 'speaker_echo' if row.get('quiet_end_reason')=='assistant playback echo' else 'conversation_end' if ending else 'stt_rejected' if row.get('stt_rejected') or transcript and transcript.get('route')=='stt_rejected' else 'stt_uncertain' if row.get('stt_uncertain') else 'silence' if row.get('quiet_end_reason')=='no speech' else 'empty_recognition' if row.get('quiet_end_reason')=='no recognized speech' else 'question'
        if event in ('voice_cancelled','speaker_suppressed','speaker_echo','stt_rejected','stt_uncertain','silence','empty_recognition'):route='local_event'
        # Per-turn metric survives log rotation and is isolated by speaker process.
        capture=row.get('capture_seconds')
        capture_source='metric'
        if type(capture) not in (int,float) or not math.isfinite(capture) or capture<0:
            legacy=[duration for stamp,stream,duration in captures
                if stream==row.get('stream') and abs(stamp-begin)<2]
            # A stream number is reused across connections; ambiguous matches are unknown.
            capture=legacy[0] if len(legacy)==1 else None
            capture_source='legacy_log' if capture is not None else None
        elapsed=row.get('elapsed_seconds')
        result.append({'timestamp':end,'stream':row.get('stream'),'delivery':row.get('delivery'),
            'route':route,'event':event,'ai_backend':ai.get('backend'),'ai_model':ai.get('model'),'ai_error':ai.get('success') is False and event!='voice_cancelled','ai_error_code':ai.get('error_code') if event!='voice_cancelled' else None,'ai_http_status':ai.get('http_status'),'ai_action_unconfirmed':ai.get('action_unconfirmed') is True,'transcript_status':transcription_status(row,transcript,event,policy,now),'arbitration_winner':row.get('arbitration_winner'),'quiet_end_reason':row.get('quiet_end_reason'),
            **({'transcript':transcript['transcript'][:2000]} if transcript else {}),'ha_error':ha.get('error_code') if event!='voice_cancelled' and ha.get('route')!='fallback' else None,
            'ha_fallback_reason':ha.get('error_code') if ha.get('route')=='fallback' else None,'error_type':row.get('error_type'),
            'capture':capture,'capture_source':capture_source,'stt':round(timing.get('whisper',0)+timing.get('whisper_retry',0),3),'stt_retry':timing.get('whisper_retry',0),'stt_retry_used':bool(row.get('stt_retry_used')),
            'transcription_attempts':[{'text':t['transcript'][:2000],'pass':1 if t.get('route')=='stt_first' else 2,'accepted':t.get('route')!='stt_retry_rejected'} for t in text_matches if t.get('route') in ('stt_first','stt_retry','stt_retry_rejected')],
            'dispatch':timing.get('answer_dispatch',0),
            'tts':timing.get('tts',timing.get('sapi',0)),
            'submission':timing.get('native_encoding_submission',0),'processing':elapsed,
            'total':round(capture+elapsed,3) if capture is not None and isinstance(elapsed,(int,float)) else None,
            'tts_voice':row.get('tts_voice'),'continuation':bool(row.get('continuation'))})
    for item in result:
        item['speaker_id']='primary' if include_devices else root.parent.name
        item['device_name']=read_json(root/'voice_device.json',{}).get('name','Mini')
    if include_devices:
        base=root.parent/'runtime/device_agents'
        for directory in sorted(base.glob('*/app'))[:64]:
            if not re.fullmatch('[a-f0-9]{16}',directory.parent.name) or directory.is_symlink():continue
            if not directory.resolve().is_relative_to(base.resolve()):continue
            name=read_json(directory/'voice_device.json',{}).get('name','Nest Mini')
            device_rows=turns(directory,include_devices=False)
            for row in device_rows:row['device_name']=str(name)[:100]
            result.extend(device_rows)
    return sorted(result,key=lambda row:row['timestamp'])[-limit:]

def get_settings(root=ROOT):
    from privacy import settings as privacy_settings
    root=Path(root);device=read_json(root/'voice_device.json',{});ha=read_json(root/'ha_local_assist.json',{})
    policy=read_json(root/'privacy.json',{});now=time.time()
    agent=preferences(root)
    from agent_preferences import selected_model
    model=selected_model(root) or 'Domyślny model Codexa'
    backend=read_json(root/'assistant_backend.json',{}).get('backend','unknown')
    if backend in ('openai','deepseek'):
        from ai_backend_settings import config as api_config
        model=api_config(root)['model']
    if backend=='claude':
        from ai_backend_settings import claude_model
        model=claude_model(root)
    return {'device':{'name':device.get('name','Google Home Mini'),'room':device.get('room',''),
            'ip':device.get('ip_address','')},'agent':agent,'model':model,'backend':backend,
        'local_first':ha.get('enabled') is True,
        'diagnostics_enabled':policy.get('save_transcripts') is True and (policy.get('transcript_until',0)==0 or policy.get('transcript_until',0)>now),
        'diagnostics_until':policy.get('transcript_until',0),
        'transcript_retention_minutes':privacy_settings(root)['transcript_retention_minutes'],
        'music_languages':__import__('music_intents').supported_languages(),'recordings_enabled':policy.get('save_recordings') is True,'speech':speech_preferences(root)}

def save_settings(data,root=ROOT):
    """Compatibility entry point; all writers use the same validated contract."""
    from speaker_settings import save
    return save(root,'primary',data)


def devices(root=ROOT):
    from speaker_registry import speakers
    from device_onboarding import manager_ready
    return {'devices':speakers(root),'last_scan':read_json(Path(root)/'panel_devices.json',{}).get('scanned_at'),
            'device_manager_ready':manager_ready(root)}


def snapshot(root=ROOT):
    from speaker_panel import snapshot as selected_snapshot
    return selected_snapshot(root,'all')
