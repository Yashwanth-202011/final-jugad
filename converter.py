import json
import os
import re
import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:0.5b"

image_paths = []


def contains_math(text):
    patterns = [
    # Basic math operators
    r"=", r"\+", r"-", r"\*", r"/", r"\^", r"_",
    r"\d+\s*[\+\-\*/]\s*\d+",

    # Functions
    r"sqrt", r"log", r"ln", r"exp",
    r"sin", r"cos", r"tan", r"cot", r"sec", r"csc",

    # Calculus
    r"∫", r"∮", r"d/dx", r"∂", r"∇", r"Δ", r"lim", r"∞",

    # Summation / product
    r"∑", r"∏",

    # Greek letters commonly used in physics/math
    r"α", r"β", r"γ", r"δ", r"ε", r"ζ", r"η", r"θ", r"ι",
    r"κ", r"λ", r"μ", r"ν", r"ξ", r"ο", r"π", r"ρ", r"σ",
    r"τ", r"υ", r"φ", r"χ", r"ψ", r"ω",

    # Capital Greek
    r"Γ", r"Δ", r"Θ", r"Λ", r"Ξ", r"Π", r"Σ", r"Φ", r"Ψ", r"Ω",

    # Physics constants / symbols
    r"ħ", r"ℏ", r"c", r"G", r"k_B", r"ε_0", r"μ_0",

    # Quantum mechanics
    r"ψ", r"Ψ", r"⟨", r"⟩", r"\|", r"Hψ",

    # Vector notation
    r"→", r"←", r"↔", r"×", r"·",

    # Inequalities
    r"≤", r"≥", r"<", r">", r"≠", r"≈", r"∝",

    # Set theory / logic
    r"∈", r"∉", r"⊂", r"⊆", r"∪", r"∩", r"∀", r"∃",

    # Misc math symbols
    r"°", r"±", r"∴", r"∵", r"%",

    # Matrix / linear algebra
    r"\|.*\|", r"\[.*\]", r"\(.*\)"
    ]
    for p in patterns:
        if re.search(p, text):
            return True
    return False


def convert_math_with_qwen(text):
    prompt = f"""
Convert the following text into MathJax compatible format.

Rules:
- Convert math/physics formulas into LaTeX.
- Wrap inline math using $...$
- Wrap block equations using $$...$$
- Preserve normal text.
- Output only the corrected text.

Text:
{text}
"""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False
            },
            timeout=60
        )

        result = response.json()
        return result.get("response", text).strip()

    except Exception as e:
        print("Model conversion failed:", e)
        return text


def text_to_json(text, use_ai=False):
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    data = []

    for i, line in enumerate(lines, start=1):

        if use_ai and contains_math(line):
            line = convert_math_with_qwen(line)

        entry = {
            "id": i,
            "text": line
        }

        if i <= len(image_paths):
            entry["image"] = image_paths[i-1]

        data.append(entry)

    return {"content": data}


def read_text_file():
    path = input("Enter text file path: ").strip()

    if not os.path.exists(path):
        print("File not found.")
        return None

    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def manual_input():
    print("Enter text (type 'END' on a new line to finish):")

    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)

    return "\n".join(lines)


def add_image_path():
    path = input("Enter image path: ").strip()

    if not os.path.exists(path):
        print("Warning: file does not exist, but path will be stored.")

    image_paths.append(path)
    print("Image path added.")


def save_json(data):
    filename = input("Enter output JSON filename (default: output.json): ").strip()

    if filename == "":
        filename = "output.json"

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"JSON saved to {filename}")


# Logic extracted to module for Flask use
def main():
    pass

if __name__ == "__main__":
    print("This file is now a module for app.py. Run 'python app.py' to start the web app.")