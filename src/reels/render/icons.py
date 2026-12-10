"""Hand-drawn line icons for insert devices (24-unit grid, 2 px strokes, round caps, currentColor).

Drawn here rather than taken from an icon font: they must match the templates' stroke weight and corner radius, and
licences stay simple (ours). Each icon is the inner SVG markup; `svg(name)` wraps it. Add icons in the same hand:
round joins, 2 px stroke, optical centre on (12, 12), nothing touching the 24-unit edge.
"""

from __future__ import annotations

ICONS: dict[str, str] = {
    "wifi": '<path d="M2.5 9.2a14 14 0 0 1 19 0"/><path d="M5.6 12.6a9.4 9.4 0 0 1 12.8 0"/>'
            '<path d="M8.8 16a4.8 4.8 0 0 1 6.4 0"/><circle cx="12" cy="19.2" r="1.1" fill="currentColor" stroke="none"/>',
    "bluetooth": '<path d="M7 7.2l10 9.6-5 4.7V2.5l5 4.7-10 9.6"/>',
    "volume": '<path d="M4 9.5h3.2L12 5.5v13l-4.8-4H4z"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6"/>'
              '<path d="M18.2 6.4a8 8 0 0 1 0 11.2"/>',
    "mute": '<path d="M4 9.5h3.2L12 5.5v13l-4.8-4H4z"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>',
    "heart": '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/>',
    "bookmark": '<path d="M6.5 3.5h11v17L12 16.6l-5.5 3.9z"/>',
    "share": '<path d="M21 3.5L10.2 13.8"/><path d="M21 3.5l-6.6 17-4.2-6.7-6.7-4.2z"/>',
    "bell": '<path d="M6.2 16.5V11a5.8 5.8 0 0 1 11.6 0v5.5l1.7 1.8H4.5z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/>',
    "check": '<path d="M5 12.5l4.4 4.4L19 7.3"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.3"/><path d="M15.5 15.5L20 20"/>',
    "location": '<path d="M12 21s-6.5-6.2-6.5-11.2a6.5 6.5 0 0 1 13 0C18.5 14.8 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.3"/>',
    "moon": '<path d="M19.5 14.8A8 8 0 0 1 9.2 4.5a8 8 0 1 0 10.3 10.3z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7'
           'M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/>',
    "airplane": '<path d="M10.5 3.5c0-.8.7-1.5 1.5-1.5s1.5.7 1.5 1.5V9l7.5 4.5v2L13.5 13v4.6l2.3 1.9V21L12 20l-3.8 1v-1.5'
                'l2.3-1.9V13L3 15.5v-2L10.5 9z"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2.4"/><path d="M8.3 10.5V7.7a3.7 3.7 0 0 1 7.4 0v2.8"/>',
    "battery": '<rect x="2.8" y="7" width="16.4" height="10" rx="2.6"/><path d="M21.2 10.4v3.2"/>',
    "accessibility": '<circle cx="12" cy="4.6" r="1.6"/><path d="M5 8.3l7 1.6 7-1.6M12 9.9v4.4M12 14.3l-3 6.2M12 14.3l3 6.2"/>',
    "display": '<rect x="3.5" y="4.5" width="17" height="11.5" rx="2"/><path d="M9 20h6M12 16v4"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.8l1.6 2.6 3-.6.6 3 2.6 1.6-1.4 2.6 1.4 2.6-2.6 1.6-.6 3-3-.6'
                'L12 21.2l-1.6-2.6-3 .6-.6-3-2.6-1.6L5.6 12 4.2 9.4l2.6-1.6.6-3 3 .6z"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z"/>',
    "camera": '<path d="M4 8.2h3.2L9 5.8h6l1.8 2.4H20v10.5H4z"/><circle cx="12" cy="13.3" r="3.3"/>',
    "mic": '<rect x="9" y="3.5" width="6" height="10.5" rx="3"/><path d="M5.8 11.5a6.2 6.2 0 0 0 12.4 0M12 17.7v2.8"/>',
    "message": '<path d="M4 5.5h16v10.5H9.5L5.5 19.5V16H4z"/>',
    "cursor": '<path d="M5 3l13.5 8.2-6 1.3-3.1 5.6z" fill="currentColor"/>',
    # money and everyday-app rows (added after a payment-app tutorial showed gear icons on every row)
    "card": '<rect x="2.8" y="5.5" width="18.4" height="13" rx="2.6"/><path d="M2.8 10h18.4M6.5 14.8h3.5"/>',
    "bank": '<path d="M3 9.5L12 4l9 5.5"/><path d="M5 10v7.5M9.7 10v7.5M14.3 10v7.5M19 10v7.5M3.5 20h17"/>',
    "wallet": '<path d="M4 7.5h14.5a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5.5A1.5 1.5 0 0 1 4 18V6a1.5 1.5 0 0 1 1.5-1.5H16"/>'
              '<path d="M16 13.5h2"/>',
    "rupee": '<path d="M7 4.5h10M7 9h10M8 4.5h2.5a4.2 4.2 0 0 1 0 8.4H8l7.5 7"/>',
    "school": '<path d="M2.5 9.5L12 5l9.5 4.5L12 14z"/><path d="M6.5 11.6v4.2c1.5 1.5 3.4 2.2 5.5 2.2s4-.7 5.5-2.2v-4.2M21.5 9.5v5"/>',
    "home": '<path d="M3.5 11L12 4l8.5 7"/><path d="M6 9.5V20h12V9.5M10 20v-5.5h4V20"/>',
    "bill": '<path d="M6 3.5h12v17l-2.5-1.6-2 1.6-1.5-1.2-1.5 1.2-2-1.6L6 20.5z"/><path d="M9 8.5h6M9 12h6M9 15.5h3.5"/>',
    "tag": '<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.4 1.4 0 0 1 0 2l-6.2 6.2a1.4 1.4 0 0 1-2 0z"/>'
           '<circle cx="8" cy="8" r="1.4" fill="currentColor" stroke="none"/>',
    "copy": '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.2"/><path d="M15.5 8.5V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7.5a2 2 0 0 0 2 2h2.5"/>',
    "download": '<path d="M12 4v11M7 10.5l5 5 5-5M5 19.5h14"/>',
    "store": '<path d="M5 8.5h14l-1.2 11a1.5 1.5 0 0 1-1.5 1.3H7.7a1.5 1.5 0 0 1-1.5-1.3z"/><path d="M9 8.5V7a3 3 0 0 1 6 0v1.5"/>',
    "arrow": '<path d="M4 12h15M13.5 6.5L19 12l-5.5 5.5"/>',
    "phone": '<rect x="6.5" y="2.8" width="11" height="18.4" rx="2.6"/><path d="M10.5 18h3"/>',
    "percent": '<path d="M18.5 5.5l-13 13"/><circle cx="7" cy="7" r="2.2"/><circle cx="17" cy="17" r="2.2"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "gift": '<rect x="3.5" y="9" width="17" height="4" rx="1"/><path d="M5 13v7.5h14V13M12 9v11.5"/>'
            '<path d="M12 9c-2.6 0-4.5-1-4.5-2.6S9.4 4 12 9zM12 9c2.6 0 4.5-1 4.5-2.6S14.6 4 12 9z"/>',
}

ALIASES = {"wi-fi": "wifi", "bt": "bluetooth", "sound": "volume", "like": "heart", "save": "bookmark",
           "send": "share", "notification": "bell", "notifications": "bell", "gps": "location", "dnd": "moon",
           "brightness": "sun", "flight": "airplane", "privacy": "lock", "power": "battery", "comment": "message",
           "credit": "card", "debit": "card", "money": "rupee", "rupees": "rupee", "fee": "rupee", "offer": "gift",
           "offers": "gift", "receipt": "bill", "rent": "home", "house": "home", "tuition": "school",
           "code": "tag", "coupon": "tag", "promo": "tag", "app": "phone", "playstore": "store", "shop": "store",
           "card": "card", "transfer": "arrow", "fee": "percent"}


def name_of(name: str) -> str:
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    if key not in ICONS:
        raise KeyError(f"no icon {name!r} (have: {', '.join(sorted(ICONS))})")
    return key


def svg(name: str, cls: str = "ic") -> str:
    key = name_of(name)
    return (f'<svg class="{cls} ic-{key}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[key]}</svg>')
