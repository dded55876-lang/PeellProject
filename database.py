import json
import time
import requests

from pathlib import Path
import sys


BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)

CACHE_DIR = BASE_DIR / "cache"
CACHE_DIR.mkdir(exist_ok=True)

CONSTANTS_URL = (
    "https://raw.githubusercontent.com/"
    "odota/dotaconstants/master/build/"
)

API_URL = "https://api.opendota.com/api"


class Database:

    def __init__(self):

        self.heroes = {}
        self.items = {}

        self.hero_by_name = {}
        self.hero_by_id = {}
        self.hero_by_internal = {}

        self.item_by_id = {}

    def download(self, url, filename, lifetime=86400):

        path = CACHE_DIR / filename

        if path.exists():

            age = time.time() - path.stat().st_mtime

            if age < lifetime:

                try:
                    return json.loads(
                        path.read_text(encoding="utf-8")
                    )
                except (ValueError, OSError):
                    pass

        try:

            response = requests.get(
                url,
                timeout=12,
                headers={
                    "User-Agent": "Dota2Helper/1.0"
                }
            )

            response.raise_for_status()

            data = response.json()

            path.write_text(
                json.dumps(
                    data,
                    ensure_ascii=False,
                    indent=2
                ),
                encoding="utf-8"
            )

            return data

        except (requests.RequestException, ValueError, OSError):

            if path.exists():
                return json.loads(
                    path.read_text(encoding="utf-8")
                )

            raise

    def load(self):

        self.heroes = self.download(
            CONSTANTS_URL + "heroes.json",
            "heroes.json"
        )

        self.items = self.download(
            CONSTANTS_URL + "items.json",
            "items.json"
        )

        for hero in self.heroes.values():

            name = hero.get("localized_name")

            if not name:
                continue

            self.hero_by_name[name] = hero
            self.hero_by_id[hero["id"]] = hero

            if hero.get("name"):
                self.hero_by_internal[hero["name"]] = hero

        for internal_name, item in self.items.items():

            if "id" not in item:
                continue

            self.item_by_id[item["id"]] = {
                **item,
                "internal_name": internal_name
            }

    def hero_names(self):

        return sorted(self.hero_by_name.keys())

    def get_hero(self, name):

        return self.hero_by_name.get(name)

    def hero_display_name(self, internal_name):

        hero = self.hero_by_internal.get(internal_name)

        if hero:
            return hero["localized_name"]

        return internal_name.replace(
            "npc_dota_hero_",
            ""
        ).replace("_", " ").title()

    def item_cost(self, internal_name):

        name = internal_name.removeprefix("item_")

        item = self.items.get(name, {})

        return item.get("cost") or 0

    def item_name(self, internal_name):

        name = internal_name.removeprefix("item_")

        item = self.items.get(name, {})

        return (
            item.get("dname")
            or name.replace("_", " ").title()
        )

    def get_build(self, hero_id):

        return self.download(
            f"{API_URL}/heroes/{hero_id}/itemPopularity",
            f"build_{hero_id}.json",
            lifetime=21600
        )

    def popular_items(self, data, stage, limit=6):

        items = data.get(stage, {})

        if not isinstance(items, dict):
            return []

        sorted_items = sorted(
            items.items(),
            key=lambda pair: pair[1],
            reverse=True
        )

        result = []

        for item_id, popularity in sorted_items:

            item = self.item_by_id.get(int(item_id))

            if not item:
                continue

            if item.get("recipe"):
                continue

            if item.get("internal_name", "").startswith("recipe_"):
                continue

            result.append({
                "name": item.get("dname") or str(item_id),
                "cost": item.get("cost") or 0,
                "popularity": popularity
            })

            if len(result) >= limit:
                break

        return result
