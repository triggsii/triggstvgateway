"""Run on an authorized candidate cloud host. No URLs or credentials printed."""
import getpass, subprocess, shutil, re
url=getpass.getpass('Authorized HTTPS media URL (hidden): ')
from urllib.parse import urlsplit
if urlsplit(url).scheme!='https': raise SystemExit('Use an HTTPS provider endpoint; do not send credentials over plaintext.')
if not shutil.which('ffmpeg'): raise SystemExit('FFmpeg required on candidate host')
try:
 r=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-rw_timeout','15000000','-protocol_whitelist','http,https,tcp,tls,crypto','-i',url,'-t','3','-map','0:v:0','-f','null','-'],capture_output=True,timeout=45)
 if r.returncode==0: print('PASS: decoded media on candidate host')
 else:
  msg=r.stderr.decode(errors='replace').lower(); code=re.search(r'(?:http error|server returned)\s+(\d{3})',msg)
  print('FAIL: HTTP '+code.group(1) if code else 'FAIL: media could not be opened or decoded')
except subprocess.TimeoutExpired: print('FAIL: timeout')
