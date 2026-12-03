#!/usr/bin/env python3
"""Upload the rendered ayah video to YouTube. OFF unless PUBLISH=true.

Needs repository secrets:
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN  (OAuth for the channel)
Optional repository variable:
  YT_PRIVACY = private | unlisted | public   (default: private)

Note: a Google OAuth app that has not passed Google's audit can only upload
videos as private. Public publishing requires the app to be verified/audited.
"""
import json, os, sys, urllib.request, urllib.parse, pathlib

OUT = pathlib.Path(os.environ.get("OUT_DIR", "out"))

def post(url, data, headers=None, raw=False):
    body = data if raw else urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers or {})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read(), dict(r.headers)

def access_token():
    d = {"client_id": os.environ["YT_CLIENT_ID"],
         "client_secret": os.environ["YT_CLIENT_SECRET"],
         "refresh_token": os.environ["YT_REFRESH_TOKEN"],
         "grant_type": "refresh_token"}
    _, body, _ = post("https://oauth2.googleapis.com/token", d)
    tok = json.loads(body)["access_token"]
    try:
        with urllib.request.urlopen(
                "https://oauth2.googleapis.com/tokeninfo?access_token=" + tok,
                timeout=30) as r:
            info = json.loads(r.read())
        print("token scope:", info.get("scope"), "| aud:", info.get("aud", "")[:12] + "...")
    except Exception as ex:
        print("tokeninfo check failed:", ex)
    return tok

def main():
    if os.environ.get("PUBLISH", "false").lower() != "true":
        print("publishing disabled (PUBLISH is not true)"); return
    j = json.load(open(OUT / "meta.json"))
    meta = j.get("meta", j)  # pipeline writes {meta: {...}, ...}
    video = OUT / "video.mp4"
    tok = access_token()
    tags = [t.lstrip("#") for t in meta.get("hashtags", [])][:15]
    snippet = {"title": meta["title"][:100], "description": meta["description"],
               "tags": tags, "categoryId": "27", "defaultLanguage": "ar"}
    status = {"privacyStatus": os.environ.get("YT_PRIVACY", "private"),
              "selfDeclaredMadeForKids": False}
    init_body = json.dumps({"snippet": snippet, "status": status}).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=init_body, method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(video.stat().st_size)})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            upload_url = r.headers["Location"]
    except urllib.error.HTTPError as e:
        print("init failed:", e.code, e.read().decode()[:800]); sys.exit(1)
    data = video.read_bytes()
    req = urllib.request.Request(upload_url, data=data, method="PUT",
                                 headers={"Content-Type": "video/mp4", "Content-Length": str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("upload failed:", e.code, e.read().decode()[:500]); sys.exit(1)
    print("published:", "https://www.youtube.com/watch?v=" + res["id"])

if __name__ == "__main__":
    main()
