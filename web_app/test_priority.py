# test_priority.py
import heapq
from datetime import datetime

def key(task):
    # task = dict with id, urgency, deadline (ordinal), created_ts
    return (-task["urgency"], task["deadline"], task["created_ts"], task["id"])

def rank(tasks):
    heap = []
    for t in tasks:
        heapq.heappush(heap, (key(t), t))
    out = []
    while heap:
        out.append(heapq.heappop(heap)[1])
    return out

def run_tests():
    tasks = [
        {"id": 1, "urgency": 3, "deadline": 10, "created_ts": 1000},
        {"id": 2, "urgency": 5, "deadline": 30, "created_ts":  900},
        {"id": 3, "urgency": 5, "deadline": 20, "created_ts": 1100},
        {"id": 4, "urgency": 5, "deadline": 20, "created_ts":  800},
    ]
    ranked = rank(tasks)

    # urgency=5 should come before urgency=3
    assert ranked[0]["urgency"] == 5
    assert ranked[-1]["urgency"] == 3

    # among urgency=5, earlier deadline (20) before later deadline (30)
    first_deadlines = [t["deadline"] for t in ranked if t["urgency"] == 5]
    assert first_deadlines[0] == 20
    assert first_deadlines[-1] == 30

    # tie on urgency and deadline -> earlier created_ts first
    top20 = [t for t in ranked if t["urgency"] == 5 and t["deadline"] == 20]
    assert top20[0]["created_ts"] == 800
    assert top20[1]["created_ts"] == 1100

if __name__ == "__main__":
    run_tests()
    print("All tests passed.")
