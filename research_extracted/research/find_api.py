import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Find the API class / methods
api_defs = re.findall(r'\.prototype\.(request|start|upload|process|getStatus|download|checkStatus)\s*=\s*function[^{]*\{', content)
print("API prototype methods:", api_defs)

# Find where "process" endpoint is called
for match in re.finditer(r'["\'](process|task|start|download)["\']', content):
    start = max(0, match.start() - 50)
    end = min(len(content), match.end() + 100)
    snippet = content[start:end]
    if any(k in snippet for k in ['POST', 'GET', 'api.request', 'request(', 'endpoint', 'workerServer']):
        print("API call snippet:", snippet)
        print("-" * 50)
