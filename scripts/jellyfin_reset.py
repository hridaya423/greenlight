import httpx

API = "https://demo.jellyfin.org/stable"
AUTH = 'MediaBrowser Client="Greenlight", Device="reset", DeviceId="greenlight-reset", Version="1"'

with httpx.Client(base_url=API, timeout=20, headers={"Authorization": AUTH}) as http:
    me = http.post("/Users/AuthenticateByName", json={"Username": "demo", "Pw": ""}).raise_for_status().json()
    http.headers["Authorization"] = f'{AUTH}, Token="{me["AccessToken"]}"'
    user = me["User"]
    print("before:", user["Configuration"]["EnableNextEpisodeAutoPlay"])
    r = http.post(f"/Users/{user['Id']}/Configuration", json=user["Configuration"] | {"EnableNextEpisodeAutoPlay": True})
    print("reset:", r.status_code)
    print("after:", http.get(f"/Users/{user['Id']}").raise_for_status().json()["Configuration"]["EnableNextEpisodeAutoPlay"])
