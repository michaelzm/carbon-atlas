"""Reading public web pages fast and safely.

Names are looked up over DNS-over-HTTPS on one open connection: many home routers drop part of the lookups when 20 new names come at once,
and every lost one costs 4-5 seconds. Only public addresses on port 80/443 are contacted: the name is looked up and checked here, and curl
is told to use exactly that address, also after every redirect.

To websites the reader looks like an ordinary Chrome (the owner's choice, IDENTITY=chrome). A Chrome label alone makes it worse, sites compare it
with the way the connection is set up; curl_cffi does both alike. A page that asks for a check (CAPTCHA) or still refuses is left alone."""
import ipaddress, os, re, socket, time, urllib.parse
import httpx
from curl_cffi import CurlOpt, requests

IDENTITY = os.environ.get("IDENTITY", "chrome")                          # empty = say honestly that this is an assistant
PLAIN = "Mozilla/5.0 (compatible; personal-assistant/1.0)"
MAX_BYTES, MAX_PDF = 4_000_000, 30_000_000                               # half a web page is still useful, half a PDF cannot be opened
PORTS = (80, 443)
CHECK = re.compile(rb"(?i)<title>\s*(?:just a moment|attention required|access denied|robot or human|are you a robot)|captcha-delivery\.com|px-captcha|cf-challenge|verify(?:ing)? (?:that )?you are (?:a )?human|enable javascript and cookies to continue")
DOH = "https://1.1.1.1/dns-query"
_doh = httpx.Client(timeout=1.5, trust_env=False, headers={"Accept": "application/dns-json"}, limits=httpx.Limits(max_connections=16, max_keepalive_connections=16, keepalive_expiry=60))
_names: dict[str, tuple[float, list[str]]] = {}


def lookup(host: str) -> list[str]:
    try: return [str(ipaddress.ip_address(host.strip("[]")))]
    except ValueError: pass
    hit = _names.get(host)
    if hit and time.time() - hit[0] < 600: return hit[1]
    ips = []
    for _ in range(2):
        try:
            ips = [a["data"] for a in _doh.get(DOH, params={"name": host, "type": "A"}).json().get("Answer", []) if a.get("type") == 1]; break
        except Exception: continue                                       # lost: ask once more, then the system
    if not ips:
        try: ips = sorted({a[4][0].split("%")[0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}, key=lambda i: ":" in i)
        except OSError as x: raise ValueError(f"name not found: {x}")
    if len(_names) > 5000: _names.clear()
    _names[host] = (time.time(), ips); return ips


def public(ip: str) -> bool:
    return ipaddress.ip_address(ip).is_global


def target(url: str) -> tuple[str, str, int, str]:
    """(address to load, host, port, IP to connect to). curl understands spellings of addresses that Python does not (0x7f.1, 2130706433, letters that
    become digits), so only plain names and real IP addresses get through, and curl never looks up a name itself."""
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password: raise ValueError("address not allowed")
    try: host = p.hostname if ":" in p.hostname else p.hostname.encode("idna").decode().lower().rstrip(".")
    except UnicodeError: raise ValueError("address not allowed")
    try: ipaddress.ip_address(host)
    except ValueError:
        if not re.fullmatch(r"[a-z0-9_-]+(\.[a-z0-9_-]+)*\.[a-z][a-z0-9-]*", host): raise ValueError("address not allowed")
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in PORTS: raise ValueError("port not allowed")
    ips = lookup(host)
    if not ips or not all(public(i) for i in ips): raise ValueError("address is not public")
    name = f"[{host}]" if ":" in host else host
    return urllib.parse.urlunsplit((p.scheme, name if port in (80, 443) else f"{name}:{port}", urllib.parse.quote(p.path or "/", safe="/%:@!$&'()*+,;=~-._"), urllib.parse.quote(p.query, safe="/%:@!$&'()*+,;=~-._?[]"), "")), host, port, ips[0]


def get(s: requests.Session, url: str, host: str, port: int, ip: str, left: float):
    s.curl_options = {CurlOpt.RESOLVE: [f"{host}:{port}:{f'[{ip}]' if ':' in ip else ip}"], CurlOpt.PROTOCOLS_STR: "http,https",
                      CurlOpt.CONNECTTIMEOUT_MS: int(min(2.5, left) * 1000), CurlOpt.TIMEOUT_MS: int(left * 1000) + 50}     # hard limit; the timeout below only notices slow pages after a while
    r = s.get(url, allow_redirects=False, stream=True, timeout=(min(2.5, left), left))
    if r.primary_ip and ipaddress.ip_address(r.primary_ip) != ipaddress.ip_address(ip): r.close(); raise ValueError("address changed")
    return r


def fetch(url: str, wait: float = 5.0) -> tuple[str, bytes, str]:
    """(content type, bytes, final address); raises on anything but a page."""
    end = time.time() + wait; own = {} if IDENTITY else {"User-Agent": PLAIN}
    with requests.Session(impersonate=IDENTITY or None, trust_env=False, headers={"Accept-Language": "de-DE,de;q=0.9,en;q=0.8", **own}) as s:
        for _ in range(6):
            go = target(url); left = end - time.time()
            if left <= 0: raise ValueError("too slow")
            r = get(s, *go, left)
            try:
                if r.status_code in (301, 302, 303, 307, 308): url = urllib.parse.urljoin(url, r.headers.get("location", "")); continue
                ct = r.headers.get("content-type", ""); b = bytearray(); most = MAX_PDF if "pdf" in ct else MAX_BYTES
                try:
                    for x in r.iter_content():                           # piece by piece as it arrives, so that a page that drips meets the clock
                        b += x
                        if len(b) > most or time.time() > end or r.status_code != 200: break
                except requests.exceptions.RequestException:
                    if "pdf" in ct or len(b) < 2000: raise ValueError("too slow")
                if CHECK.search(bytes(b[:20000])) and len(b) < 200_000: raise ValueError("the site asks for a check (CAPTCHA)")
                if r.status_code != 200: raise ValueError(f"HTTP {r.status_code} from origin")
                return ct, bytes(b), url
            finally: r.close()
    raise ValueError("too many redirects")
