import subprocess, sys, time, json, urllib.request, signal

proc = subprocess.Popen(
    [sys.executable, '-c', """
import sys
sys.path.insert(0, '.')
sys.path.insert(0, 'src')
sys.path.insert(0, 'web')
from web.app import app
app.run(host='0.0.0.0', port=5003, threaded=True, debug=False)
"""],
    cwd=r'D:\python\ai_content_dashboard\VideoContentStudio',
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
time.sleep(4)

print('=== Testing /process-sheet ===')
sheet_url = 'https://docs.google.com/spreadsheets/d/1-Jc2U-xuAAe3PjhsHXryhjSU3uDaZ06JJ4r-4dNJjD8/edit?gid=0#gid=0'
data = json.dumps({'url': sheet_url}).encode()
try:
    req = urllib.request.Request('http://localhost:5003/process-sheet', data=data, headers={'Content-Type': 'application/json'})
    resp = urllib.request.urlopen(req, timeout=600)
    result = json.loads(resp.read())
    print(json.dumps(result, indent=2)[:2000])
except urllib.error.HTTPError as e:
    print(f'HTTP Error {e.code}: {e.read().decode()[:500]}')
except Exception as e:
    print(f'Error: {e}')

proc.terminate()
proc.wait()
