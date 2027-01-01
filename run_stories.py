"""Wasilah stories publisher: one Instagram story and one Facebook Page story per due item.

Posts anything due and not yet posted, so a late tick self-heals. A story more than MAX_AGE_H
hours past its slot is skipped, never posted late. A platform that fails MAX_TRIES times is
marked failed and left alone. Secret: META_PAGE_TOKEN."""
import datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request

GRAPH = "https://graph.facebook.com/v21.0"
CFG = json.load(open("config.json"))
MAX_AGE_H = 20
MAX_TRIES = 3


def image_url(sid):
    name = sid.rsplit("-", 1)[0] if sid.startswith("b5s-") else sid
    return f"{CFG['batch5StoryBase']}/{name}.jpg"


def _get(path, params=None):
    p = dict(params or {}); p["access_token"] = TOKEN
    return json.loads(urllib.request.urlopen(f"{GRAPH}/{path}?" + urllib.parse.urlencode(p), timeout=30).read())


def _post(path, params, timeout=180):
    p = dict(params); p["access_token"] = TOKEN
    req = urllib.request.Request(f"{GRAPH}/{path}", data=urllib.parse.urlencode(p).encode(), method="POST")
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        try:
            return {"_error": json.loads(e.read().decode()).get("error", {})}
        except Exception:
            return {"_error": {"message": f"HTTP {e.code}"}}


def ig_story(ig, sid):
    cont = _post(f"{ig}/media", {"image_url": image_url(sid), "media_type": "STORIES"})
    if "id" not in cont:
        return False, f"IG story container error {str(cont.get('_error'))[:200]}"
    cid = cont["id"]
    for _ in range(12):
        st = _get(cid, {"fields": "status_code"}).get("status_code")
        if st == "FINISHED":
            break
        if st == "ERROR":
            return False, "IG story container ERROR"
        time.sleep(5)
    pub = _post(f"{ig}/media_publish", {"creation_id": cid})
    return ("id" in pub), (pub.get("id") or f"IG story publish error {str(pub.get('_error'))[:200]}")


def fb_story(page_id, sid):
    ph = _post(f"{page_id}/photos", {"url": image_url(sid), "published": "false"})
    if "id" not in ph:
        return False, f"FB story photo error {str(ph.get('_error'))[:200]}"
    st = _post(f"{page_id}/photo_stories", {"photo_id": ph["id"]})
    ok = st.get("post_id") or st.get("success")
    return bool(ok), (str(st.get("post_id") or ph["id"]) if ok else f"FB story error {str(st.get('_error'))[:200]}")


def done(v):
    return bool(v)


def due_items(sched, state, now):
    out = []
    for s in sched:
        t = datetime.datetime.fromisoformat(s["iso"].replace("Z", "+00:00"))
        st = state.get(s["story"], {})
        if t <= now and not (done(st.get("ig")) and done(st.get("fb"))):
            out.append((s["story"], t))
    return out


def main():
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sched = json.load(open("stories.json"))
    state = json.load(open("posted_stories.json")) if os.path.exists("posted_stories.json") else {}
    now = datetime.datetime.now(datetime.timezone.utc)
    due = due_items(sched, state, now)
    if not due:
        print(f"[{stamp}] no stories due"); return 0
    page_id = _get("me").get("id"); ig = CFG.get("igUserId")
    failed = 0
    for sid, t in due:
        st = state.setdefault(sid, {"ig": False, "fb": False, "tries": 0})
        if now - t > datetime.timedelta(hours=MAX_AGE_H):
            for k in ("ig", "fb"):
                st[k] = st[k] or "skipped-late"
            print(f"[{stamp}] story {sid}: more than {MAX_AGE_H} h late, skipped"); continue
        st["tries"] = st.get("tries", 0) + 1
        for k, fn, target in (("ig", ig_story, ig), ("fb", fb_story, page_id)):
            if done(st[k]):
                continue
            ok, info = fn(target, sid)
            if ok:
                st[k] = info
            elif st["tries"] >= MAX_TRIES:
                st[k] = "failed"; failed += 1
            else:
                failed += 1
            print(f"[{stamp}] {k.upper()} story {sid}: {'published ' + info if ok else info}")
    json.dump(state, open("posted_stories.json", "w"), ensure_ascii=False, indent=2)
    return 1 if failed else 0


if __name__ == "__main__":
    TOKEN = os.environ["META_PAGE_TOKEN"]
    sys.exit(main())
