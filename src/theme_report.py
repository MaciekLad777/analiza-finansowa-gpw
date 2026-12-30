"""Bind common report chrome to the GPW theme while preserving its palette."""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
REPORT = ROOT / "Power BI/Analiza finansowa GPW.Report"
THEME = REPORT / "StaticResources/RegisteredResources/GPW-9db09844-5d19-4fc7-a14a-6392df598bff.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def bind(value, references):
    if isinstance(value, dict):
        literal = value.get("Literal")
        if set(value) == {"Literal"} and isinstance(literal, dict):
            color = literal.get("Value", "").strip("'").upper()
            if color in references:
                index, percent = references[color]
                value.clear()
                value["ThemeDataColor"] = {"ColorId": index, "Percent": percent}
                return 1
        return sum(bind(child, references) for child in value.values())
    if isinstance(value, list):
        return sum(bind(child, references) for child in value)
    return 0


def main():
    theme = load(THEME)
    palette = theme["dataColors"]
    if "#142B49" not in palette:
        palette.append("#142B49")
    # Actual Desktop rendering reserves ColorId 0 and 1 before the data palette.
    # Verify the mapping against rendered native cards, titles and navigation.
    references = {"#FFFFFF": (0, 1), "#697586": (palette.index("#697586") + 2, 0),
                  "#142B49": (palette.index("#142B49") + 2, 0)}
    write(THEME, theme)
    count = 0
    changed = 0
    for path in (REPORT / "definition/pages").glob("*/visuals/*/visual.json"):
        data = load(path)
        # Textbox text runs use literal text styling by definition. Other visuals
        # inherit report chrome from theme references, including buttons and cards.
        if data["visual"]["visualType"] == "textbox":
            continue
        replaced = bind(data.get("visual", {}), references)
        if replaced:
            write(path, data)
            count += replaced
            changed += 1
    print(f"Theme bindings: {count}; visuals: {changed}")


if __name__ == "__main__":
    main()
