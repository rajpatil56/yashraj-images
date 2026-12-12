from bs4 import BeautifulSoup
import re

tools_to_check = ['edit_pdf.html', 'sign_pdf.html', 'pdf_forms.html', 'redact_pdf.html', 'crop_pdf.html', 'compare_pdf.html']

for fname in tools_to_check:
    fpath = rf"C:\Users\RAJ PATIL\Downloads\research\{fname}"
    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
        soup = BeautifulSoup(f.read(), "html.parser")
    
    print(f"\n==================== {fname} ====================")
    # Check data-name or option classes
    options = []
    for el in soup.find_all(attrs={"data-name": True}):
        options.append(f"data-name={el.get('data-name')} val={el.get('data-value')}")
    for inp in soup.find_all(["input", "select", "textarea"]):
        name = inp.get("name") or inp.get("id")
        if name and not any(k in name.lower() for k in ["csrf", "token", "search"]):
            options.append(f"input name/id={name} type={inp.get('type')}")
    
    for opt in sorted(set(options))[:25]:
        print(" ", opt)
