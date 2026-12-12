from bs4 import BeautifulSoup
import json
import re

with open(r'C:\Users\RAJ PATIL\Downloads\research\merge_pdf.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

soup = BeautifulSoup(html, 'html.parser')
s8 = soup.find_all('script')[8].string

match = re.search(r'var ilovepdfConfig\s*=\s*(\{.*?\});', s8, re.DOTALL)
if match:
    cfg = json.loads(match.group(1))
    print(json.dumps(cfg, indent=2))
else:
    print("Could not parse ilovepdfConfig regex")
    print(s8[:500])
