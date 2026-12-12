import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\app.js', 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Search for /v1/start or similar task start endpoint
print("--- Matches for task initiation or server calls ---")
matches = re.findall(r'["\'](/v1/[^"\']+|/upload[^"\']*|/process[^"\']*|https://[^"\']*ilovepdf[^"\']*)["\']', content)
for m in sorted(set(matches)):
    print(" ", m)

# Search for ajax/fetch/axios post calls
ajax_matches = re.findall(r'(\.ajax|\.post|\.get|fetch)\s*\(\s*\{[^}]+\}', content[:200000])
print(f"\nFound {len(ajax_matches)} ajax calls in first 200k")

# Search for URL construction with servers
server_patterns = re.findall(r'[\w\.]+\.ilovepdf\.com[^\'"]*', content)
for s in sorted(set(server_patterns)):
    print("Server pattern:", s)
