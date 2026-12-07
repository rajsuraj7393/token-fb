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

def change_cookies_fb(cookie_str: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    if not cookie_str:
        return result
    parts = cookie_str.split(';')
    for part in parts:
        if not part.strip():
            continue
        if '=' in part:
            k, v = part.split('=', 1)
            result[k.strip()] = v.strip()
    return result


def change_token(app_id: str, access_token: str) -> str:
    resp = requests.post(
        "https://api.facebook.com/method/auth.getSessionforApp",
        data={
            "access_token": access_token,
            "format": "json",
            "new_app_id": app_id,
            "generate_session_cookies": "0",
        },
        timeout=30,
    )
    data = resp.json() if resp.text else {}

    if isinstance(data, dict) and data.get("access_token"):
        session_ap = data["access_token"]
        try:
            requests.get(
                f"https://graph.facebook.com/me/permissions",
                params={"method": "DELETE", "access_token": access_token},
                timeout=15,
            )
        except requests.RequestException:
            pass
        return session_ap

    raise RuntimeError(f"Unable to change token. Response: {json.dumps(data, ensure_ascii=False)}")


def get_fb_dtsg(cookies: Dict[str, str]) -> str:
    cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "vi,en-US;q=0.9,en;q=0.8",
        "Cache-Control": "max-age=0",
        "DNT": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Upgrade-Insecure-Requests": "1",
        "Cookie": cookie_header,
    }

    resp = requests.get(
        "https://www.facebook.com/v2.3/dialog/oauth",
        params={
            "redirect_uri": "fbconnect://success",
            "response_type": "token,code",
            "client_id": "356275264482347",
        },
        headers=headers,
        timeout=30,
    )
    html = resp.text
    m = re.search(r'DTSGInitialData.*?\{"token":"(.*?)"', html)
    if not m:
        preview = html[:500].replace("\n", " ") if html else ""
        raise RuntimeError(f"Unable to fetch fb_dtsg token. Response: {preview}")
    return m.group(1)


def generate_uuid() -> str:
    return str(uuid.uuid4())


def run_flow(cookies: Dict[str, str], app_id: str) -> Optional[str]:
    fb_dtsg = get_fb_dtsg(cookies)
    c_user = cookies.get("c_user")
    if not c_user:
        raise RuntimeError("Cookie missing c_user")

    flow_uuid = generate_uuid()
    logger_uuid = generate_uuid()

    payload = (
        f"av={c_user}&__user={c_user}&fb_dtsg={fb_dtsg}"
        f"&fb_api_caller_class=RelayModern"
        f"&fb_api_req_friendly_name=useCometConsentPromptEndOfFlowBatchedMutation"
        f"&variables=%7B%22input%22%3A%7B%22client_mutation_id%22%3A%224%22%2C%22actor_id%22%3A%22{c_user}%22%2C%22config_enum%22%3A%22GDP_CONFIRM%22%2C%22device_id%22%3Anull%2C%22experience_id%22%3A%22{flow_uuid}%22%2C%22extra_params_json%22%3A%22%7B%5C%22app_id%5C%22%3A%5C%22350685531728%5C%22%2C%5C%22kid_directed_site%5C%22%3A%5C%22false%5C%22%2C%5C%22logger_id%5C%22%3A%5C%22%5C%5C%5C%22{logger_uuid}%5C%5C%5C%22%5C%22%2C%5C%22next%5C%22%3A%5C%22%5C%5C%5C%22confirm%5C%5C%5C%22%5C%22%2C%5C%22redirect_uri%5C%22%3A%5C%22%5C%5C%5C%22https%3A%5C%5C%5C%5C%5C%5C%2F%5C%5C%5C%5C%5C%5C%2Fwww.facebook.com%5C%5C%5C%5C%5C%5C%2Fconnect%5C%5C%5C%5C%5C%5C%2Flogin_success.html%5C%5C%5C%22%5C%22%2C%5C%22response_type%5C%22%3A%5C%22%5C%5C%5C%22token%5C%5C%5C%22%5C%22%2C%5C%22return_scopes%5C%22%3A%5C%22false%5C%22%2C%5C%22scope%5C%22%3A%5C%22%5B%5C%5C%5C%22user_subscriptions%5C%5C%5C%22%2C%5C%5C%5C%22user_videos%5C%5C%5C%22%2C%5C%5C%5C%22user_website%5C%5C%5C%22%2C%5C%5C%5C%22user_work_history%5C%5C%5C%22%2C%5C%5C%5C%22friends_about_me%5C%5C%5C%22%2C%5C%5C%5C%22friends_actions.books%5C%5C%5C%22%2C%5C%5C%5C%22friends_actions.music%5C%5C%5C%22%2C%5C%5C%5C%22friends_actions.news%5C%5C%5C%22%2C%5C%5C%5C%22friends_actions.video%5C%5C%5C%22%2C%5C%5C%5C%22friends_activities%5C%5C%5C%22%2C%5C%5C%5C%22friends_birthday%5C%5C%5C%22%2C%5C%5C%5C%22friends_education_history%5C%5C%5C%22%2C%5C%5C%5C%22friends_events%5C%5C%5C%22%2C%5C%5C%5C%22friends_games_activity%5C%5C%5C%22%2C%5C%5C%5C%22friends_groups%5C%5C%5C%22%2C%5C%5C%5C%22friends_hometown%5C%5C%5C%22%2C%5C%5C%5C%22friends_interests%5C%5C%5C%22%2C%5C%5C%5C%22friends_likes%5C%5C%5C%22%2C%5C%5C%5C%22friends_location%5C%5C%5C%22%2C%5C%5C%5C%22friends_notes%5C%5C%5C%22%2C%5C%5C%5C%22friends_photos%5C%5C%5C%22%2C%5C%5C%5C%22friends_questions%5C%5C%5C%22%2C%5C%5C%5C%22friends_relationship_details%5C%5C%5C%22%2C%5C%5C%5C%22friends_relationships%5C%5C%5C%22%2C%5C%5C%5C%22friends_religion_politics%5C%5C%5C%22%2C%5C%5C%5C%22friends_status%5C%5C%5C%22%2C%5C%5C%5C%22friends_subscriptions%5C%5C%5C%22%2C%5C%5C%5C%22friends_videos%5C%5C%5C%22%2C%5C%5C%5C%22friends_website%5C%5C%5C%22%2C%5C%5C%5C%22friends_work_history%5C%5C%5C%22%2C%5C%5C%5C%22ads_management%5C%5C%5C%22%2C%5C%5C%5C%22create_event%5C%5C%5C%22%2C%5C%5C%5C%22create_note%5C%5C%5C%22%2C%5C%5C%5C%22export_stream%5C%5C%5C%22%2C%5C%5C%5C%22friends_online_presence%5C%5C%5C%22%2C%5C%5C%5C%22manage_friendlists%5C%5C%5C%22%2C%5C%5C%5C%22manage_notifications%5C%5C%5C%22%2C%5C%5C%5C%22manage_pages%5C%5C%5C%22%2C%5C%5C%5C%22photo_upload%5C%5C%5C%22%2C%5C%5C%5C%22publish_stream%5C%5C%5C%22%2C%5C%5C%5C%22read_friendlists%5C%5C%5C%22%2C%5C%5C%5C%22read_insights%5C%5C%5C%22%2C%5C%5C%5C%22read_mailbox%5C%5C%5C%22%2C%5C%5C%5C%22read_page_mailboxes%5C%5C%5C%22%2C%5C%5C%5C%22read_requests%5C%5C%5C%22%2C%5C%5C%5C%22read_stream%5C%5C%5C%22%2C%5C%5C%5C%22rsvp_event%5C%5C%5C%22%2C%5C%5C%5C%22share_item%5C%5C%5C%22%2C%5C%5C%5C%22sms%5C%5C%5C%22%2C%5C%5C%5C%22status_update%5C%5C%5C%22%2C%5C%5C%5C%22user_online_presence%5C%5C%5C%22%2C%5C%5C%5C%22video_upload%5C%5C%5C%22%2C%5C%5C%5C%22xmpp_login%5C%5C%5C%22%5D%5C%22%2C%5C%22steps%5C%22%3A%5C%22%7B%7D%5C%22%2C%5C%22tp%5C%22%3A%5C%22%5C%5C%5C%22unspecified%5C%5C%5C%22%5C%22%2C%5C%22cui_gk%5C%22%3A%5C%22%5C%5C%5C%22%5BPASS%5D%3A%5C%5C%5C%22%5C%22%2C%5C%22is_limited_login_shim%5C%22%3A%5C%22false%5C%22%7D%22%2C%22flow_name%22%3A%22GDP%22%2C%22flow_step_type%22%3A%22STANDALONE%22%2C%22outcome%22%3A%22APPROVED%22%2C%22source%22%3A%22gdp_delegated%22%2C%22surface%22%3A%22FACEBOOK_COMET%22%7D%7D"
        f"&server_timestamps=true&doc_id=6494107973937368"
    )

    headers = {
        "authority": "www.facebook.com",
        "accept": "*/*",
        "accept-language": "vi-VN,vi;q=0.9,fr-FR;q=0.8,fr;q=0.7,en-US;q=0.6,en;q=0.5",
        "content-type": "application/x-www-form-urlencoded",
        "dnt": "1",
        "origin": "https://www.facebook.com",
        "sec-ch-prefers-color-scheme": "dark",
        "sec-ch-ua": '"Chromium";v="117", "Not;A=Brand";v="8"',
        "sec-ch-ua-full-version-list": '"Chromium";v="117.0.5938.157", "Not;A=Brand";v="8.0.0.0"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-model": "",
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-ua-platform-version": '"15.0.0"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
        "x-fb-friendly-name": "useCometConsentPromptEndOfFlowBatchedMutation",
        "cookie": "; ".join([f"{k}={v}" for k, v in cookies.items()]),
    }

    resp = requests.post(
        "https://www.facebook.com/api/graphql/",
        data=payload,
        headers=headers,
        timeout=30,
    )

    try:
        data = resp.json()
    except ValueError:
        raise RuntimeError("GraphQL response is not JSON")

    uri = (
        data.get("data", {})
        .get("run_post_flow_action", {})
        .get("uri")
    )
    if not uri:
        raise RuntimeError("Unable to fetch access token.")

    from urllib.parse import urlparse, parse_qs, unquote, parse_qsl

    parsed = urlparse(uri)
    q = parse_qs(parsed.query)
    close_uri = unquote(q.get("close_uri", [""])[0])
    frag = urlparse(close_uri).fragment
    frag_params = dict(parse_qsl(frag)) if frag else {}
    return frag_params.get("access_token")

# ==========================================
# FLASK APP SETUP & HTML FRONTEND
# ==========================================
app = Flask(__name__)

# Frontend HTML Page
HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FB Token Extractor - Raj Mishra</title>
    <style>
        * { box-sizing: border-box; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
        body { background-color: #f0f2f5; margin: 0; padding: 20px; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .container { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); width: 100%; max-width: 500px; }
        h2 { text-align: center; color: #1877f2; margin-bottom: 5px; }
        p.subtitle { text-align: center; color: #65676b; font-size: 14px; margin-top: 0; margin-bottom: 20px; }
        label { font-weight: bold; font-size: 14px; color: #1c1e21; display: block; margin-bottom: 5px; }
        textarea, input[type="text"] { width: 100%; padding: 10px; border: 1px solid #ccd0d5; border-radius: 6px; margin-bottom: 15px; font-size: 14px; resize: vertical; }
        textarea { height: 100px; }
        button { width: 100%; padding: 12px; background-color: #1877f2; color: white; border: none; border-radius: 6px; font-size: 16px; font-weight: bold; cursor: pointer; transition: 0.3s; }
        button:hover { background-color: #166fe5; }
        button:disabled { background-color: #9cbef7; cursor: not-allowed; }
        .result-box { margin-top: 20px; padding: 15px; background: #e7f3ff; border: 1px solid #b3d4ff; border-radius: 6px; display: none; word-wrap: break-word; }
        .error-box { background: #ffebe9; border-color: #ffc9c9; color: #d8000c; }
        .token-text { font-family: monospace; font-size: 13px; user-select: all; background: #fff; padding: 10px; border-radius: 4px; border: 1px solid #ccd0d5; margin-top: 5px; display: block; }
        .footer { text-align: center; margin-top: 20px; font-size: 12px; color: #888; }
    </style>
</head>
<body>
    <div class="container">
        <h2>FB Token Extractor</h2>
        <p class="subtitle">Developed by <b>Raj Mishra</b></p>
        
        <label>Facebook Cookies (c_user, xs, datr)</label>
        <textarea id="cookieInput" placeholder="c_user=1000...; xs=...; datr=...;"></textarea>
        
        <label>App ID</label>
        <input type="text" id="appIdInput" value="275254692598279" placeholder="Enter App ID">
        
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
            const appid = document.getElementById('appIdInput').value.trim();
            const btn = document.getElementById('submitBtn');
            const resultBox = document.getElementById('resultBox');
            const resultTitle = document.getElementById('resultTitle');
            const resultContent = document.getElementById('resultContent');

            if (!cookie || !appid) {
                alert("Please enter both Cookies and App ID!");
                return;
            }

            btn.disabled = true;
            btn.innerText = "Processing... Please wait ⏳";
            resultBox.style.display = "none";
            resultBox.classList.remove("error-box");

            try {
                // API Call
                const response = await fetch('/api/v1/token', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: `cookie=${encodeURIComponent(cookie)}&appid=${encodeURIComponent(appid)}`
                });
                
                const data = await response.json();
                resultBox.style.display = "block";

                if (data.status === "success") {
                    resultTitle.innerText = "✅ Token Generated Successfully!";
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
                resultContent.innerText = "Failed to connect to server. Check Render logs.";
            } finally {
                btn.disabled = false;
                btn.innerText = "Get Access Token";
            }
        }
    </script>
</body>
</html>
"""

@app.route("/")
def home():
    return HTML_PAGE

@app.route("/api/v1/token", methods=["GET", "POST"])
def index():
    cookie_input = request.values.get("cookie")
    app_id = request.values.get("appid")

    if not cookie_input:
        return jsonify({"status": "error", "message": "Cookie missing."}), 400
    if not app_id:
        return jsonify({"status": "error", "message": "App ID missing."}), 400

    try:
        cookies = change_cookies_fb(cookie_input)
        token = run_flow(cookies, app_id)
        if not token:
            raise RuntimeError("No access token found")
        token = change_token(app_id, token)
        return jsonify({
            "status": "success",
            "developer": "Raj Mishra",
            "token": token
        })
    except Exception as e:
        return jsonify({"status": "error", "message": f"{str(e)}"}), 500

# ==========================================
# RUN SERVER
# ==========================================
if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    app.run(host=host, port=port, debug=False)
