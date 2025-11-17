import requests

BASE = "http://127.0.0.1:5000"

# 1) Kayıt ol
r1 = requests.post(f"{BASE}/auth/register", json={
    "email": "owner@example.com",
    "password": "123456"
})
print("REGISTER:", r1.status_code, r1.text)

# 2) Giriş yap
r2 = requests.post(f"{BASE}/auth/login", json={
    "email": "owner@example.com",
    "password": "123456"
})
print("LOGIN:", r2.status_code, r2.text)

token = r2.json().get("access_token")
headers = {"Authorization": f"Bearer {token}"}

# 3) Grup oluştur
r3 = requests.post(f"{BASE}/groups", json={
    "service_name": "Netflix",
    "title": "Netflix Aile 4 Kişi",
    "description": "4K Ultra HD",
    "total_slots": 4,
    "price_total": 200
}, headers=headers)
print("CREATE GROUP:", r3.status_code, r3.text)

group = None
try:
    group = r3.json()
except Exception:
    pass

# 4) Tüm grupları listele
r4 = requests.get(f"{BASE}/groups")
print("LIST GROUPS:", r4.status_code, r4.text)

if group and isinstance(group, dict):
    gid = group.get("id")
    print("Created group id:", gid)
