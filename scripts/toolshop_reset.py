import httpx

API = "https://api.practicesoftwaretesting.com"
LOGIN = {"email": "customer@practicesoftwaretesting.com", "password": "welcome01"}
SEED = {"street": "Test street 98", "city": "Vienna", "state": None, "country": "Austria", "postal_code": None}

with httpx.Client(base_url=API, timeout=20) as http:
    token = http.post("/users/login", json=LOGIN).raise_for_status().json()["access_token"]
    http.headers["Authorization"] = f"Bearer {token}"
    me = http.get("/users/me").raise_for_status().json()
    print("before:", me["phone"], me["address"])
    body = {k: me[k] for k in ("first_name", "last_name", "email", "dob")} | {"phone": "07700900123", "address": SEED}
    r = http.put(f"/users/{me['id']}", json=body)
    print("reset:", r.status_code, r.text[:200])
    me = http.get("/users/me").raise_for_status().json()
    print("after:", me["phone"], me["address"])
