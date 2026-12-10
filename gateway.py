import hmac, signal, re, os, sys, json, secrets, tempfile, subprocess, threading, time, webbrowser, atexit, urllib.request, urllib.parse, urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent)); EXE=Path(sys.executable).parent if getattr(sys,'frozen',False) else ROOT
FF=EXE/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
if not FF.exists():
 import shutil
 FF=shutil.which('ffmpeg')
TOKEN=secrets.token_urlsafe(32); LOCK=threading.RLock(); SESSION=None; BASE=Path(tempfile.mkdtemp(prefix='triggs-media-')); PORT=8765
HOSTED=os.environ.get('TRIGGS_HOSTED')=='1'
ORIGIN=os.environ.get('TRIGGS_ORIGIN','http://127.0.0.1:8765')
HOST=urllib.parse.urlsplit(ORIGIN).netloc
PROVIDERS={x.strip().lower() for x in os.environ.get('TRIGGS_PROVIDER_HOSTS','').split(',') if x.strip()}
if HOSTED and (not ORIGIN.startswith('https://') or not HOST or not PROVIDERS):raise SystemExit('Hosted mode requires HTTPS origin and provider host allowlist')


# Probe actual encoder initialization, not just compiled-in encoder names.
ENCODER=None
PROBED=False
def hardware_encoder():
 global ENCODER, PROBED
 if PROBED:return ENCODER
 PROBED=True
 if not FF:return None
 for name in ('h264_nvenc','h264_qsv','h264_amf','h264_videotoolbox'):
  try:
   result=subprocess.run([str(FF),'-nostdin','-hide_banner','-loglevel','error','-f','lavfi','-i','color=size=320x240:rate=25','-frames:v','3','-pix_fmt','yuv420p','-c:v',name,'-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   if result.returncode==0:ENCODER=name;break
  except (OSError,subprocess.TimeoutExpired):pass
 return ENCODER

def stop():
 global SESSION
 with LOCK:
  if SESSION:
   p,d=SESSION; SESSION=None
   if p.poll() is None:
    p.terminate()
    try:p.wait(timeout=3)
    except subprocess.TimeoutExpired:p.kill();p.wait()
   import shutil
   shutil.rmtree(d,ignore_errors=True)
atexit.register(stop)

def diagnostic(d):
 try: raw=(d/'ffmpeg.log').read_bytes()[-16000:].decode('utf-8','replace').lower()
 except OSError:return 'No FFmpeg diagnostic available'
 for patterns,label in [(['401 unauthorized','403 forbidden','511'],'Provider rejected the media request'),(['404 not found','410 gone'],'Media not found'),(['timed out','timeout'],'Media connection timed out'),(['certificate','tls handshake'],'TLS connection failed'),(['unknown decoder','decoder not found'],'Decoder unavailable'),(['unknown encoder','encoder not found'],'Encoder unavailable'),(['cannot allocate memory','out of memory'],'Insufficient memory'),(['invalid data found'],'Invalid or unsupported input data'),(['error while opening encoder','error initializing output stream'],'Output encoder initialization failed'),(['connection refused','connection reset'],'Media connection failed'),(['could not resolve'],'DNS lookup failed')]:
  if any(x in raw for x in patterns):return label
 return 'FFmpeg exited before producing video; cause not classified'

def urlcheck(u):
 p=urllib.parse.urlsplit(u)
 if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:raise ValueError('Invalid stream URL')
 if HOSTED and p.hostname.lower() not in PROVIDERS:raise ValueError("Provider host not approved")
 return u
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def allowed(self):return self.headers.get('Host')==HOST
 def senddata(self,data,typ='application/json',code=200):
  self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
 def j(self,obj,code=200):self.senddata(json.dumps(obj).encode(),code=code)
 def do_GET(self):
  if not self.allowed():return self.j({},403)
  path=urllib.parse.urlsplit(self.path).path
  if path=='/':return self.senddata((ROOT/'ui/index.html').read_bytes().replace(b'__LOCAL_GATEWAY_TOKEN__',TOKEN.encode()),'text/html; charset=utf-8')
  if path=='/ffmpeg-worker.js':return self.senddata((ROOT/'ui/ffmpeg-worker.js').read_bytes(),'application/javascript')
  if path=='/gateway/status':
   with LOCK:
    if not SESSION:return self.j({'state':'idle','ffmpeg':bool(FF)})
    p,d=SESSION; ready=(d/'index.m3u8').exists();return self.j({'state':'failed' if p.poll() not in (None,0) else 'ready' if ready else 'failed' if p.poll() is not None else 'starting','ended':p.poll() is not None,'encoder':(d/'encoder').read_text() if (d/'encoder').exists() else 'unknown','mode':(d/'mode').read_text() if (d/'mode').exists() else 'transcode','ffmpeg':bool(FF),'detail':diagnostic(d) if p.poll() is not None else ''})
  if path.startswith('/media/'):
   with LOCK:
    if not SESSION:return self.j({},404)
    _,d=SESSION; parts=path.split('/')
    if len(parts)!=4 or parts[2]!=d.name or not __import__('re').fullmatch(r'index\.m3u8|seg\d+\.ts',parts[3]):return self.j({},404)
    try:data=(d/parts[3]).read_bytes()
    except OSError:return self.j({},404)
   return self.senddata(data,'application/vnd.apple.mpegurl' if path.endswith('.m3u8') else 'video/mp2t')
  return self.j({},404)
 def do_POST(self):
  if not self.allowed() or self.headers.get('Origin')!=ORIGIN or not hmac.compare_digest(self.headers.get('X-Gateway-Key',''),TOKEN):return self.j({},403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if n<0 or n>65536:raise ValueError()
   body=json.loads(self.rfile.read(n) or b'{}'); path=self.path
   if path=='/gateway/stop':stop();return self.j({'ok':True})
   if path=='/gateway/catalog':
    u=urlcheck(body['url']); req=urllib.request.Request(u,headers={'User-Agent':'TRIGGS-TV/1.0'})
    with urllib.request.urlopen(req,timeout=60) as r:data=r.read(128*1024*1024+1)
    if len(data)>128*1024*1024:return self.j({'error':'Catalog too large'},413)
    return self.senddata(data,'text/plain; charset=utf-8')
   if path=='/gateway/start':
    u=urlcheck(body['url'])
    if not FF:return self.j({'error':'FFmpeg missing'},503)
    with LOCK:
     stop();d=BASE/secrets.token_hex(16);d.mkdir();live=bool(body.get('live'))
     width=body.get('width',1280);width=width if width in (854,1280,1920) else 1280
     args=[str(FF),'-nostdin','-hide_banner','-loglevel','error','-rw_timeout','30000000','-user_agent','TRIGGS-TV/1.0','-protocol_whitelist','http,https,tcp,tls,crypto','-i',u,'-map','0:V:0','-map','0:a:0?','-vf',f'scale=trunc(min({width}\\,iw)/2)*2:-2','-c:v','libx264','-preset','veryfast' if live else 'ultrafast','-pix_fmt','yuv420p','-force_key_frames','expr:gte(t,n_forced*2)','-c:a','aac','-b:a','128k','-f','hls','-hls_time','2','-hls_list_size','8' if live else '0','-hls_flags','delete_segments+temp_file' if live else 'temp_file','-hls_segment_filename',str(d/'seg%06d.ts'),str(d/'index.m3u8')]
     # Pace input to avoid converting an entire movie ahead of playback.
     if not live:args[args.index('-i'):args.index('-i')]=['-re','-probesize','20000000','-analyzeduration','15000000','-reconnect','1','-reconnect_on_network_error','1','-reconnect_delay_max','5']
     # Explicit opt-in: copy H.264 video without scaling; audio remains AAC.
     mode='remux' if not live and body.get('mode')=='remux' else 'transcode'
     if mode=='remux':
      start=args.index('-vf'); end=args.index('-c:a')
      args[start:end]=['-c:v','copy','-bsf:v','h264_mp4toannexb']
     encoder='copy' if mode=='remux' else 'libx264'
     if not live and mode=='transcode' and body.get('hardware') is True:
      candidate=hardware_encoder()
      if candidate:
       encoder=candidate
       args[args.index('libx264')]=encoder
       idx=args.index('-preset');del args[idx:idx+2]
     (d/'encoder').write_text(encoder)
     (d/'mode').write_text(mode)
     with (d/'ffmpeg.log').open('wb') as log:
      p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
     globals()['SESSION']=(p,d)
    return self.j({'playlist':'/media/'+d.name+'/index.m3u8'})
   if path=='/gateway/shutdown':
    if HOSTED:return self.j({'error':'Disabled in hosted mode'},403)
    self.j({'ok':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
   return self.j({},404)
  except urllib.error.HTTPError as e:return self.j({'error':'Provider HTTP '+str(e.code)},502)
  except Exception:return self.j({'error':'Local gateway request failed'},400)
if __name__=='__main__':
 try:
  server=ThreadingHTTPServer(('0.0.0.0' if HOSTED else '127.0.0.1',PORT),Handler)
 except OSError:
  print('Port 8765 is busy. Close the previous gateway.');input('Press Enter to exit.');sys.exit(1)
 print('TRIGGS TV Media Gateway running. Keep this window open. Ctrl+C stops it.');None if os.environ.get('TRIGGS_HEADLESS')=='1' else webbrowser.open(f'http://127.0.0.1:{PORT}/')
 if HOSTED:signal.signal(signal.SIGTERM,lambda *_:threading.Thread(target=server.shutdown,daemon=True).start())
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:stop();server.server_close();import shutil;shutil.rmtree(BASE,ignore_errors=True)
