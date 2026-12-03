import os
import re
import time
import urllib.parse
import requests
from bs4 import BeautifulSoup

START_URL = "https://www.ihu.gr/vivliothiki-kentro-pliroforisis"
OUTPUT_FILE = "ihu_library_data.txt"
MAX_PAGES = 35
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; IHULibraryBot/1.0; +https://www.ihu.gr)"
}

def is_valid_library_url(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.netloc not in ("www.ihu.gr", "ihu.gr"):
        return False
    path = parsed.path.rstrip("/")
    if not path.startswith("/vivliothiki-kentro-pliroforisis"):
        return False
    if any(path.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".gif", ".pdf", ".zip", ".doc", ".docx")):
        return False
    return True

def clean_html_to_text(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "noscript", "iframe"]):
        tag.decompose()

    main = soup.find("main") or soup.find("article") or soup.body
    if not main:
        return ""

    lines = []
    for raw_line in main.get_text(separator="\n").splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if len(line) >= 3:
            lines.append(line)

    deduped = []
    for line in lines:
        if not deduped or deduped[-1] != line:
            deduped.append(line)

    return "\n".join(deduped)

def crawl_library_pages():
    visited = set()
    queue = [START_URL]
    sections = []

    while queue and len(visited) < MAX_PAGES:
        url = queue.pop(0).split("#")[0].rstrip("/")
        if url in visited:
            continue
        visited.add(url)

        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
                continue
        except Exception as e:
            print(f"Σφάλμα ανάκτησης {url}: {e}")
            continue

        text = clean_html_to_text(resp.text)
        if len(text) > 150:
            sections.append(f"=== ΠΗΓΗ: {url} ===\n{text}")
            print(f"[OK] {url} ({len(text)} χαρακτήρες)")

        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            full_url = urllib.parse.urljoin(url + "/", a["href"]).split("#")[0].rstrip("/")
            if is_valid_library_url(full_url) and full_url not in visited and full_url not in queue:
                queue.append(full_url)

        time.sleep(0.6)

    return "\n\n".join(sections)

if __name__ == "__main__":
    print("Έναρξη μηνιαίου ελέγχου υποσελίδων Βιβλιοθήκης ΔΙ.ΠΑ.Ε...")
    new_content = crawl_library_pages()

    if len(new_content) < 2000:
        print("Προειδοποίηση: Πολύ μικρό περιεχόμενο. Ακύρωση ενημέρωσης για ασφάλεια.")
        exit(0)

    old_content = ""
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            old_content = f.read()

    if new_content.strip() == old_content.strip():
        print("Δεν εντοπίστηκαν αλλαγές στις σελίδες.")
    else:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(new_content.strip() + "\n")
        print(f"Το {OUTPUT_FILE} ενημερώθηκε επιτυχώς ({len(new_content)} χαρακτήρες).")
