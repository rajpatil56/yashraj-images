with open(r'C:\Users\RAJ PATIL\Downloads\research\api_class_dump.js', 'r', encoding='utf-8') as f:
    text = f.read()

import re
methods = re.findall(r'c\.prototype\.([a-zA-Z0-9_\-]+)\s*=\s*', text)
print("Methods on c.prototype:", methods)

# Also print functions or other prototypes
other_protos = re.findall(r'([a-zA-Z0-9_\$]+)\.prototype\.([a-zA-Z0-9_\-]+)\s*=\s*', text)
print("All prototype methods in dump:", other_protos)
