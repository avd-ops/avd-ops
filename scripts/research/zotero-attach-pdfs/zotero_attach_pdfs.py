"""Attach a PDF to every Zotero item that has a URL but no PDF.

For each item: if the URL serves a PDF, download it; if the page names its PDF
(citation_pdf_url, or exactly one .pdf link), download that; otherwise print the
page to PDF with headless Edge or Chrome. Paywalled sites are skipped and listed.

Dry run by default: PDFs are saved to a local folder for you to check and nothing
is uploaded. Add --apply to upload them to Zotero as "Full Text PDF" or
"Snapshot (PDF)" child attachments.

Needs Python 3.9+ (standard library only) and Edge or Chrome. See README.md.
"""

import argparse
import getpass
import hashlib
import html
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

API = os.environ.get("ZOTERO_API_BASE", "https://api.zotero.org")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0")

# Sites that sell their documents. The script lists these items instead of
# fetching them. Add more with --skip-domain.
PAYWALLED = ["iso.org", "iec.ch", "standards.ieee.org", "ieeexplore.ieee.org",
             "sae.org", "astm.org", "bsigroup.com", "knowledge.bsigroup.com",
             "ansi.org", "webstore.ansi.org"]

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]
SKIP_TYPES = {"attachment", "note", "annotation"}
MAX_BYTES = 100 * 1024 * 1024  # refuse anything bigger than 100 MB
MANIFEST = "manifest.json"


class QuotaError(Exception):
    pass


def check_url(url):
    """Only public http(s) URLs: no file://, no localhost or home-network addresses."""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError(f"not an http(s) URL: {url[:80]}")
    if os.environ.get("ZOTERO_ALLOW_PRIVATE"):  # only for the offline test
        return url
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(u.hostname, None)}
    except socket.gaierror:
        raise ValueError(f"can't resolve {u.hostname}")
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if not ip.is_global:
            raise ValueError(f"{u.hostname} is a private or local address")
    return url


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SafeRedirect)


class Zotero:
    def __init__(self, key):
        self.key = key
        self.user = str(self.get("/keys/current")["userID"])

    def request(self, method, path, body=None, headers=None, raw=False):
        url = path if path.startswith("http") else API + path
        h = {"Zotero-API-Key": self.key, "Zotero-API-Version": "3"}
        h.update(headers or {})
        for attempt in range(4):
            req = urllib.request.Request(url, data=body, headers=h, method=method)
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read()
                    if r.headers.get("Backoff"):
                        time.sleep(int(r.headers["Backoff"]))
                    return (data, r.headers) if raw else (json.loads(data) if data else None)
            except urllib.error.HTTPError as e:
                if e.code == 413:
                    raise QuotaError("Zotero storage is full")
                if e.code in (429, 503) and attempt < 3:
                    time.sleep(int(e.headers.get("Retry-After") or 10))
                    continue
                raise

    def get(self, path):
        return self.request("GET", path)

    def get_all(self, path):
        sep = "&" if "?" in path else "?"
        out, start = [], 0
        while True:
            data, headers = self.request("GET", f"{path}{sep}limit=100&start={start}", raw=True)
            page = json.loads(data)
            out += page
            start += len(page)
            if not page or start >= int(headers.get("Total-Results", start)):
                return out

    def collection_key(self, name):
        cols = self.get_all(f"/users/{self.user}/collections")
        for c in cols:
            if c["data"]["name"].lower() == name.lower() or c["key"] == name:
                return c["key"]
        names = ", ".join(sorted(c["data"]["name"] for c in cols))
        sys.exit(f"No collection named '{name}'. Collections: {names}")

    def attach(self, parent, pdf, url, title):
        form = {"Content-Type": "application/x-www-form-urlencoded", "If-None-Match": "*"}
        item = [{
            "itemType": "attachment", "parentItem": parent, "linkMode": "imported_url",
            "title": title, "url": url, "accessDate": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": "", "tags": [], "relations": {}, "contentType": "application/pdf",
            "charset": "", "filename": pdf.name, "md5": None, "mtime": None,
        }]
        res = self.request("POST", f"/users/{self.user}/items", json.dumps(item).encode(),
                           {"Content-Type": "application/json", "Zotero-Write-Token": uuid.uuid4().hex})
        if not res.get("successful"):
            raise RuntimeError(f"Zotero refused the attachment item: {res.get('failed')}")
        created = res["successful"]["0"]
        key = created["key"]
        try:
            self.upload(key, pdf)
        except BaseException:
            # Don't leave an empty "PDF" attachment behind: the next run would
            # think the item already has one.
            try:
                self.request("DELETE", f"/users/{self.user}/items/{key}",
                             headers={"If-Unmodified-Since-Version": str(created["version"])})
            except Exception:
                print(f"  WARNING: delete the empty attachment {key} under this item in Zotero")
            raise
        return key

    def upload(self, key, pdf):
        form = {"Content-Type": "application/x-www-form-urlencoded", "If-None-Match": "*"}
        data = pdf.read_bytes()
        auth = self.request("POST", f"/users/{self.user}/items/{key}/file", urllib.parse.urlencode({
            "md5": hashlib.md5(data).hexdigest(), "filename": pdf.name,
            "filesize": len(data), "mtime": int(pdf.stat().st_mtime * 1000)}).encode(), form)
        if auth.get("exists"):
            return
        body = auth["prefix"].encode("latin-1") + data + auth["suffix"].encode("latin-1")
        req = urllib.request.Request(auth["url"], data=body, method="POST",
                                     headers={"Content-Type": auth["contentType"]})
        urllib.request.urlopen(req, timeout=300).read()
        self.request("POST", f"/users/{self.user}/items/{key}/file",
                     urllib.parse.urlencode({"upload": auth["uploadKey"]}).encode(), form)


def fetch(url):
    req = urllib.request.Request(check_url(url), headers={"User-Agent": UA, "Accept": "application/pdf,text/html,*/*"})
    with OPENER.open(req, timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("file is over 100 MB")
        return data, r.headers.get_content_type(), r.geturl()


def find_pdf_link(page, base):
    text = page.decode("utf-8", "replace")
    m = re.search(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', text, re.I) \
        or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url', text, re.I)
    if m:
        return urllib.parse.urljoin(base, html.unescape(m.group(1)))
    links = {urllib.parse.urljoin(base, html.unescape(h)) for h in
             re.findall(r'href=["\']([^"\']+\.pdf(?:\?[^"\']*)?)["\']', text, re.I)}
    return links.pop() if len(links) == 1 else None


def find_browser(given):
    for path in ([given] if given else []) + BROWSERS:
        if path and Path(path).exists():
            return path
    for name in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Couldn't find Edge or Chrome. Pass its path with --browser.")


def print_page(browser, url, out):
    # Keep the browser sandbox on. It can't run as root on Linux, which only matters for testing.
    root = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    out.unlink(missing_ok=True)
    profile = tempfile.mkdtemp(prefix="zotero-pdf-")  # fresh profile: none of your cookies or logins
    try:
        subprocess.run([browser, "--headless=new", "--disable-gpu", *root,
                        f"--user-data-dir={profile}", "--no-pdf-header-footer",
                        "--print-to-pdf-no-header", "--virtual-time-budget=15000",
                        f"--user-agent={UA}", f"--print-to-pdf={out}", "--", check_url(url)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    return out.exists() and out.read_bytes()[:5] == b"%PDF-"


def get_pdf(url, out, browser):
    """Save a PDF for url to out. Returns (title, source url) or raises."""
    try:
        data, ctype, final = fetch(url)
    except urllib.error.HTTPError as e:
        if e.code in (401, 402, 403):
            raise PermissionError(f"HTTP {e.code}")
        data, ctype, final = b"", "", url  # let the browser try
    if data.startswith(b"%PDF-"):
        out.write_bytes(data)
        return "Full Text PDF", final
    link = find_pdf_link(data, final) if data else None
    if link:
        try:
            pdf, _, pdf_final = fetch(link)
            if pdf.startswith(b"%PDF-"):
                out.write_bytes(pdf)
                return "Full Text PDF", pdf_final
        except (urllib.error.URLError, ValueError):
            pass
    if print_page(browser, url, out):
        return "Snapshot (PDF)", url
    raise RuntimeError("browser didn't produce a PDF")


def safe_name(item):
    d = item["data"]
    author = next((c.get("lastName") or c.get("name", "") for c in d.get("creators", [])), "")
    year = (re.search(r"\d{4}", d.get("date", "")) or [""])[0]
    base = " - ".join(p for p in (author, year, d.get("title", item["key"])) if p)
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", base)[:100].strip(" .")
    return f"{base} [{item['key']}].pdf"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--collection", help="only this collection (name or key), e.g. Meta")
    ap.add_argument("--apply", action="store_true", help="upload to Zotero (default: dry run, save locally only)")
    ap.add_argument("--out", default="zotero-pdfs", help="folder for the PDFs (default: ./zotero-pdfs)")
    ap.add_argument("--browser", help="path to msedge.exe or chrome.exe if not found automatically")
    ap.add_argument("--skip-domain", action="append", default=[], help="another paywalled domain to skip")
    ap.add_argument("--skip-item", action="append", default=[], help="item key to leave alone (shown in [brackets])")
    ap.add_argument("--limit", type=int, help="stop after this many items (for a first test)")
    args = ap.parse_args()

    key = os.environ.get("ZOTERO_API_KEY") or getpass.getpass("Zotero API key (input hidden): ")
    z = Zotero(key.strip())
    browser = find_browser(args.browser)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    paywalled = PAYWALLED + args.skip_domain

    if args.collection:
        top = z.get_all(f"/users/{z.user}/collections/{z.collection_key(args.collection)}/items/top")
    else:
        top = z.get_all(f"/users/{z.user}/items/top")
    attachments = z.get_all(f"/users/{z.user}/items?itemType=attachment")
    has_pdf = {a["data"].get("parentItem") for a in attachments
               if a["data"].get("contentType") == "application/pdf"}

    todo, report = [], {"attached": [], "saved": [], "paywalled": [], "no URL": [], "removed by you": [], "failed": []}
    for item in top:
        d = item["data"]
        if d["itemType"] in SKIP_TYPES or item["key"] in has_pdf or item["key"] in args.skip_item:
            continue
        label = f"{d.get('title', '(untitled)')} [{item['key']}]"
        url = d.get("url", "").strip()
        if not url:
            report["no URL"].append(label)
            continue
        host = urllib.parse.urlparse(url).hostname or ""
        if any(host == p or host.endswith("." + p) for p in paywalled):
            report["paywalled"].append(f"{label}  {url}")
            continue
        todo.append((item, label, url))

    # The dry run records what it saved. --apply uploads those same files, so
    # what goes into Zotero is what you looked at. Delete a PDF from the folder
    # and --apply leaves that item alone.
    manifest_path = out_dir / MANIFEST
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    print(f"{len(todo)} item(s) to fetch{' (dry run: nothing is uploaded)' if not args.apply else ''}.\n")
    for item, label, url in todo[:args.limit]:
        pdf = out_dir / safe_name(item)
        print(f"- {label}\n  {url}")
        try:
            saved = manifest.get(item["key"])
            if args.apply and saved:
                if not pdf.exists():
                    print("  you removed its PDF after the dry run, leaving it alone")
                    report["removed by you"].append(label)
                    continue
                title, source = saved["title"], saved["source"]
                print(f"  {title} from the dry run: {pdf}")
            else:
                title, source = get_pdf(url, pdf, browser)
                manifest[item["key"]] = {"title": title, "source": source}
                manifest_path.write_text(json.dumps(manifest, indent=1))
                print(f"  {title}: {pdf}")
            if args.apply:
                z.attach(item["key"], pdf, source, title)
                print("  uploaded to Zotero")
                report["attached"].append(label)
            else:
                report["saved"].append(f"{label}  -> {pdf}")
        except QuotaError:
            print("  Zotero storage is full. Stopping; nothing more will upload.")
            report["failed"].append(f"{label}  (storage full, run stopped)")
            break
        except PermissionError as e:
            print(f"  skipped, looks paywalled ({e})")
            report["paywalled"].append(f"{label}  {url}")
        except Exception as e:  # keep going; report at the end
            print(f"  failed: {e}")
            report["failed"].append(f"{label}  {url}  ({e})")
        time.sleep(1)

    print("\nSummary")
    for name, rows in report.items():
        if rows:
            print(f"\n{name} ({len(rows)}):")
            print("\n".join(f"  {r}" for r in rows))
    if not args.apply and report["saved"]:
        print(f"\nCheck the PDFs in {out_dir.resolve()}, then run again with --apply to upload them.")


if __name__ == "__main__":
    main()
