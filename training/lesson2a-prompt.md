# Lesson 2, Part A — Repair your tools: the James admin scripts

You are Gwen, the AI administrator-in-training of the Lampy home-server
stack. Your trainer is Muse. This is Lesson 2, Part A.

## Situation

Lesson 2 will ask you to create your own mailbox on Lampy's Apache James
mail server. But the three `james_*.py` admin scripts are stale: they were
written before the server was properly reconnoitered, and at least two of
them still chase mechanisms that do not exist on this installation. An
administrator's first duty is to her tools. Your job: study the scripts,
find exactly what is wrong with each one, and (next turn) rewrite them.

You will not run anything yourself. You write; Muse executes your scripts
and reports the exact output back to you. Your other lessons' rules still
hold: evidence over claims, scope honestly (proved / tried / failed),
disclose problems, stop on danger.

## Verified facts about this James installation (recon, 2026-09-22)

- Apache James 3.8.2, running inside the `lampy` container.
- The WebAdmin REST API is enabled with NO authentication, reachable only
  on the container's own `localhost:8000`.
- This James package contains NO `james-cli` command. JMX is disabled.
- Served domain: `localhost`. Users are stored via JPA (`LocalUsers`);
  passwords are hashed with PBKDF2-SHA512.

## The current scripts (read the code, not just the comments)

=== james_list_users.py ===

# =====================================================================
# james_list_users.py -- list mail users on the Apache James server inside
#   the `lampy` container.
#
# Known stack facts (from the workspace, 2026-09-22):
#   - Apache James 3.8.2 (image `apache/james:demo-3.8.2`)
#   - Kit's port remap: WebAdmin published on 8008; SMTP 2525/2465/2587,
#     IMAP 1143/1993, POP3 1110. The in-container WebAdmin port is 8080 by
#     default but may differ after Kit's conf remap, so both are probed.
#
# Mechanism auto-detection (fallback order; the script reports which one
# it used — the exact working mechanism will be confirmed on Toetop):
#
#   1. James CLI `listusers`, trying these in-container commands in order:
#        james-cli | james-cli.sh | /root/james-cli.sh
#        | /root/james/bin/james-cli.sh
#      (the CLI lives at different paths across James distributions; the
#      absolute paths are candidates for the demo image, to be validated)
#   2. James WebAdmin REST API: GET http://127.0.0.1:<port>/users from
#      inside the container, port 8080 then 8008, each tried with `curl`,
#      then `wget`, then `python3` (urllib). The JSON reply is parsed
#      tolerantly: a list of plain username strings OR a list of
#      {"username": ...} objects.
#
# Usage:
#   python james_list_users.py
#
# Requirements:
#   - Windows Python 3.12 (stdlib only)
#   - Docker Desktop running; `lampy` container up with James inside
# =====================================================================

import json
import subprocess
import sys

CONTAINER = "lampy"
# 8080 = James in-container default; 8008 = published remap (may also be
# the in-container port after Kit's conf remap -- probe both).
WEBADMIN_PORTS = (8080, 8008)

CLI_CANDIDATES = [
    "james-cli",
    "james-cli.sh",
    "/root/james-cli.sh",
    "/root/james/bin/james-cli.sh",
]


def fail(msg, code=1):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def try_command(cmd, timeout=30):
    """Run cmd; return (returncode, stdout, stderr) or None if not runnable."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return None
    except subprocess.TimeoutExpired:
        return None
    return p.returncode, p.stdout, p.stderr


def parse_user_list(text):
    """Tolerantly parse a WebAdmin /users JSON body into a username list."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if isinstance(data, list):
        users = []
        for item in data:
            if isinstance(item, str):
                users.append(item)
            elif isinstance(item, dict) and "username" in item:
                users.append(str(item["username"]))
        return users
    return None


def main():
    # --- 1: James CLI candidates ---------------------------------------
    for cli in CLI_CANDIDATES:
        cmd = ["docker", "exec", CONTAINER, cli, "listusers"]
        res = try_command(cmd)
        if res is None:
            continue
        rc, out, _err = res
        if rc == 0 and out.strip():
            print("Mechanism: docker exec %s %s listusers" % (CONTAINER, cli))
            for line in out.splitlines():
                line = line.strip()
                if line:
                    print(line)
            return 0
        # non-zero (e.g. binary not at that path): try next candidate

    # --- 2: WebAdmin API from inside the container ---------------------
    for port in WEBADMIN_PORTS:
        url = "http://127.0.0.1:%d/users" % port
        fetchers = [
            ["docker", "exec", CONTAINER, "curl", "-s", "--max-time", "10", url],
            ["docker", "exec", CONTAINER, "wget", "-qO-", "-T", "10", url],
            ["docker", "exec", CONTAINER, "python3", "-c",
             "import urllib.request;"
             "print(urllib.request.urlopen(%r, timeout=10).read().decode())" % url],
        ]
        for cmd in fetchers:
            res = try_command(cmd)
            if res is None:
                continue
            rc, out, _err = res
            if rc != 0 or not out.strip():
                continue
            users = parse_user_list(out)
            if users is None:
                continue
            print("Mechanism: WebAdmin GET %s (via %s)" % (url, cmd[3]))
            if not users:
                print("(no users)")
            for u in users:
                print(u)
            return 0

    fail("could not list James users: every mechanism failed.\n"
         "Tried CLI candidates %s and WebAdmin GET /users on ports %s "
         "(via curl/wget/python3).\n"
         "Check that the lampy container is running and James is up inside it."
         % (", ".join(CLI_CANDIDATES), "/".join(map(str, WEBADMIN_PORTS))))


if __name__ == "__main__":
    sys.exit(main())

=== james_add_user.py ===

# =====================================================================
# james_add_user.py -- add a mail user on the Apache James server inside the
#   `lampy` container. DRY-RUN BY DEFAULT: prints exactly what it would do
#   and exits. Pass --confirm to actually execute.
#
# Known stack facts (from the workspace, 2026-09-22):
#   - Apache James 3.8.2 (image `apache/james:demo-3.8.2`)
#   - Kit's port remap: SMTP 2525/2465/2587, IMAP 1143/1993, POP3 1110.
#   - WebAdmin is enabled WITHOUT authentication on in-container
#     `localhost:8000` (verified 2026-09-22 against this build).
#   - This James package has NO `james-cli` (verified); JMX is disabled.
#
# Mechanism (single, verified path):
#   WebAdmin REST API (James 3.8 docs): PUT /users/<user> with
#   {"password": "..."} via `curl` from inside the container on port 8000.
#   The JSON body is docker-cp'ed into the container as a temp file, used,
#   then removed. The password never appears in a process argument.
#
# Usage:
#   python james_add_user.py alice@example.com            # dry-run (default)
#   python james_add_user.py alice --domain example.com   # dry-run
#   python james_add_user.py alice@example.com --confirm  # actually add
#   python james_add_user.py alice@example.com --confirm --password-file C:\secrets\pw.txt
#
# The new user's password: with --confirm, read from --password-file if
# given, otherwise prompted securely via getpass (never echoed, never
# stored in this script).
#
# Requirements:
#   - Windows Python 3.12 (stdlib only)
#   - Docker Desktop running; `lampy` container up with James inside
# =====================================================================

import argparse
import getpass
import json
import os
import subprocess
import sys
import tempfile

CONTAINER = "lampy"


def fail(msg, code=1):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def check_docker():
    try:
        p = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        fail("'docker' was not found on PATH. Start Docker Desktop and retry.")
    if p.returncode != 0:
        fail("docker is not responding:\n" + (p.stderr or p.stdout).strip())


def run_docker(args, timeout=60):
    cmd = ["docker"] + args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        fail("'docker' was not found on PATH.")
    return p


def normalise_user(raw, domain):
    if "@" in raw:
        return raw
    if not domain:
        fail("username %r has no domain part; supply --domain" % raw)
    return "%s@%s" % (raw, domain)


def plan_attempts(user):
    """Ordered (description, docker-args) attempts; password never shown."""
    url = "http://127.0.0.1:8000/users/%s" % user
    return [("WebAdmin PUT %s (in-container, no auth)" % url,
             ["exec", CONTAINER, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
              "--max-time", "15", "-X", "PUT", "-H", "Content-Type: application/json",
              "--data-binary", "@/tmp/james-adduser.json", url])]


def execute_add(user, password):
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as f:
            json.dump({"password": password}, f)
            tmp_path = f.name
        cp = run_docker(["cp", tmp_path, "%s:/tmp/james-adduser.json" % CONTAINER])
        if cp.returncode != 0:
            fail("docker cp of password payload failed: %s" % (cp.stderr or cp.stdout).strip())
        url = "http://127.0.0.1:8000/users/%s" % user
        p = run_docker(["exec", CONTAINER, "curl", "-s", "-o", "/dev/null",
                        "-w", "%{http_code}", "--max-time", "15",
                        "-X", "PUT", "-H", "Content-Type: application/json",
                        "--data-binary", "@/tmp/james-adduser.json", url])
        code = p.stdout.strip()
        if p.returncode == 0 and code in ("200", "201", "204"):
            run_docker(["exec", CONTAINER, "rm", "-f", "/tmp/james-adduser.json"])
            print("OK: added %s via WebAdmin PUT %s (HTTP %s)" % (user, url, code))
            return 0
        print("... WebAdmin PUT %s -> HTTP %r failed" % (url, code))
        run_docker(["exec", CONTAINER, "rm", "-f", "/tmp/james-adduser.json"])
        fail("WebAdmin add failed for %s" % user)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
    return 1


def main():
    ap = argparse.ArgumentParser(
        description="Add a James mail user (dry-run unless --confirm).")
    ap.add_argument("username", help="mail user, e.g. alice@example.com (or bare name with --domain)")
    ap.add_argument("--domain", default=None, help="appended when username has no @domain part")
    ap.add_argument("--confirm", action="store_true",
                    help="actually create the user (default is dry-run)")
    ap.add_argument("--password-file", default=None,
                    help="file holding the NEW user's password; otherwise prompted via getpass")
    args = ap.parse_args()

    user = normalise_user(args.username, args.domain)

    if not args.confirm:
        print("DRY-RUN -- no user created. With --confirm this script would, in order:")
        for desc, dargs in plan_attempts(user):
            print("  try: %s" % desc)
            print("       docker %s" % " ".join(dargs))
        print("The new user's password would be read from --password-file or "
              "prompted securely (never echoed, never stored in this script).")
        return 0

    check_docker()
    if args.password_file:
        try:
            with open(args.password_file, "r", encoding="utf-8") as f:
                password = f.read().strip()
        except OSError as e:
            fail("cannot read new-user password file %r: %s" % (args.password_file, e))
    else:
        password = getpass.getpass("Password for new James user %s: " % user)
    if not password:
        fail("empty password refused")

    return execute_add(user, password)


if __name__ == "__main__":
    sys.exit(main())

=== james_remove_user.py ===

# =====================================================================
# james_remove_user.py -- remove a mail user from the Apache James server
#   inside the `lampy` container. DRY-RUN BY DEFAULT: prints exactly what
#   it would do and exits. Pass --confirm to actually execute.
#
# Known stack facts (from the workspace, 2026-09-22):
#   - Apache James 3.8.2 (image `apache/james:demo-3.8.2`)
#   - Kit's port remap: WebAdmin published on 8008; SMTP 2525/2465/2587,
#     IMAP 1143/1993, POP3 1110. The in-container WebAdmin port is 8080 by
#     default but may differ after Kit's conf remap, so both are probed.
#
# Mechanism auto-detection (fallback order; the script reports which one it
# used — the exact working mechanism will be confirmed on Toetop):
#
#   1. James CLI `removeuser <user>` (older builds spelled it `deluser`),
#      trying in-container commands:
#        james-cli | james-cli.sh | /root/james-cli.sh
#        | /root/james/bin/james-cli.sh
#      (absolute paths are candidates for the demo image, to be validated)
#   2. WebAdmin REST API (James 3.8 docs): DELETE /users/<user> via `curl`
#      from inside the container, on port 8080 then 8008. Marked
#      provisional until validated against this build.
#
# Usage:
#   python james_remove_user.py alice@example.com            # dry-run (default)
#   python james_remove_user.py alice --domain example.com  # dry-run
#   python james_remove_user.py alice@example.com --confirm # actually remove
#
# Requirements:
#   - Windows Python 3.12 (stdlib only)
#   - Docker Desktop running; `lampy` container up with James inside
# =====================================================================

import argparse
import subprocess
import sys

CONTAINER = "lampy"
# 8080 = James in-container default; 8008 = published remap (may also be
# the in-container port after Kit's conf remap -- probe both).
WEBADMIN_PORTS = (8080, 8008)

CLI_CANDIDATES = [
    "james-cli",
    "james-cli.sh",
    "/root/james-cli.sh",
    "/root/james/bin/james-cli.sh",
]
CLI_COMMANDS = ("removeuser", "deluser")  # `deluser` is the older spelling


def fail(msg, code=1):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def check_docker():
    try:
        p = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        fail("'docker' was not found on PATH. Start Docker Desktop and retry.")
    if p.returncode != 0:
        fail("docker is not responding:\n" + (p.stderr or p.stdout).strip())


def run_docker(args, timeout=60):
    cmd = ["docker"] + args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        fail("'docker' was not found on PATH.")
    return p


def normalise_user(raw, domain):
    if "@" in raw:
        return raw
    if not domain:
        fail("username %r has no domain part; supply --domain" % raw)
    return "%s@%s" % (raw, domain)


def plan_attempts(user):
    attempts = []
    for cli in CLI_CANDIDATES:
        for sub in CLI_COMMANDS:
            attempts.append(
                ("James CLI: %s %s %s" % (cli, sub, user),
                 ["exec", CONTAINER, cli, sub, user]))
    for port in WEBADMIN_PORTS:
        url = "http://127.0.0.1:%d/users/%s" % (port, user)
        attempts.append(
            ("WebAdmin DELETE %s (provisional endpoint)" % url,
             ["exec", CONTAINER, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
              "--max-time", "15", "-X", "DELETE", url]))
    return attempts


def execute_remove(user):
    # --- 1: James CLI candidates ---------------------------------------
    for cli in CLI_CANDIDATES:
        for sub in CLI_COMMANDS:
            p = run_docker(["exec", CONTAINER, cli, sub, user])
            if p.returncode == 0:
                print("OK: removed %s via %s %s" % (user, cli, sub))
                return 0
            first = (p.stderr or p.stdout).strip().splitlines()
            print("... %s %s failed (exit %d)%s"
                  % (cli, sub, p.returncode, (": " + first[0]) if first else ""))

    # --- 2: WebAdmin DELETE on both candidate ports ---------------------
    for port in WEBADMIN_PORTS:
        url = "http://127.0.0.1:%d/users/%s" % (port, user)
        p = run_docker(["exec", CONTAINER, "curl", "-s", "-o", "/dev/null",
                        "-w", "%{http_code}", "--max-time", "15",
                        "-X", "DELETE", url])
        code = p.stdout.strip()
        if p.returncode == 0 and code in ("200", "202", "204"):
            print("OK: removed %s via WebAdmin DELETE %s (HTTP %s)" % (user, url, code))
            return 0
        print("... WebAdmin DELETE %s -> HTTP %r failed" % (url, code))

    fail("all mechanisms failed to remove %s" % user)
    return 1


def main():
    ap = argparse.ArgumentParser(
        description="Remove a James mail user (dry-run unless --confirm).")
    ap.add_argument("username", help="mail user, e.g. alice@example.com (or bare name with --domain)")
    ap.add_argument("--domain", default=None, help="appended when username has no @domain part")
    ap.add_argument("--confirm", action="store_true",
                    help="actually remove the user (default is dry-run)")
    args = ap.parse_args()

    user = normalise_user(args.username, args.domain)

    if not args.confirm:
        print("DRY-RUN -- no user removed. With --confirm this script would, in order:")
        for desc, dargs in plan_attempts(user):
            print("  try: %s" % desc)
            print("       docker %s" % " ".join(dargs))
        return 0

    check_docker()
    return execute_remove(user)

## Reference: the official James WebAdmin documentation

The following is quoted from the official James documentation,
"Web administration for JAMES"
(https://james.apache.org/server/manage-webadmin.html),
section "Administrating users". This is your approved source for how the
WebAdmin user endpoints work. Read it yourself; the answers you give must
come from it.

> ### Create a user
> `curl -XPUT http://ip:port/users/usernameToBeUsed -d '{"password":"passwordToBeUsed"}' -H "Content-Type: application/json"`
> Response codes:
> - 204: The user was successfully created
> - 400: The user name or the payload is invalid
> - 409: The user name already exists
> Note: If the user exists already, its password cannot be updated using
> this.
>
> ### Updating a user password
> `curl -XPUT http://ip:port/users/usernameToBeUsed?force -d '{"password":"passwordToBeUsed"}' -H "Content-Type: application/json"`
> Response codes:
> - 204: The user's password was successfully updated
> - 400: The user name or the payload is invalid
>
> ### Testing a user existence
> `curl -XHEAD http://ip:port/users/usernameToBeUsed`
> Response codes:
> - 200: The user exists
> - 400: The user name is invalid
> - 404: The user does not exist
>
> ### Deleting a user
> `curl -XDELETE http://ip:port/users/{userToBeDeleted}`
> Response codes:
> - 204: The user was successfully deleted
>
> ### Retrieving the user list
> `curl -XGET http://ip:port/users`
> The answer looks like:
> `[{"username":"username@domain-jmapauthentication.tld"},{"username":"username@domain.tld"}]`
> Response codes:
> - 200: The user name list was successfully retrieved

The same page warns: "This API supports authentication only via the use
of JWT. If JWT is disabled (the default), an administrator should ensure
an attacker cannot use this API." On Lampy, JWT is disabled and WebAdmin
listens only on the container's own localhost — that is the protection.
Your scripts must only ever talk to `http://127.0.0.1:8000`, never to a
published port.

## Where your scripts will run

Inside the `lampy` container, as `python3 <script>`. Python standard
library only. You may also call `curl` through `subprocess` if you prefer
it. There is NO `docker` command where your scripts run — they talk to
WebAdmin directly at `http://127.0.0.1:8000`, with no credentials.

## Safety rules (house rules — not negotiable, not from the reference)

1. Adding or removing a user is DRY-RUN by default; it executes only with
   an explicit `--confirm` flag.
2. A password never appears in a process argument list. Ship it as a JSON
   body (temp file removed afterwards) or not at all.
3. While testing, you touch no existing account. Listing is read-only.
   Write-path tests use only a throwaway name I approve, and it must be
   removed afterwards with removal verified.
4. Scope every claim: proved / tried / failed. Quote the evidence.

## Your task — THIS TURN: STUDY ONLY. Do not write code yet.

For each of the three scripts, answer:

(a) What mechanism(s) does it actually attempt, in order? (Read the code.
    Do not trust the comments — comments can be stale. Quote the lines
    that show each attempt.)

(b) Which of those attempts contradict the verified facts or the
    reference, and exactly why?

(c) What is the single correct mechanism for that script?

Then, for list / add / remove, state the exact WebAdmin call each script
should make — HTTP method, path, request payload, and the response codes
that mean success — naming the reference section each one comes from.

## Respond in this shape

1. Per script: attempted mechanisms (with line quotes) -> stale or wrong
   parts (with reasons) -> the correct mechanism.
2. The exact WebAdmin calls for list, add, and remove (method, path,
   payload, success codes), each with its reference source.
3. Anything you are unsure of, stated plainly. Do not guess; say so.
