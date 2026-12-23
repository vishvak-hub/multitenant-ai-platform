import httpx

CONTACTS = [
    {"id": "c-1", "name": "Asha", "email": "asha@example.com"},
    {"id": "c-2", "name": "Ravi", "email": "ravi@example.com"},
    {"id": "c-3", "name": "Meena", "email": "meena@example.com"},
    {"name": "Broken row without id"},
]


def build_transport():
    state = {"limited": False, "expired": False}

    def handler(request):
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "mock-token"})
        if not state["limited"]:
            state["limited"] = True
            return httpx.Response(429, headers={"Retry-After": "0"})
        start = int(request.url.params.get("cursor", 0))
        if start and not state["expired"]:
            state["expired"] = True
            return httpx.Response(401)
        next_cursor = start + 2 if start + 2 < len(CONTACTS) else None
        return httpx.Response(
            200, json={"results": CONTACTS[start : start + 2], "next_cursor": next_cursor}
        )

    return httpx.MockTransport(handler)
