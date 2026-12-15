# Attach PDFs to Zotero items that have none

`zotero_attach_pdfs.py` finds items in your Zotero library that have a URL but no PDF, gets a PDF for each, and attaches it to the item as a child attachment, like the ones Zotero's "Find Full Text" adds.

It serves the research workflow in [docs/research/README.md](../../../docs/research/README.md) (section 5): web sources there carry a snapshot, and this fills in the ones that are missing.

For each item it tries, in order:

1. The URL itself serves a PDF: it downloads it ("Full Text PDF").
2. The page names its PDF (a `citation_pdf_url` tag, or exactly one `.pdf` link on the page): it downloads that ("Full Text PDF").
3. Otherwise it prints the web page to PDF with headless Edge or Chrome ("Snapshot (PDF)").

It never works around a paywall. Items on standards stores (iso.org, IEC, IEEE, SAE, ASTM, BSI, ANSI) and any URL that answers 401/402/403 are skipped and listed at the end, along with items that have no URL.

It is a **dry run by default**: PDFs are saved to a local folder for you to check, and nothing in Zotero changes until you add `--apply`.

Tested on 2026-12-15 against a mock of the Zotero Web API (paging, collection lookup, the four-step file upload) and with headless Chromium. Not yet run against your real library.

## Before the first run

1. **Run "Find Full Text" first** in Zotero desktop (select the items, right-click, Find Full Text). It gets publisher PDFs for journal papers through your own access, which this script doesn't try to do. Run this script for whatever is still missing.
2. **Python 3.9 or later.** Check with `py -3 --version`. Edge is already on Windows, so nothing else to install.
3. **A Zotero API key with write access.** Go to zotero.org/settings/keys, choose **Create new private key**, tick **Allow library access** and **Allow write access**, and save. Keep the key out of chats and repos. Either save it for your user (then open a new terminal):

   ```powershell
   setx ZOTERO_API_KEY "paste-key-here"
   ```

   or leave it unset and the script asks for it each run (input hidden). Your user ID is looked up from the key.
4. **File storage.** Uploads go to Zotero Storage (300 MB free), and Zotero desktop syncs them down. If you sync attachment files through WebDAV instead, the uploads won't reach your desktop; don't use `--apply` in that case.

## Run it

From this folder:

```powershell
# Dry run on one collection: saves PDFs to .\zotero-pdfs, changes nothing in Zotero
py -3 .\zotero_attach_pdfs.py --collection Meta

# Look through .\zotero-pdfs. Delete any PDF that's wrong (a cookie banner,
# a login page). Then upload: --apply sends the files you checked, and leaves
# alone any item whose PDF you deleted.
py -3 .\zotero_attach_pdfs.py --collection Meta --apply
```

Other options:

- `--skip-item ABCD1234`: leave an item alone (its key is in [brackets] in the output).
- `--limit 2`: stop after two items, for a first try.
- `--skip-domain example.org`: treat another site as paywalled. Repeat for more.
- `--browser "C:\path\to\msedge.exe"`: if Edge or Chrome isn't found by itself.
- `--out D:\zotero-pdfs`: save the PDFs somewhere else.
- Leave out `--collection` to go through the whole library.

Running it again is safe: items that now have a PDF are left alone.

## Safety checks

Red-teamed on 2026-12-15. What it guards against:

- **Your library.** It only adds child attachments; it never edits or deletes your items. If an upload fails partway, it deletes the empty attachment it just made, so a rerun retries that item instead of thinking it's done. If Zotero says storage is full, it stops. It backs off when Zotero asks it to slow down.
- **Your API key.** It's read from `ZOTERO_API_KEY` or a hidden prompt, sent only to api.zotero.org, and never printed or written to disk by the script. `setx` stores it in your Windows user environment in plain text; skip `setx` and use the prompt if you'd rather not. Make the key for your personal library only, and delete it at zotero.org/settings/keys when you're done.
- **Downloads.** Only `http` and `https` URLs are fetched, and redirects are checked too. Addresses on your own machine or home network (localhost, 192.168.x.x, and so on) are refused, so a bad URL in an item can't make it read a local file or poke your router. Files over 100 MB are refused. A file only counts as a PDF if it really starts like one; anything else is printed to PDF instead.
- **File names.** Built from author, year and title with unsafe characters removed, plus the item key, so they can't escape the output folder or overwrite each other.
- **Web pages.** Edge runs headless with its sandbox on and a fresh, empty profile that's deleted afterwards, so pages never see your cookies or sign-ins. Each page gets 15 seconds and the browser is stopped after two minutes.

What it can't catch: a page that loads fine but shows a login wall or cookie banner. That's what the dry run is for.
