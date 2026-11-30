"""Validate a reviewed JPEG pair and verify the saved private recipe."""
import base64
import binascii


def jpeg_bytes(value):
    if not isinstance(value, str) or len(value) > 2800000:
        raise ValueError("Invalid cover size")
    try:
        image = base64.b64decode(value, validate=True)
    except binascii.Error as err:
        raise ValueError("Invalid cover encoding") from err
    if not image.startswith(b"\xff\xd8\xff") or not image.endswith(b"\xff\xd9"):
        raise ValueError("Expected a JPEG cover")
    return image


def saved_as_reviewed(saved, payload):
    if saved.get("status") != "private-publish" or saved.get("title") != payload["title"]:
        return False
    for field in ("thumbnail", "detailsImage"):
        media = saved.get(field) or {}
        if str((media.get("landscapeMedia") or {}).get("id") or media.get("landscapeMediaId")) != str(payload[field]["landscapeMediaId"]):
            return False
    def contents(recipe):
        size = recipe["servingSizes"][0]
        ingredients = [(i.get("name"), str(i.get("amount") or ""), i.get("unit") or "")
                       for group in size["ingredientGroups"] for i in group["ingredients"]]
        steps = []
        for s in size["steps"]:
            mode = s.get("mode") or {}
            settings = [{k: d.get(k) for k in ("weight", "temperature", "speed", "time", "clockwise")}
                        for d in mode.get("deviceSettings") or []]
            steps.append((s.get("title"), s.get("description") or "", mode.get("type"), settings))
        return str(size["amount"]), ingredients, steps
    try:
        return contents(saved) == contents(payload)
    except (KeyError, IndexError, TypeError):
        return False
