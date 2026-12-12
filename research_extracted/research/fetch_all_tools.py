import subprocess
import os
import json
import re

tools_urls = [
    ("split_pdf", "https://www.ilovepdf.com/split_pdf"),
    ("compress_pdf", "https://www.ilovepdf.com/compress_pdf"),
    ("pdf_to_word", "https://www.ilovepdf.com/pdf_to_word"),
    ("word_to_pdf", "https://www.ilovepdf.com/word_to_pdf"),
    ("pdf_to_powerpoint", "https://www.ilovepdf.com/pdf_to_powerpoint"),
    ("powerpoint_to_pdf", "https://www.ilovepdf.com/powerpoint_to_pdf"),
    ("pdf_to_excel", "https://www.ilovepdf.com/pdf_to_excel"),
    ("excel_to_pdf", "https://www.ilovepdf.com/excel_to_pdf"),
    ("pdf_to_jpg", "https://www.ilovepdf.com/pdf_to_jpg"),
    ("jpg_to_pdf", "https://www.ilovepdf.com/jpg_to_pdf"),
    ("watermark_pdf", "https://www.ilovepdf.com/pdf_add_watermark"),
    ("rotate_pdf", "https://www.ilovepdf.com/rotate_pdf"),
    ("html_to_pdf", "https://www.ilovepdf.com/html-to-pdf"),
    ("unlock_pdf", "https://www.ilovepdf.com/unlock_pdf"),
    ("protect_pdf", "https://www.ilovepdf.com/protect-pdf"),
    ("organize_pdf", "https://www.ilovepdf.com/organize-pdf"),
    ("pdf_to_pdfa", "https://www.ilovepdf.com/convert-pdf-to-pdfa"),
    ("repair_pdf", "https://www.ilovepdf.com/repair-pdf"),
    ("page_numbers", "https://www.ilovepdf.com/add_pdf_page_number"),
]

configs = {}

for name, url in tools_urls:
    outpath = rf"C:\Users\RAJ PATIL\Downloads\research\{name}.html"
    if not os.path.exists(outpath):
        subprocess.run(["curl.exe", "-s", "-L", url, "-o", outpath])
    
    if os.path.exists(outpath):
        with open(outpath, 'r', encoding='utf-8', errors='ignore') as f:
            html = f.read()
        match = re.search(r'var ilovepdfConfig\s*=\s*(\{.*?\});', html, re.DOTALL)
        if match:
            try:
                cfg = json.loads(match.group(1))
                configs[name] = {
                    "tool": cfg.get("tool"),
                    "action": cfg.get("action"),
                    "subtool": cfg.get("subtool"),
                    "toolText": cfg.get("toolText"),
                    "defaultOptions": cfg.get("defaultOptions"),
                    "fileLimits": cfg.get("fileLimits", {}).get(cfg.get("tool")),
                }
                print(f"Loaded {name}: tool={cfg.get('tool')}, subtool={cfg.get('subtool')}")
            except Exception as e:
                print(f"Error parsing {name}: {e}")
        else:
            print(f"No config in {name}")

with open(r"C:\Users\RAJ PATIL\Downloads\research\all_configs.json", "w", encoding="utf-8") as f:
    json.dump(configs, f, indent=2)
print("Saved all configs to all_configs.json")
