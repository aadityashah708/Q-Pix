import urllib.request, json

data = json.dumps({
    'messages': [{'role': 'user', 'content': 'Take a screenshot of my desktop and describe what you see.'}],
    'model': 'qwen3:4b'
}).encode()

req = urllib.request.Request(
    'http://127.0.0.1:5000/api/chat',
    data=data,
    headers={'Content-Type': 'application/json'}
)

try:
    with urllib.request.urlopen(req, timeout=600) as resp:
        for line in resp:
            line = line.decode('utf-8', errors='replace').strip()
            if line.startswith('data: '):
                payload = line[6:]
                if payload == '[DONE]':
                    print('\n--- DONE ---')
                    break
                try:
                    evt = json.loads(payload)
                    t = evt.get('type', '')
                    if t == 'token':
                        print(evt.get('text', ''), end='', flush=True)
                    elif t == 'tool':
                        print('\n[TOOL: ' + str(evt.get('name')) + ']', end='', flush=True)
                    elif t == 'error':
                        print('\n[ERROR: ' + str(evt.get('text')) + ']', end='', flush=True)
                    elif t == 'final':
                        print('\n[FINAL: ' + str(evt.get('text')) + ']', end='', flush=True)
                except:
                    pass
    print()
except Exception as e:
    print('Error:', e)
