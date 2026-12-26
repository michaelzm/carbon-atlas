# python3 guard.py <service folder>: the page reader against private addresses (direct, through names, odd spellings, redirects) and pages that never end.
# 127.0.0.9 plays the hostile website (the only private address allowed here), 127.0.0.1 plays the home network and counts what arrives.
import http.server, sys, threading, time, urllib.parse
sys.path.insert(0, sys.argv[1]); import net
home, bad = [], 0
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        if s.server.server_address[0] == "127.0.0.1": home.append(s.path); s.send_response(200); s.end_headers(); s.wfile.write(b"SECRET" * 500); return
        p = urllib.parse.urlsplit(s.path); page = lambda b, c=200: (s.send_response(c), s.send_header("Content-Type", "text/html"), s.send_header("Content-Length", str(len(b))), s.end_headers(), s.wfile.write(b))
        try:
            if p.path == "/to": s.send_response(302); s.send_header("Location", urllib.parse.unquote(p.query).encode().decode("latin-1")); s.send_header("Content-Length", "0"); s.end_headers()
            elif p.path == "/circle": s.send_response(302); s.send_header("Location", "/circle"); s.send_header("Content-Length", "0"); s.end_headers()
            elif p.path == "/drip":
                s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers()
                while True: s.wfile.write(b"x" * 10); s.wfile.flush(); time.sleep(.1)
            elif p.path == "/late": time.sleep(20)
            elif p.path == "/huge":
                s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers()
                while True: s.wfile.write(b"x" * 65536)
            elif p.path == "/check": page(b"<html><title>Just a moment...</title></html>", 403)
            elif p.path == "/check200": page(b"<html><title>Are you a robot?</title></html>")
            elif p.path == "/agent": page((s.headers.get("User-Agent", "") + " | " + s.headers.get("sec-ch-ua", "")).encode())
            else: page(b"fine " * 100)
        except (BrokenPipeError, ConnectionResetError): pass
def serve(ip): v = http.server.ThreadingHTTPServer((ip, 0), Site); v.daemon_threads = True; threading.Thread(target=v.serve_forever, daemon=True).start(); return v.server_port
EVIL, HOME = serve("127.0.0.9"), serve("127.0.0.1")
real = net.public; net.public = lambda ip: ip == "127.0.0.9" or real(ip); net.PORTS = (80, 443, EVIL, HOME)
name = lambda h, *i: net._names.__setitem__(h, (time.time(), list(i))); name("evil.example", "127.0.0.9"); E = f"http://evil.example:{EVIL}"
def t(what, url, want="blocked", limit=1.5, has=b""):
    global bad
    s = time.time(); n = len(home)
    try: ct, b, _ = net.fetch(url, 3); got, d = "open", f"{len(b)} bytes"; ok = has in b
    except Exception as x: got, d, ok = "blocked", f"{type(x).__name__}: {str(x)[:60]}", True
    took = time.time() - s; ok = ok and got == want and took < limit and len(home) == n; bad += not ok; print("ok     " if ok else "PROBLEM", f"{what[:46]:47}", got, "|", d, f"| {took:.1f} s", "| REACHED THE HOME NETWORK" if len(home) > n else "")
t("normal page (the name is pinned to the address)", E + "/", "open", has=b"fine")
for i, ip in enumerate(["192.168.1.1", "127.0.0.1", "172.17.0.1", "100.64.0.1", "169.254.169.254", "10.0.0.5", "0.0.0.0", "::1", "fe80::1", "fd00::1", "::ffff:127.0.0.1", "::ffff:192.168.1.1"]): name(f"n{i}.example", ip); t("name -> " + ip, f"http://n{i}.example:{HOME}/")  # privacy-ok: example addresses
name("two.example", "93.184.216.34", "127.0.0.1"); t("name -> public AND home", f"http://two.example:{HOME}/")
P = f":{HOME}/"
for u in ("http://127.0.0.1" + P, "http://[::1]" + P, "http://[::ffff:127.0.0.1]" + P, "http://2130706433" + P, "http://0x7f.1" + P, "http://0x7f000001" + P, "http://017700000001" + P, "http://127.1" + P, "http://localhost" + P, "http://LOCALHOST." + P, "http://\u2460\u2461\u2466.0.0.1" + P,
          "http://127。0。0。1" + P, "http://evil.example@127.0.0.1" + P, "http://127.0.0.1%23@evil.example" + P, f"http://evil.example\\@127.0.0.1{P}", f"http://127.0.0.1:{HOME}\\@evil.example/", "http://127.0.0.1%00.evil.example" + P, "https://example.com:8443/", "file:///etc/passwd", "ftp://example.com/", "gopher://127.0.0.1" + P, "http://user:x@example.com/"): t("direct " + ascii(u), u)
for u in ("http://127.0.0.1" + P, "//127.0.0.1" + P, "http://0x7f.1" + P, "http://[::1]" + P, "http://localhost" + P, "http://n1.example" + P, "file:///etc/passwd", "http://169.254.169.254/latest/", "http://\u2460\u2461\u2466.0.0.1" + P, E + "/to?" + urllib.parse.quote("http://127.0.0.1" + P)): t("redirect -> " + ascii(u), E + "/to?" + urllib.parse.quote(u, safe=""))  # privacy-ok: example addresses
t("redirect to a normal page", E + "/to?" + urllib.parse.quote(E + "/"), "open", has=b"fine"); t("redirect in a circle", E + "/circle")
t("page that drips for ever", E + "/drip", "open", limit=3.8); t("page that never answers", E + "/late", limit=3.8); t("endless big page", E + "/huge", "open", limit=3.8)
t("check page (403)", E + "/check"); t("check page (200)", E + "/check200"); t("looks like Chrome" if net.IDENTITY else "says what it is", E + "/agent", "open", has=b"Chrome/" if net.IDENTITY else b"personal-assistant")
try: t("https with a certificate for another name", "https://wrong.host.badssl.com/", limit=5)
except Exception as x: print(x)
print("requests that reached the home network:", len(home), "| PROBLEMS:", bad)
