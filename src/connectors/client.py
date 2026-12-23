import asyncio

import httpx


async def get_token(http):
    response = await http.post("/oauth/token", data={"grant_type": "client_credentials"})
    response.raise_for_status()
    return response.json()["access_token"]


async def fetch_contacts(transport, max_tries=5):
    async with httpx.AsyncClient(transport=transport, base_url="https://crm.mock") as http:
        token, cursor, items = await get_token(http), 0, []
        while cursor is not None:
            for _ in range(max_tries):
                response = await http.get(
                    "/contacts",
                    params={"cursor": cursor},
                    headers={"Authorization": f"Bearer {token}"},
                )
                if response.status_code == 401:
                    token = await get_token(http)
                elif response.status_code == 429:
                    await asyncio.sleep(int(response.headers.get("Retry-After", 1)))
                else:
                    response.raise_for_status()
                    break
            else:
                raise RuntimeError("CRM kept failing")
            body = response.json()
            items += body["results"]
            cursor = body["next_cursor"]
        return items
