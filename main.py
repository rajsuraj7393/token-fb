import json
import os
from typing import Dict, Optional
import requests
from flask import Flask, request, jsonify

# ==========================================
# DEVELOPER: RAJ MISHRA
# ==========================================
LITE_APP_ID = "275254692598279"

# ⚠️ Render IP block ho chuka hai, isliye proxy zaroori hai
# Aap yahan apna residential proxy URL daalein (e.g., "http://user:pass@ip:port")
PROXY_URL = os.getenv("PROXY_URL", None) 

def change_cookies_fb(cookie_str: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    if not cookie_str: return result
    for part in cookie_str.split(';'):
        if part.strip() and '=' in part:
            k, v = part.split('=', 1)
            result[k.strip()] = v.strip()
    return result

def get_lite_token_via_session(cookies: Dict[str, str]) -> str:
    """Direct getSessionforApp method se token nikalne ki koshish"""
    cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
    
    # 1. Ek dummy token ki zaroorat hoti hai (aam taur par EAAB ya EAAD se start hota hai)
    # Hum cookies se ek temporary token nikalne ki koshish karenge
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Cookie": cookie_header
    }
    
    proxies = None
    if PROXY_URL:
        proxies = {"http": PROXY_URL, "https": PROXY_URL}

    # Step 1: GraphQL bypass karke seedha OAuth dialog se token nikalne ki koshish
    # (Agar account active hai toh yeh kaam karega)
    try:
        # Purana OAuth endpoint abhi bhi kaam karta hai agar request sahi ho
        resp = requests.get(
            "https://www.facebook.com/v2.3/dialog/oauth",
            params={"redirect_uri": "fbconnect://success", "response_type": "token,code", "client_id": "356275264482347"},
            headers=headers, proxies=proxies, timeout=30
        )
        
        # Agar HTML page mila, toh usme se token nikaalein
        if "access_token=" in resp.text:
            import re
            match = re.search(r'access_token=([^&"]+)', resp.text)
            if match:
                return match.group(1)
                
    except Exception as e:
        print(f"[DEBUG] OAuth fallback failed: {e}")

    # Step 2: Agar OAuth fail ho, toh getSessionforApp ke liye dummy token use karein
    # (Yeh tab kaam karta hai jab account ka koi token pehle se ho)
    raise RuntimeError("Token generation failed. Facebook API is heavily restricted on datacenter IPs. Please configure PROXY_URL.")

def change_token(app_id: str, access_token: str) -> str:
    proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
    resp = requests.post("https://api.facebook.com/method/auth.getSessionforApp", data={
        "access_token": access_token, "format": "json", "new_app_id": app_id, "generate_session_cookies": "0"
    }, proxies=proxies, timeout=30)
    
    data = resp.json() if resp.text else {}
    if isinstance(data, dict) and data.get("access_token"):
        return data["access_token"]
    raise RuntimeError(f"Token conversion failed. FB Response: {json.dumps(data)}")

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
        body { background-color: #f0f2f5; margin: 0; padding: 20px; font-family: sans-serif; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .container { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); width: 100%; max-width: 500px; }
        h2 { text-align: center; color: #1877f2; }
        p.subtitle { text-align: center; color: #65676b; font-size: 14px; margin-bottom: 20px; }
        label { font-weight: bold; font-size: 14px; display: block; margin-bottom: 5px; }
        textarea { width: 100%; padding: 10px; border: 1px solid #ccd0d5; border-radius: 6px; margin-bottom: 15px; height: 120px; }
        button { width: 100%; padding: 12px; background-color: #1877f2; color: white; border: none; border-radius: 6px; font-size: 16px; cursor: pointer; }
        .result-box { margin-top: 20px; padding: 15px; background: #e7f3ff; border: 1px solid #b3d4ff; border-radius: 6px; display: none; word-wrap: break-word; }
        .error-box { background: #ffebe9; border-color: #ffc9c9; color: #d8000c; }
        .token-text { font-family: monospace; font-size: 13px; background: #fff; padding: 10px; border-radius: 4px; display: block; margin-top: 5px; }
    </style>
</head>
<body>
    <div class="container">
        <h2>FB Lite Token Extractor</h2>
        <p class="subtitle">Developed by <b>Raj Mishra</b><br>App ID: 275254692598279</p>
        
        <label>Facebook Cookies (c_user, xs, datr)</label>
        <textarea id="cookieInput" placeholder="c_user=...; xs=...; datr=...;"></textarea>
        
        <button id="submitBtn" onclick="getToken()">Get Access Token</button>
        
        <div id="resultBox" class="result-box">
            <strong id="resultTitle"></strong>
            <div id="resultContent"></div>
        </div>
    </div>

    <script>
        async function getToken() {
            const cookie = document.getElementById('cookieInput').value.trim();
            const btn = document.getElementById('submitBtn');
            const resultBox = document.getElementById('resultBox');
            const resultTitle = document.getElementById('resultTitle');
            const resultContent = document.getElementById('resultContent');

            if (!cookie) return alert("Please enter Cookies!");

            btn.disabled = true;
            btn.innerText = "Processing...";
            resultBox.style.display = "none";

            try {
                const response = await fetch('/api/v1/token', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: `cookie=${encodeURIComponent(cookie)}`
                });
                const data = await response.json();
                resultBox.style.display = "block";
                
                if (data.status === "success") {
                    resultTitle.innerText = "✅ Token Generated!";
                    resultContent.innerHTML = `<span class="token-text">${data.token}</span>`;
                } else {
                    resultBox.classList.add("error-box");
                    resultTitle.innerText = "❌ Error";
                    resultContent.innerText = data.message;
                }
            } catch (error) {
                resultBox.style.display = "block";
                resultBox.classList.add("error-box");
                resultTitle.innerText = "❌ Network Error";
                resultContent.innerText = "Check Render logs.";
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
        
        # Step 1: Direct OAuth se token nikaalne ki koshish
        temp_token = get_lite_token_via_session(cookies)
        
        # Step 2: Us token ko Lite App ID ke liye convert karein
        final_token = change_token(LITE_APP_ID, temp_token)
        
        return jsonify({"status": "success", "token": final_token})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 8000)), debug=False)
