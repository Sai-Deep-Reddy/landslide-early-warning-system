import requests
import time
import subprocess
import os

print('Starting FastAPI server...')
proc = subprocess.Popen(['python', '-m', 'uvicorn', 'app.main:app', '--port', '8005'], cwd='C:/Users/saide/.gemini/antigravity/scratch/git_repo/backend')
time.sleep(10)

try:
    print('Testing /api/v1/system/status')
    r = requests.get('http://127.0.0.1:8005/api/v1/system/status')
    print('Status:', r.status_code, r.json())
    
    print('Testing /api/v1/regions')
    r = requests.get('http://127.0.0.1:8005/api/v1/regions')
    print('Status:', r.status_code, 'Regions count:', len(r.json().get('regions', [])))

    print('Testing /api/v1/landslides/events')
    r = requests.get('http://127.0.0.1:8005/api/v1/landslides/events?limit=5')
    print('Status:', r.status_code, 'Events:', len(r.json().get('items', [])))
    
finally:
    proc.terminate()
    print('Server terminated.')
