from bs4 import BeautifulSoup
import re
import json
import glob
import os

files = glob.glob(r'C:\Users\RAJ PATIL\Downloads\research\*.html')

for fpath in files:
    fname = os.path.basename(fpath)
    if fname == 'home.html':
        continue
    with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
        html = f.read()
    
    # search for ilovepdfConfig
    match = re.search(r'var ilovepdfConfig\s*=\s*(\{.*?\});', html, re.DOTALL)
    if match:
        try:
            cfg = json.loads(match.group(1))
            print(f"=== {fname} ===")
            print(f"  tool: {cfg.get('tool')}")
            print(f"  action: {cfg.get('action')}")
            print(f"  subtool: {cfg.get('subtool')}")
            print(f"  toolText: {cfg.get('toolText')}")
            print(f"  defaultOptions: {cfg.get('defaultOptions')}")
            print(f"  fileLimits[tool]: {cfg.get('fileLimits', {}).get(cfg.get('tool'))}")
        except Exception as e:
            print(f"=== {fname} === parse error: {e}")
    else:
        print(f"=== {fname} === no ilovepdfConfig found")
