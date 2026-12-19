import json
import re
import unicodedata
from pathlib import Path


BASE_DIR = Path(__file__).parent / "geo"
SOURCE_PATH = BASE_DIR / "vietnam_provinces.geojson"
TARGET_PATH = BASE_DIR / "Provinces_included_Paracel_SpratlyIslands_combine.geojson"


def normalize_name(name: str) -> str:
    name = name.replace("\u0111", "d").replace("\u0110", "D")
    name = unicodedata.normalize("NFD", name)
    name = "".join(char for char in name if unicodedata.category(char) != "Mn")
    name = re.sub(r"\b(city|province|tp)\b", " ", name.lower())
    return re.sub(r"[^a-z0-9]+", " ", name).strip()


def main() -> None:
    source = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))
    target = json.loads(TARGET_PATH.read_text(encoding="utf-8"))

    source_by_name = {
        normalize_name(feature["properties"]["tinh"]): feature["properties"]
        for feature in source["features"]
    }

    properties_by_alias = dict(source_by_name)
    for properties in source_by_name.values():
        for alias in properties.get("sap_nhap", "").split(","):
            key = normalize_name(alias.strip())
            if key:
                properties_by_alias.setdefault(key, properties)

    properties_by_alias["thua thien hue"] = source_by_name["hue"]
    # Test-data aliases: these are missing or incorrect in the source sap_nhap values.
    properties_by_alias["tien giang"] = source_by_name["dong thap"]

    unmatched = []
    for feature in target["features"]:
        name = feature["properties"]["Name"]
        properties = properties_by_alias.get(normalize_name(name))
        if properties is None:
            unmatched.append(name)
            continue
        feature["properties"].update(properties)

    if unmatched:
        raise ValueError(f"No source properties found for: {', '.join(unmatched)}")

    lines = ["{"]
    top_level_items = list(target.items())
    for index, (key, value) in enumerate(top_level_items):
        comma = "," if index < len(top_level_items) - 1 else ""
        if key == "features":
            lines.append('  "features": [')
            lines.extend(
                "    " + json.dumps(feature, ensure_ascii=False, separators=(", ", ": "))
                + ("," if feature_index < len(value) - 1 else "")
                for feature_index, feature in enumerate(value)
            )
            lines.append("  ]" + comma)
        else:
            lines.append(
                "  " + json.dumps(key) + ": "
                + json.dumps(value, ensure_ascii=False, separators=(", ", ": "))
                + comma
            )
    lines.append("}")
    TARGET_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Added source properties to {len(target['features'])} features.")


if __name__ == "__main__":
    main()
