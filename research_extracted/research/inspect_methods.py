with open(r'C:\Users\RAJ PATIL\Downloads\research\api_class_dump.js', 'r', encoding='utf-8') as f:
    text = f.read()

import re

methods = ['sendServiceRequest', 'query', 'process', 'request', 'getTask', 'getLink', 'deleteTask', 'resetTask', 'removeFile', 'next', 'info', 'getStatus', 'getFilePreviewInfo']

for m in methods:
    pattern = rf'c\.prototype\.{m}\s*=\s*function\s*\(([^)]*)\)\s*\{{([\s\S]*?)(?=c\.prototype\.|\Z)'
    match = re.search(pattern, text)
    if match:
        args = match.group(1)
        body = match.group(2)[:400].strip()
        print(f"=== c.prototype.{m}({args}) ===")
        print(body)
        print()
