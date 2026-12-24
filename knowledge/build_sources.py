#!/usr/bin/env python3
"""build_sources.py — extract plain-text excerpts from the fetched raw
sources into knowledge/sources/*.txt, each with an attribution header.

Inputs (already fetched into sources/): rfcNNNN.txt raw texts,
hb-*.html Debian Handbook pages, pg-*.html PostgreSQL docs,
apache-*.html httpd docs; plus local man page roff under /usr/share/man.
Idempotent: re-running rewrites the same excerpt files.
"""
import gzip, re, subprocess, sys
from html.parser import HTMLParser
from pathlib import Path

SRC = Path(__file__).resolve().parent / "sources"

# ---------------------------------------------------------------- html
class TextStrip(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "pre",
             "dt", "dd", "blockquote", "section", "article"}
    SKIP = {"script", "style", "nav", "header", "footer"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(path):
    p = TextStrip()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    txt = "".join(p.out)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n\s*\n\s*\n+", "\n\n", txt)
    return txt.strip() + "\n"


# ---------------------------------------------------------------- roff
def man_text(manpath):
    raw = gzip.open(manpath, "rt", encoding="utf-8", errors="replace").read()
    lines = []
    for ln in raw.splitlines():
        if ln.startswith('.\\"'):
            continue
        if ln.startswith("."):
            m = re.match(r"\.(SH|SS)\s+\"?([^\"\]]+)", ln)
            if m:
                lines.append("")
                lines.append(m.group(2).strip())
            continue
        ln = re.sub(r"\\f[BRI1-4]", "", ln)
        ln = ln.replace("\\(Aq", "'").replace("\\(cq", "'").replace("\\(oq", "'")
        ln = ln.replace("\\-", "-").replace("\\(en", "-").replace("\\(em", "--")
        ln = re.sub(r"\\.", "", ln)
        lines.append(ln)
    txt = "\n".join(lines)
    txt = txt.replace("(Aq", "'").replace("(cq", "'")
    txt = re.sub(r"\n\s*\n\s*\n+", "\n\n", txt)
    return txt.strip() + "\n"


def slice_between(text, start_pat, end_pat, max_chars=30000, end_occurrence=1):
    """Return text from first line matching start_pat to the
    end_occurrence-th line matching end_pat after it (exclusive),
    capped. end_occurrence=2 skips a table-of-contents hit."""
    lines = text.splitlines()
    si = next((i for i, l in enumerate(lines) if re.search(start_pat, l)), None)
    if si is None:
        raise ValueError(f"start anchor not found: {start_pat}")
    ei, seen = len(lines), 0
    for i in range(si + 5, len(lines)):
        if re.search(end_pat, lines[i]):
            seen += 1
            if seen >= end_occurrence:
                ei = i
                break
    out = "\n".join(lines[si:ei]).strip() + "\n"
    return out[:max_chars]


def write_doc(fname, header, body):
    (SRC / fname).write_text(header + "\n\n" + body, encoding="utf-8")
    print(f"{fname}: {len(body)} chars")


HB = "Debian Administrator's Handbook"
HB_LIC = "CC BY-SA 3.0 / GPL (dual license)"
HB_URL = "https://www.debian.org/doc/manuals/debian-handbook/"
PG_LIC = "PostgreSQL License"
AP_LIC = "Apache License 2.0"
MAN_LIC = "Linux man-pages / package documentation (local system copy)"

DOCS = []  # (doc_id, domain, title, source_name, source_ref, license, file)

def reg(doc_id, domain, title, source_name, source_ref, license_, fname, body):
    header = (f"Source: {source_name} — {title}\n"
              f"Reference: {source_ref}\nLicense: {license_}\n"
              f"Excerpt extracted 2026-12-23 for the Gwen/Dee Lampy training dataset.")
    write_doc(fname, header, body)
    DOCS.append((doc_id, domain, title, source_name, source_ref, license_, fname))

# ---------------------------------------------------------------- RFCs
rfc = {n: (SRC / "raw" / f"rfc{n}.txt").read_text(errors="replace")
       for n in (791, 793, 1034, 1918, 2131, 8200, 9110)}

reg("rfc1918", "networking", "Address Allocation for Private Internets",
    "IETF RFC 1918", "https://www.rfc-editor.org/rfc/rfc1918.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc1918.txt",
    rfc[1918])

reg("rfc791-hdr", "networking", "IP header format, TTL and fragmentation",
    "IETF RFC 791", "https://www.rfc-editor.org/rfc/rfc791.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc791.txt",
    slice_between(rfc[791], r"^3\.1\.\s+Internet Header Format",
                  r"^3\.3\.", 26000))

tcp = slice_between(rfc[793], r"^3\.2\.\s+Terminology", r"^3\.3\.", 12000)
tcp += "\n" + slice_between(rfc[793], r"^3\.4\.\s+Establishing a connection",
                            r"^3\.7\.", 20000)
reg("rfc793-conn", "networking", "TCP connection establishment, states and closing",
    "IETF RFC 793", "https://www.rfc-editor.org/rfc/rfc793.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc793.txt", tcp)

reg("rfc1034", "networking", "DNS concepts: domains, resource records, resolvers",
    "IETF RFC 1034", "https://www.rfc-editor.org/rfc/rfc1034.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc1034.txt",
    slice_between(rfc[1034], r"^2\. INTRODUCTION", r"^5\. RESOLVERS", 28000))

dhcp = slice_between(rfc[2131], r"^1\. Introduction",
                     r"^2\. Protocol Summary", 9000)
dhcp += "\n" + slice_between(
    rfc[2131], r"allocation mechanism \(the collection of DHCP servers\)",
    r"^3\. The Client-Server Protocol", 6000, end_occurrence=2)
dhcp += "\n" + slice_between(rfc[2131],
                             r"^3\.1 Client-server interaction",
                             r"^3\.2 Client-server interaction", 16000)
reg("rfc2131", "networking", "DHCP protocol operation and lease lifecycle",
    "IETF RFC 2131", "https://www.rfc-editor.org/rfc/rfc2131.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc2131.txt", dhcp)

reg("rfc8200", "networking", "IPv6 header format and extension headers",
    "IETF RFC 8200", "https://www.rfc-editor.org/rfc/rfc8200.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc8200.txt",
    slice_between(rfc[8200], r"^3\.\s+IPv6 Header Format",
                  r"^5\.\s+Packet Size Issues", 24000))

http = slice_between(rfc[9110], r"^9\.\s+Methods", r"^10\.\s+Message Context", 14000)
http += "\n" + slice_between(rfc[9110], r"^15\.\s+Status Codes",
                             r"^16\.\s+", 46000)
reg("rfc9110", "networking", "HTTP methods and status codes",
    "IETF RFC 9110", "https://www.rfc-editor.org/rfc/rfc9110.txt",
    "IETF RFC (reproduced with attribution)", "doc-rfc9110.txt", http)

# ------------------------------------------------------- Handbook pages
def hb(page, doc_id, domain, title):
    body = html_text(SRC / "raw" / f"hb-{page}.html")
    reg(doc_id, domain, title, HB, HB_URL + page + ".en.html", HB_LIC,
        f"doc-{doc_id}.txt", body)

hb("sect.dhcp", "hb-dhcp", "networking", "DHCP server administration (Debian)")
hb("sect.domain-name-servers", "hb-dns", "networking", "DNS server administration (Debian)")
hb("sect.ipv6", "hb-ipv6", "networking", "IPv6 on Debian systems")
hb("sect.network-diagnosis-tools", "hb-netdiag", "networking", "Network diagnosis tools")
hb("sect.dynamic-routing", "hb-routing", "networking", "Dynamic routing with Quagga")
hb("sect.remote-login", "hb-remote-login", "networking", "Remote login with SSH")
hb("unix-services", "hb-unix-services", "sysadmin", "Unix services, init and systemd")
hb("network-services", "hb-network-services", "sysadmin", "Network services: mail, web, file sharing")
hb("sect.task-scheduling-cron-atd", "hb-cron", "sysadmin", "Task scheduling with cron and atd")
hb("sect.syslog", "hb-syslog", "sysadmin", "Syslog and log administration")
hb("sect.monitoring", "hb-monitoring", "sysadmin", "Monitoring a Debian system")
hb("sect.user-group-databases", "hb-userdb", "sysadmin", "User and group databases")
hb("sect.creating-accounts", "hb-accounts", "sysadmin", "Creating user accounts")

# ------------------------------------------------------- PG / Apache
reg("pg-backup", "sysadmin", "PostgreSQL backup with pg_dump and restore",
    "PostgreSQL Documentation", "https://www.postgresql.org/docs/current/backup-dump.html",
    PG_LIC, "doc-pg-backup.txt", html_text(SRC / "raw" / "pg-dump.html")[:24000])
reg("pg-config", "sysadmin", "PostgreSQL server configuration settings",
    "PostgreSQL Documentation", "https://www.postgresql.org/docs/current/config-setting.html",
    PG_LIC, "doc-pg-config.txt", html_text(SRC / "raw" / "pg-config-setting.html")[:24000])
reg("apache-vhosts", "sysadmin", "Apache name-based virtual hosts",
    "Apache HTTP Server Documentation", "https://httpd.apache.org/docs/2.4/vhosts/name-based.html",
    AP_LIC, "doc-apache-vhosts.txt", html_text(SRC / "raw" / "apache-namebased.html"))
reg("apache-sections", "sysadmin", "Apache configuration sections",
    "Apache HTTP Server Documentation", "https://httpd.apache.org/docs/2.4/sections.html",
    AP_LIC, "doc-apache-sections.txt", html_text(SRC / "raw" / "apache-sections.html")[:28000])

# ------------------------------------------------------- local man pages
MAN = "/usr/share/man"
man_docs = [
    ("man-ss", "networking", "ss — socket statistics", f"{MAN}/man8/ss.8.gz", 16000),
    ("man-ip", "networking", "ip — network device and address administration", f"{MAN}/man8/ip.8.gz", 12000),
    ("man-ssh", "networking", "ssh — OpenSSH remote login client", f"{MAN}/man1/ssh.1.gz", 16000),
    ("man-systemctl", "sysadmin", "systemctl — control systemd services", f"{MAN}/man1/systemctl.1.gz", 20000),
    ("man-journalctl", "sysadmin", "journalctl — query the systemd journal", f"{MAN}/man1/journalctl.1.gz", 16000),
    ("man-chmod", "sysadmin", "chmod — change file mode bits", f"{MAN}/man1/chmod.1.gz", 12000),
    ("man-df", "sysadmin", "df — report file system space usage", f"{MAN}/man1/df.1.gz", 9000),
    ("man-du", "sysadmin", "du — estimate file space usage", f"{MAN}/man1/du.1.gz", 9000),
    ("man-ps", "sysadmin", "ps — report process status", f"{MAN}/man1/ps.1.gz", 16000),
    ("man-top", "sysadmin", "top — display Linux processes", f"{MAN}/man1/top.1.gz", 12000),
    ("man-mount", "sysadmin", "mount — mount a filesystem", f"{MAN}/man8/mount.8.gz", 14000),
    ("man-useradd", "sysadmin", "useradd — create a new user", f"{MAN}/man8/useradd.8.gz", 12000),
]
for doc_id, domain, title, path, cap in man_docs:
    reg(doc_id, domain, title, f"Linux man page (local system, {path})",
        f"local man page {Path(path).name}", MAN_LIC, f"doc-{doc_id}.txt",
        man_text(path)[:cap])

import json
(Path(__file__).resolve().parent / "docs_index.json").write_text(
    json.dumps([{"doc_id": d[0], "domain": d[1], "title": d[2],
                 "source_name": d[3], "source_ref": d[4], "license": d[5],
                 "file": d[6]} for d in DOCS], indent=1))
print(f"docs: {len(DOCS)}")
