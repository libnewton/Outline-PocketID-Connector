import httpx
from dotenv import load_dotenv
import os
import logging
import re

load_dotenv()
logger = logging.getLogger("oa-connector")

group_pattern = os.getenv('SYNC_GROUP_REGEX', default=None)
group_regex = None
if group_pattern:
    group_regex = re.compile(group_pattern, re.IGNORECASE)

async def get_pocketid_groups_of_user(email: str) -> list | None:
    """Return the user's Pocket ID group names, or None if Pocket ID could not be queried.

    None must not be treated as "no groups": that would remove the user from every Outline group.
    """
    pocket_id_url = os.getenv('POCKET_ID_URL')
    pocket_id_api_key = os.getenv('POCKET_ID_API_KEY')

    if not pocket_id_url or not pocket_id_api_key:
        logger.error("POCKET_ID_URL or POCKET_ID_API_KEY is not set.")
        return None

    headers = {
        "X-API-KEY": pocket_id_api_key,
        "Accept": "application/json"
    }

    try:
        async with httpx.AsyncClient() as client:
            # Pocket ID v3 moved the admin endpoints under /api/admin; v2 only has /api/users.
            for path in ("/api/admin/users", "/api/users"):
                response = await client.get(f"{pocket_id_url}{path}", params={"search": email}, headers=headers)
                if response.status_code != 404:
                    break
            response.raise_for_status()
            data = response.json()
    except Exception as e:
        logger.error(f"Error fetching groups from Pocket ID: {e}")
        return None

    # Pocket ID v3 treats email addresses case-insensitively.
    target_user = next(
        (user for user in data.get("data") or [] if (user.get("email") or "").casefold() == email.casefold()),
        None,
    )
    if not target_user:
        logger.debug(f"No Pocket ID user found with email {email}")
        return []

    pocketid_groups = [
        group["name"]
        for group in target_user.get("userGroups") or []
        if group.get("name") and (not group_regex or group_regex.match(group["name"]))
    ]

    logger.info(f"Got {len(pocketid_groups)} groups for user {email} from Pocket ID (after regex filtering, if applied)")
    return pocketid_groups
