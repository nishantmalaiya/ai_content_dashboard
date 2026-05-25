import subprocess, sys, time, json, urllib.request, os, signal

# Clean up old uploads
for f in os.listdir(r'D:\python\ai_content_dashboard\VideoContentStudio\data\uploads'):
    if f != 'audio_cadb98f472cd4d76a5ab9e6970c5079b.mp3':
        try: os.remove(os.path.join(r'D:\python\ai_content_dashboard\VideoContentStudio\data\uploads', f))
        except: pass

proc = subprocess.Popen(
    [sys.executable, '-c', """
import sys
sys.path.insert(0, '.')
sys.path.insert(0, 'src')
sys.path.insert(0, 'web')
from web.app import app
print('Flask starting...', flush=True)
app.run(host='0.0.0.0', port=5006, threaded=True, debug=False)
"""],
    cwd=r'D:\python\ai_content_dashboard\VideoContentStudio',
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    text=True
)
time.sleep(4)

print('=== Testing /process-url ===')
url = 'https://drive.google.com/file/d/1TqfsiJcW7NljOfowdV2UaKzcfWxN2x_A/view?usp=sharing'
data = json.dumps({'url': url}).encode()
try:
    req = urllib.request.Request('http://localhost:5006/process-url', data=data,
                                 headers={'Content-Type': 'application/json'})
    resp = urllib.request.urlopen(req, timeout=600)
    result = json.loads(resp.read())
    print(json.dumps(result, indent=2)[:3000])
except urllib.error.HTTPError as e:
    print(f'HTTP Error {e.code}: {e.read().decode()[:1000]}')
except Exception as e:
    print(f'Error: {e}')

# Print flask output
print('\n=== Flask output ===')
try:
    out, _ = proc.communicate(timeout=5)
    print(out[-2000:])
except:
    pass
proc.terminate()
proc.wait()
