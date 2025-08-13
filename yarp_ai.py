import os
import json
import requests
import yarp
import signal
import sys

API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_KEY") or ""
API_BASE = (os.getenv("OPENAI_API_BASE") or "https://api.openai.com/v1").rstrip("/")
LLM_URL = os.getenv("LLM_URL") or f"{API_BASE}/chat/completions"
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
try:
    TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
except ValueError:
    TEMPERATURE = 0.3
try:
    TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))
except ValueError:
    TIMEOUT = 120

HEADERS = {
    "Authorization": f"Bearer {API_KEY}" if API_KEY else "",
    "Content-Type": "application/json",
}

yarp.Network.init()
rpc = yarp.Port()
if not rpc.open("/ai/chat:rpc"):
    sys.exit(1)

req = yarp.Bottle()
rep = yarp.Bottle()

_shutting_down = False
def _shutdown(signum, frame):
    global _shutting_down
    _shutting_down = True
    try:
        rpc.close()
    finally:
        yarp.Network.fini()
        sys.exit(0)

signal.signal(signal.SIGINT, _shutdown)
signal.signal(signal.SIGTERM, _shutdown)

def call_llm(prompt: str) -> str:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": TEMPERATURE,
    }
    r = requests.post(LLM_URL, headers=HEADERS, json=payload, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    try:
        return data["choices"][0]["message"]["content"]
    except Exception:
        return json.dumps(data, ensure_ascii=False)

while not _shutting_down:
    if not rpc.read(req, True):
        continue
    try:
        prompt = req.get(0).asString()
    except Exception:
        prompt = ""
    if not prompt:
        out = "[error] Empty request"
    else:
        try:
            out = call_llm(prompt)
        except requests.HTTPError as e:
            body = ""
            try:
                body = e.response.text[:500]
            except Exception:
                pass
            out = f"[http_error] {e} {body}"
        except Exception as e:
            out = f"[llm_error] {e}"
    rep.clear()
    rep.addString(out)
    rpc.reply(rep)
