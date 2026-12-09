import http.server, json, os, pathlib, secrets, shutil, subprocess, tempfile, threading, time, urllib.parse, urllib.request
ROOT=pathlib.Path(__file__).resolve().parent
WORK=pathlib.Path(tempfile.mkdtemp(prefix='triggs-'))
TOKEN=secrets.token_urlsafe(32); jobs={}; lock=threading.Lock(); PORT=8765
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def send(self,data,kind='application/json',code=200):
  self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)
 def obj(self,x,code=200): self.send(json.dumps(x).encode(),code=code)
 def do_GET(self):
  p=urllib.parse.urlsplit(self.path).path
  if p=='/': self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8'); return
  if p=='/health': self.obj({'ready':bool(shutil.which('ffmpeg')),'token':TOKEN}); return
  parts=p.split('/')
  if len(parts)==4 and parts[1]=='media' and parts[2] in jobs and (parts[3]=='index.m3u8' or (parts[3].startswith('seg') and parts[3].endswith('.ts') and parts[3][3:-3].isdigit())):
   j=jobs[parts[2]]; j['last']=time.monotonic(); f=WORK/parts[2]/parts[3]
   if f.is_file(): self.send(f.read_bytes(),'application/vnd.apple.mpegurl' if f.suffix=='.m3u8' else 'video/mp2t'); return
  self.obj({'error':'Not ready or not found'},404)
 def do_POST(self):
  if self.headers.get('Host')!=f'127.0.0.1:{PORT}' or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{PORT}') or self.headers.get('X-Triggs-Token')!=TOKEN: self.obj({'error':'Unauthorized'},403); return
  try:
   n=int(self.headers.get('Content-Length','0')); assert 0<n<16000; d=json.loads(self.rfile.read(n)); url=d.get('url',''); p=urllib.parse.urlsplit(url)
   if self.path=='/stop': stop(d.get('id','')); self.obj({'ok':True}); return
   if self.path=='/status':
    j=jobs.get(d.get('id')); self.obj({'ready':bool(j and (WORK/d['id']/'index.m3u8').exists()),'ended':not j or j['proc'].poll() is not None}); return
   if p.scheme not in ('http','https') or not p.hostname: raise ValueError()
   if self.path=='/catalog':
    with urllib.request.urlopen(url,timeout=60) as r: data=r.read(200*1024*1024+1)
    if len(data)>200*1024*1024: raise ValueError()
    self.send(data,'text/plain; charset=utf-8'); return
   if self.path!='/start': raise ValueError()
   with lock:
    if len(jobs)>=4: self.obj({'error':'Four sessions already active'},429); return
    sid=secrets.token_hex(16); folder=WORK/sid; folder.mkdir(); live=bool(d.get('live'))
    cmd=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-protocol_whitelist','http,https,tcp,tls,crypto','-rw_timeout','20000000','-i',url,'-map','0:v:0','-map','0:a:0?','-vf','scale=w=min(1280\\,iw):h=-2','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-crf','23','-c:a','aac','-ac','2','-force_key_frames','expr:gte(t,n_forced*4)','-f','hls','-hls_time','4','-hls_list_size','6' if live else '0','-hls_flags','delete_segments+temp_file' if live else 'temp_file','-hls_segment_filename',str(folder/'seg%08d.ts'),str(folder/'index.m3u8')]
    if live: cmd.insert(cmd.index('-i'),'-re')
    proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); jobs[sid]={'proc':proc,'last':time.monotonic()}
   self.obj({'id':sid,'url':f'/media/{sid}/index.m3u8'})
  except Exception: self.obj({'error':'Gateway request failed. Check provider, FFmpeg and connection.'},502)
def stop(sid):
 with lock: j=jobs.pop(sid,None)
 if j:
  j['proc'].terminate() if j['proc'].poll() is None else None
  try: j['proc'].wait(timeout=3)
  except subprocess.TimeoutExpired: j['proc'].kill(); j['proc'].wait()
  shutil.rmtree(WORK/sid,ignore_errors=True)
def cleanup():
 while True:
  time.sleep(15)
  for sid,j in list(jobs.items()):
   if time.monotonic()-j['last']>180: stop(sid)
if __name__=='__main__':
 if not shutil.which('ffmpeg'): raise SystemExit('FFmpeg not found on PATH. Install FFmpeg and reopen terminal.')
 threading.Thread(target=cleanup,daemon=True).start(); print(f'TRIGGS TV: http://127.0.0.1:{PORT}',flush=True)
 try: http.server.ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
 finally:
  for sid in list(jobs): stop(sid)
  shutil.rmtree(WORK,ignore_errors=True)
