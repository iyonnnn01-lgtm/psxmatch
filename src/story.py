"""Claude selftest story: office (trigger wipe) -> street."""
FPS = 30
TOTAL = 120
SHOTS = [
    {"place": "office", "start": 0,  "end": 59,  "modes": ["HIGHLIGHT"]},
    {"place": "street", "start": 60, "end": 119, "link": "trigger", "modes": []},
]
