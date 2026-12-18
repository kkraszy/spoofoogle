"""LAN-only authenticated Mini dashboard. No shell execution or arbitrary file API."""
import argparse,getpass,hashlib,hmac,http.cookies,ipaddress,json,mimetypes,secrets,signal,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from panel_data import ROOT,atomic_json,read_json

STATIC=ROOT/'panel'

def password_record(password):
    salt=secrets.token_hex(16)
    return {'salt':salt,'iterations':400000,'hash':hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),400000).hex()}

class PanelServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,root=ROOT,auth_file=None):
        self.root=Path(root)
        self.auth_file=Path(auth_file) if auth_file else self.root.parent/'runtime/panel_auth.json'
        self.sessions={};self.failures={};self.session_lock=threading.Lock()
        super().__init__(address,Handler)
    def server_close(self):
        from codex_auth import _managers,_managers_lock
        from ai_backend_settings import shared_root
        with _managers_lock:item=_managers.get(str(shared_root(self.root).resolve()))
        if item:item.close()
        super().server_close()
    def login(self,password,ip):
        now=time.monotonic()
        with self.session_lock:
            self.failures={k:[t for t in v if now-t<60] for k,v in self.failures.items() if v and now-v[-1]<60}
            if len(self.failures.get(ip,[]))>=5:raise ValueError('Za dużo prób. Odczekaj minutę.')
        record=read_json(self.auth_file,{})
        try:
            digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(record['salt']),int(record['iterations'])).hex()
            valid=hmac.compare_digest(digest,record['hash'])
        except (KeyError,ValueError,TypeError):valid=False
        with self.session_lock:
            if not valid:
                self.failures.setdefault(ip,[]).append(now)
                return None
            self.failures.pop(ip,None)
            self.sessions={k:v for k,v in self.sessions.items() if v>now}
            token=secrets.token_urlsafe(32);self.sessions[token]=now+28800
            return token

class Handler(BaseHTTPRequestHandler):
    server_version='SpoofooglePanel/0.6'
    def log_message(self,*args):pass
    def allowed(self):
        try:
            from network_environment import panel_access
            host=urlsplit('http://'+self.headers.get('Host','')).hostname
            return panel_access(self.client_address[0],host,self.server.root)
        except (ValueError,OSError):return False
    def cookie(self):
        try:
            cookies=http.cookies.SimpleCookie();cookies.load(self.headers.get('Cookie',''))
            return cookies['mini_session'].value if 'mini_session' in cookies else ''
        except http.cookies.CookieError:return ''
    def authenticated(self):
        with self.server.session_lock:return self.server.sessions.get(self.cookie(),0)>time.monotonic()
    def reply(self,status,data,content_type='application/json; charset=utf-8',cookie=None):
        payload=json.dumps(data,ensure_ascii=False).encode() if isinstance(data,(dict,list)) else data
        self.send_response(status);self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(payload)));self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers()
        try:self.wfile.write(payload)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if not self.allowed():return self.reply(403,{'error':'Dostęp tylko z sieci lokalnej.'})
        path=urlsplit(self.path).path
        if path=='/api/session':return self.reply(200,{'configured':self.server.auth_file.is_file(),'authenticated':self.authenticated()})
        if path=='/api/health':
            if not ipaddress.ip_address(self.client_address[0]).is_loopback:return self.reply(404,{'error':'Not found'})
            from release_updates import version
            return self.reply(200,{'version':version(self.server.root.parent),'ready':True})
        if path.startswith('/api/'):
            if not self.authenticated():return self.reply(401,{'error':'Zaloguj się.'})
            if path=='/api/state':
                try:
                    from speaker_panel import snapshot as speaker_snapshot
                    selection=parse_qs(urlsplit(self.path).query).get('speaker',['all'])[0]
                    return self.reply(200,speaker_snapshot(self.server.root,selection))
                except ValueError as error:return self.reply(400,{'error':str(error)})
                except Exception:return self.reply(500,{'error':'Nie udało się odczytać danych panelu.'})
            if path=='/api/codex/auth':
                from codex_auth import manager
                return self.reply(200,{'codex_auth':manager(self.server.root).status()})
            if path=='/api/codex/models':
                try:
                    from codex_model_catalog import available_models
                    return self.reply(200,available_models())
                except ValueError as error:return self.reply(400,{'error':str(error)})
            if path=='/api/ai/models':
                try:
                    from api_model_catalog import available_models
                    return self.reply(200,available_models(self.server.root))
                except ValueError as error:return self.reply(400,{'error':str(error)})
            if path=='/api/ai':
                from ai_backend_settings import public_state
                return self.reply(200,{'ai_backend':public_state(self.server.root)})
            if path=='/api/environment':
                from deployment_settings import state
                return self.reply(200,state(self.server.root))
            if path=='/api/environment/detect':
                try:
                    from network_environment import detect
                    return self.reply(200,{'configuration':detect()})
                except Exception:return self.reply(400,{'error':'Nie udało się jednoznacznie wykryć sieci. Uzupełnij parametry ręcznie.'})
            if path=='/api/speakers/room':
                try:
                    from speaker_rooms import read
                    selection=parse_qs(urlsplit(self.path).query).get('speaker_id',[''])[0]
                    return self.reply(200,read(selection,self.server.root))
                except ValueError as error:return self.reply(400,{'error':str(error)})
                except Exception:return self.reply(502,{'error':'Nie można odczytać pokoju z HA. Spróbuj ponownie.'})
            if path=='/api/speakers/setup/diagnostics':
                try:
                    from speaker_registry import canonical_id
                    from speaker_setup_diagnostics import report
                    selection=parse_qs(urlsplit(self.path).query).get('speaker_id',[''])[0]
                    return self.reply(200,report(self.server.root,canonical_id(selection,self.server.root)))
                except ValueError:return self.reply(400,{'error':'Nie można przygotować raportu dla tego głośnika. Odśwież listę.'})
                except Exception:return self.reply(500,{'error':'Nie udało się przygotować raportu diagnostycznego.'})
            if path=='/api/areas':
                try:
                    from speaker_setup import mcp_configured,ERRORS
                    if not mcp_configured(self.server.root):return self.reply(409,{'error':ERRORS['ha_mcp_missing'],'code':'ha_mcp_missing'})
                    from panel_areas import areas
                    return self.reply(200,{'areas':areas()})
                except Exception:return self.reply(502,{'error':'Nie można odczytać pomieszczeń HA. Sprawdź połączenie MCP.'})
            return self.reply(404,{'error':'Nieznany endpoint.'})
        files={'/':'index.html','/app.js':'app.js','/onboarding.js':'onboarding.js','/i18n.js':'i18n.js','/i18n_catalog.js':'i18n_catalog.js','/styles.css':'styles.css','/favicon.svg':'favicon.svg','/logo-mark.png':'logo-mark.png'}
        if path not in files:return self.reply(404,{'error':'Nie znaleziono.'})
        file=STATIC/files[path]
        try:return self.reply(200,file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        except OSError:return self.reply(404,{'error':'Brak plików panelu.'})
    def do_POST(self):
        if not self.allowed():return self.reply(403,{'error':'Dostęp tylko z sieci lokalnej.'})
        origin=self.headers.get('Origin')
        if self.headers.get('X-Mini-Panel')!='1' or (origin and origin!='http://'+self.headers.get('Host')):
            return self.reply(403,{'error':'Nieprawidłowe źródło żądania.'})
        path=urlsplit(self.path).path
        if path=='/api/setup/tls' and not self.authenticated():return self.reply(401,{'error':'Zaloguj się.'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=(96000 if path=='/api/setup/tls' else 262144 if path=='/api/settings' else 8192):return self.reply(413,{'error':'Żądanie jest zbyt duże.'})
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError('Nieprawidłowe dane.')
        except (ValueError,UnicodeError):return self.reply(400,{'error':'Nieprawidłowe dane JSON.'})
        path=urlsplit(self.path).path
        if path=='/api/login':
            password=data.get('password')
            if not isinstance(password,str) or len(password)>1024:return self.reply(400,{'error':'Nieprawidłowe hasło.'})
            try:token=self.server.login(password,self.client_address[0])
            except ValueError as error:return self.reply(429,{'error':str(error)})
            if token is None:return self.reply(401,{'error':'Nieprawidłowe hasło.'})
            return self.reply(200,{'ok':True},cookie=f'mini_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800')
        if not self.authenticated():return self.reply(401,{'error':'Zaloguj się.'})
        if path not in ('/api/login','/api/logout'):
            from release_updates import public_state as update_state
            if update_state(self.server.root.parent)['busy']:
                return self.reply(409,{'error':'Aktualizacja już trwa.','code':'update_busy'})
        if path in ('/api/updates/check','/api/updates/install'):
            from release_updates import check,request_update,UpdateError
            try:
                if path.endswith('/check'):
                    if type(data.get('prereleases',False)) is not bool:raise UpdateError('invalid_request')
                    result=check(self.server.root.parent,data.get('prereleases',False))
                else:
                    if not isinstance(data.get('version'),str):raise UpdateError('check_required')
                    result=request_update(self.server.root.parent,data['version'])
                return self.reply(200,{'updates':result})
            except UpdateError as error:return self.reply(409,{'error':error.code,'code':error.code})
            except Exception:return self.reply(500,{'error':'update_failed','code':'update_failed'})
        if path=='/api/logout':
            with self.server.session_lock:self.server.sessions.pop(self.cookie(),None)
            return self.reply(200,{'ok':True},cookie='mini_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
        if path=='/api/speakers/setup':
            try:
                from speaker_setup import api
                return self.reply(200,api(data,self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się uruchomić przygotowania.'})
        if path=='/api/setup/tls/prepare':
            try:
                from setup_tls import prepare_request,TLSSetupError
                return self.reply(200,prepare_request(data,self.server.root))
            except TLSSetupError as error:
                from speaker_setup import ERRORS
                return self.reply(400,{'error':ERRORS.get(error.code,'Nie udało się przygotować certyfikatów usług.'),'code':error.code})
            except Exception:return self.reply(500,{'error':'Nie udało się przygotować certyfikatów usług.'})
        if path=='/api/setup/tls':
            try:
                from setup_tls import import_bundle,TLSSetupError
                return self.reply(200,{'tls':import_bundle(data,self.server.root)})
            except TLSSetupError as error:return self.reply(400,{'error':{'stop_speakers_before_tls_change':'Wyłącz obsługę głośników przed zmianą wspólnego zestawu TLS.'}.get(error.code,'Zestaw TLS jest niepoprawny lub niekompletny.'),'code':error.code})
            except Exception:return self.reply(400,{'error':'Nie udało się zweryfikować zestawu TLS.'})
        if path=='/api/environment':
            try:
                from deployment_settings import save
                return self.reply(200,{'environment':save(data,self.server.root)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się potwierdzić zapisu środowiska.'})
        if path=='/api/codex/auth':
            try:
                from codex_auth import manager
                action=data.get('action')
                if action not in ('start','cancel','status') or set(data)!=({'action','job_id'} if action=='cancel' else {'action'}):raise ValueError('Nieprawidłowa operacja autoryzacji Codexa.')
                item=manager(self.server.root)
                value=item.start() if action=='start' else item.cancel(data['job_id']) if action=='cancel' else item.status(force=True)
                return self.reply(200,{'codex_auth':value})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się wykonać operacji logowania Codexa.'})
        if path=='/api/ai/key/delete':
            try:
                from ai_backend_settings import delete_key
                return self.reply(200,{'ai_backend':delete_key(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
        if path=='/api/ai/usage':
            try:
                if set(data)!={'provider'}:raise ValueError('Nieprawidłowe żądanie zużycia AI.')
                from ai_account_usage import snapshot
                return self.reply(200,snapshot(self.server.root,data['provider']))
            except ValueError as error:return self.reply(400,{'error':str(error)})
        if path=='/api/ai/models':
            try:
                if set(data)-{'api_key','provider'}:raise ValueError('Nieprawidłowe żądanie listy modeli.')
                from api_model_catalog import available_models
                return self.reply(200,available_models(self.server.root,key=data.get('api_key'),provider=data.get('provider')))
            except ValueError as error:return self.reply(400,{'error':str(error)})
        if path=='/api/stt':
            try:
                from cloud_stt import save
                return self.reply(200,{'ai_backend':save(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się potwierdzić ustawień rozpoznawania mowy.'})
        if path=='/api/tts':
            try:
                from cloud_tts import save
                return self.reply(200,{'ai_backend':save(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się potwierdzić ustawień głosu.'})
        if path in ('/api/ai','/api/ai/check'):
            try:
                from ai_backend_settings import save,check
                if path=='/api/ai/check' and data:raise ValueError('Test połączenia nie przyjmuje parametrów.')
                return self.reply(200,{'ai_backend':check(self.server.root) if path.endswith('/check') else save(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się potwierdzić ustawień AI. Sekrety nie są wyświetlane w logach.'})
        if path=='/api/speakers/remove':
            try:
                from speaker_retirement import remove
                return self.reply(200,remove(self.server.root,data))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie potwierdzono usunięcia profilu. Odśwież listę przed ponowieniem.'})
        if path in ('/api/onboarding','/api/local-rooms'):
            try:
                if path=='/api/onboarding':
                    from installation_wizard import command
                    return self.reply(200,{'onboarding':command(self.server.root,data)})
                from local_rooms import save
                return self.reply(200,{'local_rooms':save(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie potwierdzono operacji kreatora. Odśwież stan przed ponowieniem.'})
        if path in ('/api/mcp','/api/mcp/check'):
            try:
                from mcp_settings import save,check
                if path.endswith('/check'):
                    if data:raise ValueError('Test MCP nie przyjmuje parametrów.')
                    return self.reply(200,{'mcp':check(self.server.root)})
                return self.reply(200,{'ai_backend':save(self.server.root,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się zapisać ustawień MCP. Dotychczasowa konfiguracja została zachowana.'})
        if path=='/api/timers':
            try:
                from speaker_panel import timer_action
                return self.reply(200,timer_action(data,self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się zmienić timera.'})
        if path=='/api/settings':
            try:
                from speaker_settings import save
                selection=data.pop('speaker_id','primary')
                if selection!='all':
                    from speaker_registry import resolve
                    resolve(selection,self.server.root)
                return self.reply(200,{'settings':save(self.server.root,selection,data)})
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się zapisać ustawień.'})
        if path=='/api/whisper/download':
            try:
                if set(data)!={'model'}:raise ValueError('Nieprawidłowe żądanie pobrania.')
                from voice_catalog import start_whisper_download
                return self.reply(200,start_whisper_download(data['model'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się rozpocząć pobierania.'})
        if path=='/api/voices/download':
            try:
                if set(data)!={'voice_id'}:raise ValueError('Nieprawidłowe żądanie pobrania.')
                from voice_catalog import start_download
                return self.reply(200,start_download(data['voice_id'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się rozpocząć pobierania.'})
        if path=='/api/voices/preview':
            try:
                if set(data)-{'voice_id','speed'}:raise ValueError('Nieprawidłowe żądanie próbki.')
                from voice_catalog import preview
                return self.reply(200,preview(data.get('voice_id'),data.get('speed',1.0),self.server.root),'audio/wav')
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Nie udało się wygenerować próbki głosu.'})
        if path=='/api/areas/name':
            try:
                if set(data)!={'id','name','expected_name'}:raise ValueError('Nieprawidłowe żądanie nazwy pokoju.')
                from panel_areas import save_name
                return self.reply(200,save_name(data['id'],data['name'],data['expected_name'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie potwierdzono nazwy pokoju w HA. Odśwież listę przed ponowieniem.'})

        if path=='/api/areas':
            try:
                if set(data)!={'id','aliases','expected_aliases'}:raise ValueError('Nieprawidłowe żądanie aliasów.')
                from panel_areas import save_aliases
                return self.reply(200,save_aliases(data['id'],data['aliases'],self.server.root,expected=data['expected_aliases']))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie można potwierdzić zapisu w HA. Odśwież aliasy przed ponowieniem.'})
        if path=='/api/speakers/room':
            try:
                if set(data)!={'speaker_id','area_id','expected'}:raise ValueError('Nieprawidłowe żądanie pokoju.')
                from speaker_rooms import save
                return self.reply(200,save(data['speaker_id'],data['area_id'],data['expected'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie potwierdzono zapisu pokoju w HA. Otwórz ponownie wybór pokoju przed ponowieniem.'})
        if path=='/api/arbitration':
            try:
                if set(data)!={'mode','expected_mode'}:raise ValueError('Nieprawidłowe żądanie wyboru głośnika.')
                from arbitration_gate import save_mode
                return self.reply(200,save_mode(self.server.root,data['mode'],data['expected_mode']))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie potwierdzono zmiany trybu.'})

        if path=='/api/speakers/control':
            try:
                if set(data)!={'speaker_id','action'}:raise ValueError('Nieprawidłowe żądanie głośnika.')
                from speaker_registry import control
                return self.reply(200,control(data['speaker_id'],data['action'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie udało się wykonać akcji głośnika.'})
        if path=='/api/devices/onboarding':
            try:
                if set(data)!={'action','id'}:raise ValueError('Nieprawidłowe żądanie urządzenia.')
                from device_onboarding import preflight,request
                if data['action']=='check':return self.reply(200,preflight(data['id'],self.server.root))
                return self.reply(200,request(data['action'],data['id'],self.server.root))
            except ValueError as error:return self.reply(400,{'error':str(error)})
            except Exception:return self.reply(502,{'error':'Nie udało się potwierdzić połączenia z głośnikiem.'})
        if path=='/api/discover':
            try:
                from panel_discovery import scan
                count=scan(self.server.root)
                return self.reply(200,{'found':count})
            except ValueError as error:return self.reply(409,{'error':str(error)})
            except Exception:return self.reply(500,{'error':'Skanowanie nie powiodło się. Sprawdź dostępność mDNS w LAN.'})
        return self.reply(404,{'error':'Nieznany endpoint.'})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='0.0.0.0');parser.add_argument('--port',type=int,default=8088)
    parser.add_argument('--set-password',action='store_true')
    args=parser.parse_args();auth=ROOT.parent/'runtime/panel_auth.json'
    if args.set_password:
        password=getpass.getpass('Nowe hasło panelu (min. 8 znaków): ')
        confirm=getpass.getpass('Powtórz hasło: ')
        if password!=confirm or len(password)<8:raise SystemExit('Hasła muszą być zgodne i mieć co najmniej 8 znaków.')
        auth.parent.mkdir(parents=True,exist_ok=True);atomic_json(auth,password_record(password));auth.chmod(0o600)
        print('Hasło panelu zapisane.');return
    if not auth.is_file():raise SystemExit('Najpierw ustaw hasło: python app/panel_server.py --set-password')
    server=PanelServer((args.host,args.port))
    signal.signal(signal.SIGTERM,lambda *_:threading.Thread(target=server.shutdown,daemon=True).start())
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
