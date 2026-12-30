"""Stand-ins for the services Rustrak calls: GitHub's API, a chat webhook, a
pager, and the shops the uptime monitors watch. One process, state in /data."""
import hashlib, hmac, json, os, subprocess, threading, time, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = "/data/state.json"
KEY = "/data/app.pem"
LOCK = threading.Lock()
APP = {"id": 4242, "slug": "rustrak-live", "client_id": "Iv1.standin", "client_secret": "standin-secret", "webhook_secret": "standin-webhook",
       "html_url": "https://github.com/apps/rustrak-live", "owner": {"login": "northwind-shop"}}
REPOS = ["northwind-shop/storefront", "northwind-shop/checkout-api", "northwind-shop/mobile", "lumen-labs/insights"]
PEOPLE = ["ava-north", "ben-okafor", "chloe-d", "dmitri-v", "emi-sato", "farid-k"]
db = {"issues": {}, "comments": [], "hooks": []}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save():
    with open(STATE + ".new", "w") as f:
        json.dump(db, f)
    os.replace(STATE + ".new", STATE)


def repo_json(name):
    return {"id": 9000 + REPOS.index(name), "full_name": name, "name": name.split("/")[1], "private": name.endswith("api"), "default_branch": "main",
            "html_url": f"https://github.com/{name}", "archived": False, "has_issues": True}


def hook(event, payload):
    """What GitHub does a moment after somebody changed something there."""
    def send():
        time.sleep(1)
        body = json.dumps({"installation": {"id": 77}, "sender": {"login": "ava-north"}, **payload}).encode()
        sig = "sha256=" + hmac.new(APP["webhook_secret"].encode(), body, hashlib.sha256).hexdigest()
        req = urllib.request.Request(os.environ.get("RUSTRAK", "http://server:8080") + "/api/github/webhook", body, {
            "Content-Type": "application/json", "X-GitHub-Event": event, "X-GitHub-Delivery": str(uuid.uuid4()), "X-Hub-Signature-256": sig})
        try:
            print("hook", event, urllib.request.urlopen(req, timeout=10).status)
        except Exception as e:
            print("hook", event, e)
    threading.Thread(target=send, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def answer(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do(self):
        size = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(size) if size else b""
        path = self.path.split("?")[0]
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {}
        with LOCK:
            self.route(path, body)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = do

    def route(self, path, body):
        p = path.strip("/").split("/")
        # Chat and pager webhooks
        if p[0] in ("hook", "services", "page"):
            print(self.command, path, json.dumps(body)[:200])
            return self.answer(200, b"ok", "text/plain") if p[0] != "page" else self.answer(202, {"status": "accepted", "dedup_key": str(uuid.uuid4())})
        # The shops
        if p[0] == "health":
            return self.answer(200, {"status": "ok", "queue": 3, "region": "eu"})
        if p[0] == "flaky":
            down = int(time.time() / 60) % 12 in (3, 4, 5)
            return self.answer(503 if down else 200, {"status": "down" if down else "ok"})
        if p[0] == "slow":
            time.sleep(0.4)
            return self.answer(200, b"<html>shop</html>", "text/html")
        # GitHub
        if p[0] == "app-manifests":
            return self.answer(201, {**APP, "pem": open(KEY).read()})
        if p[:2] == ["app", "installations"] and p[-1] == "access_tokens":
            return self.answer(201, {"token": "ghs_standin", "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")})
        if p[:2] == ["app", "installations"]:
            return self.answer(200, {"id": int(p[2]), "account": {"login": "northwind-shop", "type": "Organization"}})
        if path == "/installation/repositories":
            return self.answer(200, {"total_count": len(REPOS), "repositories": [repo_json(r) for r in REPOS]})
        if p[0] == "repos" and "/".join(p[1:3]) in REPOS:
            repo = "/".join(p[1:3])
            rest = p[3:]
            issues = db["issues"].setdefault(repo, [])
            if not rest:
                return self.answer(200, repo_json(repo))
            if rest == ["installation"]:
                return self.answer(200, {"id": 77})
            if rest == ["assignees"]:
                return self.answer(200, [{"login": x} for x in PEOPLE])
            if rest[0] == "contents":
                if rest[1:] == [".github", "CODEOWNERS"]:
                    return self.answer(200, b"* @ava-north\n/src/checkout/ @ben-okafor\n/src/cart/ @chloe-d\n", "text/plain")
                return self.answer(404, {"message": "Not Found"})
            if rest == ["issues"] and self.command == "POST":
                n = len(issues) + 1
                item = {"id": 100000 + n, "number": n, "title": body.get("title"), "body": body.get("body"), "state": "open", "labels": [{"name": x} for x in body.get("labels", [])],
                        "assignees": [{"login": x} for x in body.get("assignees", [])], "html_url": f"https://github.com/{repo}/issues/{n}", "created_at": now(), "updated_at": now()}
                issues.append(item)
                save()
                return self.answer(201, item)
            if rest == ["issues"]:
                return self.answer(200, issues[::-1][:100])
            if rest[0] == "issues" and rest[1].isdigit() and 0 < int(rest[1]) <= len(issues):
                item = issues[int(rest[1]) - 1]
                if len(rest) == 3 and rest[2] == "comments":
                    db["comments"].append([repo, rest[1], body.get("body")])
                    save()
                    return self.answer(201, {"id": len(db["comments"]), "body": body.get("body")})
                if self.command == "PATCH":
                    item.update({k: v for k, v in body.items() if k in ("state", "state_reason", "title", "body")}, updated_at=now())
                    if "assignees" in body:
                        item["assignees"] = [{"login": x} for x in body["assignees"]]
                    save()
                return self.answer(200, item)
            return self.answer(404, {"message": "Not Found"})
        # What a person does on GitHub's own pages: /web/OWNER/REPO/issues/N/{close,reopen,comment} and /web/OWNER/REPO/push
        if p[0] == "web" and self.command == "POST":
            repo = "/".join(p[1:3])
            who = body.get("who", "ava-north")
            base = {"repository": {**repo_json(repo)}, "sender": {"login": who}}
            if p[3] == "push":
                sha = hashlib.sha1(str(time.time()).encode()).hexdigest()
                commit = {"id": sha, "message": body.get("message", "Fix"), "timestamp": now(), "url": f"https://github.com/{repo}/commit/{sha}",
                          "author": {"name": who, "email": who + "@example.com", "username": who}, "added": [], "modified": body.get("files", ["src/app.js"]), "removed": []}
                hook("push", {**base, "ref": "refs/heads/main", "after": sha, "commits": [commit], "head_commit": commit})
                return self.answer(200, {"sha": sha})
            issues = db["issues"].get(repo, [])
            n = int(p[4])
            if n > len(issues):
                return self.answer(404, {"message": "Not Found"})
            item = issues[n - 1]
            if p[5] == "comment":
                hook("issue_comment", {**base, "action": "created", "issue": item, "comment": {"id": int(time.time()), "body": body.get("body", "Looking"), "user": {"login": who},
                     "html_url": item["html_url"] + "#c1", "created_at": now()}})
            else:
                item["state"] = "closed" if p[5] == "close" else "open"
                save()
                hook("issues", {**base, "action": "closed" if p[5] == "close" else "reopened", "issue": item})
            return self.answer(200, item)
        return self.answer(404, {"message": "Not Found"})


os.makedirs("/data", exist_ok=True)
if not os.path.exists(KEY):
    subprocess.run(["openssl", "genrsa", "-traditional", "-out", KEY, "2048"], check=True, stderr=subprocess.DEVNULL)
if os.path.exists(STATE):
    db = json.load(open(STATE))
print("outside is up")
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
