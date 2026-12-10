"""Fictional gym class schedule and member workout log."""

GYM_NAME = "FitLab Gym"

# Simulated class schedule. "spots_left" is the only mutable-looking state and
# stays fixed for the duration of the lab.
CLASSES = {
    "Morning HIIT": {"time": "07:00", "coach": "Dana", "spots_left": 4},
    "Yoga Flow": {"time": "09:30", "coach": "Maya", "spots_left": 0},
    "Strength Basics": {"time": "18:00", "coach": "Omar", "spots_left": 6},
    "Spin Express": {"time": "19:00", "coach": "Lena", "spots_left": 2},
}

# Simulated workout log, newest first.
WORKOUTS = [
    {
        "date": "2026-12-09",
        "activity": "Mobility & stretching",
        "duration_min": 20,
        "effort": "easy",
        "notes": "hips and shoulders",
    },
    {
        "date": "2026-12-08",
        "activity": "Morning HIIT",
        "duration_min": 30,
        "effort": "hard",
        "notes": "short intervals, rowing and burpees",
    },
    {
        "date": "2026-12-06",
        "activity": "Upper-body strength",
        "duration_min": 50,
        "effort": "moderate",
        "notes": "bench press, rows, overhead press",
    },
    {
        "date": "2026-12-04",
        "activity": "Yoga Flow",
        "duration_min": 45,
        "effort": "easy",
        "notes": "balance and breathing",
    },
]


def _class_key(name: str) -> str:
    return " ".join(name.strip().lower().split())


_CLASS_LOOKUP = {_class_key(name): (name, info) for name, info in CLASSES.items()}


def list_classes() -> list[dict]:
    """List every gym class with its time, coach, and spots left."""
    return [{"name": name, **info} for name, info in CLASSES.items()]


def check_class_availability(class_name: str) -> int | None:
    """Return spots left in a class. None means the class is not offered."""
    found = _CLASS_LOOKUP.get(_class_key(class_name))
    return found[1]["spots_left"] if found else None


def get_recent_workouts(limit: int = 3) -> list[dict]:
    """Return the newest workouts from the simulated member log, newest first."""
    count = max(1, min(limit, len(WORKOUTS)))
    return [dict(workout) for workout in WORKOUTS[:count]]
