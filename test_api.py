import requests

BASE = "http://127.0.0.1:5000"


# küçük helper
def show(r, tag):
    print(f"\n=== {tag} ===")
    print("Status:", r.status_code)
    print("Text  :", r.text)
    try:
        print("JSON  :", r.json())
    except Exception as e:
        print("JSON decode error:", e)


# 1) Kayıt
r1 = requests.post(f"{BASE}/auth/register", json={
    "email": "deneme@ornek.com",
    "password": "123456"
})
show(r1, "REGISTER")

# 2) Giriş
r2 = requests.post(f"{BASE}/auth/login", json={
    "email": "deneme@ornek.com",
    "password": "123456"
})
show(r2, "LOGIN")

token = None
try:
    token = r2.json().get("access_token")
except Exception as e:
    print("Token alınamadı:", e)

# 3) Me
headers = {"Authorization": f"Bearer {token}"} if token else {}
r3 = requests.get(f"{BASE}/auth/me", headers=headers)
show(r3, "ME")
