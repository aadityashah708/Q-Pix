import urllib.request, json

# Test with ALL tools like the agent does
print("=== Test: All tools (like agent does) ===")

TOOLS = [
    {"type": "function", "function": {"name": "run_command", "description": "Run a PowerShell command", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read a text file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "write_file", "description": "Write a text file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "list_directory", "description": "List files in a folder", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "screen_screenshot", "description": "Take a screenshot", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "mouse_click", "description": "Click mouse", "parameters": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "action": {"type": "string"}}, "required": ["x", "y"]}}},
    {"type": "function", "function": {"name": "type_text", "description": "Type text", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "press_hotkey", "description": "Press keys", "parameters": {"type": "object", "properties": {"keys": {"type": "string"}}, "required": ["keys"]}}},
    {"type": "function", "function": {"name": "open_app", "description": "Launch an app", "parameters": {"type": "object", "properties": {"target": {"type": "string"}}, "required": ["target"]}}},
    {"type": "function", "function": {"name": "list_windows", "description": "List windows", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "focus_window", "description": "Focus window", "parameters": {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]}}},
    {"type": "function", "function": {"name": "browser_open", "description": "Open browser", "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "browser_screenshot", "description": "Browser screenshot", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "browser_click", "description": "Click browser", "parameters": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}}, "required": ["x", "y"]}}},
    {"type": "function", "function": {"name": "browser_type", "description": "Type in browser", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "browser_back", "description": "Browser back", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "browser_close", "description": "Close browser", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "web_search", "description": "Search web", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "num": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "web_fetch", "description": "Fetch webpage", "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "grep_files", "description": "Grep files", "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "glob_files", "description": "Glob files", "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "read_clipboard", "description": "Read clipboard", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "make_plan", "description": "Make plan", "parameters": {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"}}}}, "required": ["steps"]}},
]

data = json.dumps({
    'model': 'qwen2.5:1.5b',
    'messages': [{'role': 'user', 'content': 'Take a screenshot of my desktop.'}],
    'tools': TOOLS,
    'temperature': 0.7,
    'stream': True,
    'max_tokens': 2048,
    'enable_thinking': False,
    'think': False,
    'options': {'num_ctx': 4096},
    'keep_alive': '30m'
}).encode()

print('Request size:', len(data), 'bytes')

req = urllib.request.Request(
    'http://localhost:11434/v1/chat/completions',
    data=data,
    headers={'Content-Type': 'application/json'}
)

try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        for raw_line in resp:
            line = raw_line.decode('utf-8', errors='replace').strip()
            if line.startswith('data:'):
                payload = line[5:].strip()
                if payload == '[DONE]':
                    print('\n--- DONE ---')
                    break
                try:
                    chunk = json.loads(payload)
                    ch = chunk.get('choices', [{}])[0]
                    delta = ch.get('delta', {})
                    if delta.get('content'):
                        print(delta['content'], end='', flush=True)
                    if delta.get('tool_calls'):
                        print('\n[TOOL CALLS]', delta['tool_calls'], end='', flush=True)
                except Exception as e:
                    print('\n[Parse error]', e)
    print()
except Exception as e:
    print('Error:', type(e).__name__, str(e)[:300])
    # Try to read error body
    if hasattr(e, 'read'):
        try:
            print('Error body:', e.read().decode()[:500])
        except:
            pass
