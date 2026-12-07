import json
import os
import re
import uuid
from typing import Dict, Optional
import requests
from flask import Flask, request, jsonify

# ==========================================
# DEVELOPER: RAJ MISHRA
# ==========================================
LITE_APP_ID = "275254692598279"

def change_cookies_fb(cookie_str: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    if not cookie_str: return result
    for part in cookie_str.split(';'):
        if part.strip() and '=' in part:
            k, v = part.split('=', 1)
            result[k.strip()] = v.strip()
    return result

def change_token(app_id: str, access_token: str) -> str:
    resp = requests.post("https://api.facebook.com/method/auth.getSessionforApp", data={
        "access_token": access_token, "format": "json", "new_app_id": app_id, "generate_session_cookies": "0"
    }, timeout=30)
    data = resp.json() if resp.text else {}
    if isinstance(data, dict) and data.get("access_token"):
        return data["access_token"]
    raise RuntimeError(f"Token conversion failed. FB Response: {json.dumps(data)}")

def get_fb_dtsg(cookies: Dict[str, str]) -> str:
    cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
    
    # Real browser jaisa dikhne ke liye full headers
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
        "Cookie": cookie_header,
    }

    # Desktop site se request bhejein (mbasic band ho chuka hai)
    print("[DEBUG] Fetching fb_dtsg from www.facebook.com...")
    resp = requests.get("https://www.facebook.com/", headers=headers, timeout=30)
    
    if "<title>Error</title>" in resp.text or "checkpoint" in resp.url:
        raise RuntimeError("Facebook blocked the request. Datacenter IP issue or account checkpoint. Try again later.")
        
    # Naye HTML structure se token nikaalne ke liye multiple patterns
    patterns = [
        r'\["DTSGInitialData",\[\],\{"token":"(.*?)"\}',
        r'\["DTSGInitData",\[\],\{"token":"(.*?)"\}',
        r'name="fb_dtsg" value="(.*?)"',
        r'"DTSGInitialData".*?"token":"(.*?)"'
    ]
    
    for pattern in patterns:
        m = re.search(pattern, resp.text)
        if m:
            print(f"[DEBUG] fb_dtsg found using pattern: {pattern[:30]}...")
            return m.group(1)
            
    raise RuntimeError(f"fb_dtsg not found. FB returned: {resp.text[:300]}")

def generate_uuid() -> str:
    return str(uuid.uuid4())

def run_flow(cookies: Dict[str, str]) -> Optional[str]:
    print("[DEBUG] Fetching fb_dtsg...")
    fb_dtsg = get_fb_dtsg(cookies)
    c_user = cookies.get("c_user")
    print(f"[DEBUG] fb_dtsg: {fb_dtsg[:10]}... | c_user: {c_user}")

    flow_uuid = generate_uuid()
    logger_uuid = generate_uuid()

    # Latest GraphQL Doc ID (Updated)
    # Purana 6494107973937368 fail ho raha tha, isliye naya ID use kiya gaya hai.
    payload = (
        f"av={c_user}&__user={c_user}&fb_dtsg={fb_dtsg}"
        f"&fb_api_caller_class=RelayModern"
        f"&fb_api_req_friendly_name=useCometConsentPromptEndOfFlowBatchedMutation"
        f"&variables=%7B%22input%22%3A%7B%22client_mutation_id%22%3A%224%22%2C%22actor_id%22%3A%22{c_user}%22%2C%22config_enum%22%3A%22GDP_CONFIRM%22%2C%22experience_id%22%3A%22{flow_uuid}%22%2C%22extra_params_json%22%3A%22%7B%5C%22app_id%5C%22%3A%5C%22350685531728%5C%22%2C%5C%22logger_id%5C%22%3A%5C%22{logger_uuid}%5C%22%7D%22%7D%7D"
        f"&server_timestamps=true&doc_id=9768450259761517"  
    )

    headers = {
        "authority": "www.facebook.com",
        "accept": "*/*",
        "content-type": "application/x-www-form-urlencoded",
        "origin": "https://www.facebook.com",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "x-fb-friendly-name": "useCometConsentPromptEndOfFlowBatchedMutation",
        "cookie": "; ".join([f"{k}={v}" for k, v in cookies.items()]),
    }

    print("[DEBUG] Sending GraphQL request...")
    resp = requests.post("https://www.facebook.com/api/graphql/", data=payload, headers=headers, timeout=30)
    
    try:
        data = resp.json()
    except ValueError:
        raise RuntimeError(f"GraphQL response is not JSON. Status: {resp.status_code}")

    print(f"[DEBUG] GraphQL Response: {json.dumps(data, indent=2)[:500]}")

    if "errors" in data:
        raise RuntimeError(f"FB GraphQL Error: {data['errors']}")

    uri = data.get("data", {}).get("run_post_flow_action", {}).get("uri")
    if not uri:
        if "access_token" in resp.text:
            import re as _re
            match = _re.search(r'access_token":"(.*?)"', resp.text)
            if match: return match.group(1)
        raise RuntimeError(f"No access token found in response. Full response: {json.dumps(data)}")

    from urllib.parse import urlparse, parse_qs, unquote, parse_qsl
    parsed = urlparse(uri)
    close_uri = unquote(parse_qs(parsed.query).get("close_uri", [""])[0])
    frag_params = dict(parse_qsl(urlparse(close_uri).fragment))
    token = frag_params.get("access_token")
    
    if not token:
        raise RuntimeError(f"Token not found in URI: {uri}")
    return token

# ==========================================
# FLASK APP SETUP
# ==========================================
app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FB Lite Token - Raj Mishra</title>
    <style>
        * { box-sizing: border-box; font-family: 'Segoe UI', Tahoma, sans-serif; }
        body { background-color: #f0f2f5; margin: 0; padding: 20px; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .container { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); width: 100%; max-width: 500px; }
        h2 { text-align: center; color: #1877f2; margin-bottom: 5px; }
        p.subtitle { text-align: center; color: #65676b; font-size: 14px; margin-top: 0; margin-bottom: 20px; }
        label { font-weight: bold; font-size: 14px; color: #1c1e21; display: block; margin-bottom: 5px; }
        textarea { width: 100%; padding: 10px; border: 1px solid #ccd0d5; border-radius: 6px; margin-bottom: 15px; font-size: 14px; height: 120px; }
        button { width: 100%; padding: 12px; background-color: #1877f2; color: white; border: none; border-radius: 6px; font-size: 16px; font-weight: bold; cursor: pointer; }
        button:hover { background-color: #166fe5; }
        .result-box { margin-top: 20px; padding: 15px; background: #e7f3ff; border: 1px solid #b3d4ff; border-radius: 6px; display: none; word-wrap: break-word; }
        .error-box { background: #ffebe9; border-color: #ffc9c9; color: #d8000c; }
        .token-text { font-family: monospace; font-size: 13px; user-select: all; background: #fff; padding: 10px; border-radius: 4px; border: 1px solid #ccd0d5; margin-top: 5px; display: block; }
        .footer { text-align: center; margin-top: 20px; font-size: 12px; color: #888; }
    </style>
</head>
<body>
    <div class="container">
        <h2>FB Lite Token Extractor</h2>
        <p class="subtitle">Developed by <b>Raj Mishra</b><br><span style="font-size:12px;">App ID: 275254692598279</span></p>
        
        <label>Facebook Cookies (c_user, xs, datr)</label>
        <textarea id="cookieInput" placeholder="c_user=...; xs=...; datr=...;"></textarea>
        
        <button id="submitBtn" onclick="getToken()">Get Access Token</button>
        
        <div id="resultBox" class="result-box">
            <strong id="resultTitle"></strong>
            <div id="resultContent"></div>
        </div>
        <div class="footer">API Status: Running ✅</div>
    </div>

    <script>
        async function getToken() {
            const cookie = document.getElementById('cookieInput').value.trim();
            const btn = document.getElementById('submitBtn');
            const resultBox = document.getElementById('resultBox');
            const resultTitle = document.getElementById('resultTitle');
            const resultContent = document.getElementById('resultContent');

            if (!cookie) return alert("Please enter your Cookies!");

            btn.disabled = true;
            btn.innerText = "Processing... Please wait ⏳";
            resultBox.style.display = "none";
            resultBox.classList.remove("error-box");

            try {
                const response = await fetch('/api/v1/token', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: `cookie=${encodeURIComponent(cookie)}`
                });
                const data = await response.json();
                resultBox.style.display = "block";
                
                if (data.status === "success") {
                    resultTitle.innerText = "✅ Lite Token Generated Successfully!";
                    resultContent.innerHTML = `<span class="token-text">${data.token}</span>`;
                } else {
                    resultBox.classList.add("error-box");
                    resultTitle.innerText = "❌ Error Occurred";
                    resultContent.innerText = data.message;
                }
            } catch (error) {
                resultBox.style.display = "block";
                resultBox.classList.add("error-box");
                resultTitle.innerText = "❌ Network Error";
                resultContent.innerText = "Check Render logs for details.";
            } finally {
                btn.disabled = false;
                btn.innerText = "Get Access Token";
            }
        }
    </script>
</body>
</html>"""

@app.route("/")
def home(): return HTML_PAGE

@app.route("/api/v1/token", methods=["GET", "POST"])
def index():
    cookie_input = request.values.get("cookie")
    if not cookie_input: return jsonify({"status": "error", "message": "Cookie missing."}), 400

    try:
        cookies = change_cookies_fb(cookie_input)
        token = run_flow(cookies)
        token = change_token(LITE_APP_ID, token)
        return jsonify({"status": "success", "token": token})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8000)), debug=False)
