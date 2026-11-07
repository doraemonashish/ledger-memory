"""Generate tests/fixtures/mini_longmemeval.json: a tiny synthetic dataset in the
exact LongMemEval file format (same fields, date format and has_answer labels), so
the harness can be tested offline. It is NOT LongMemEval data."""

from __future__ import annotations

import json
import random
from pathlib import Path

FILLERS = [
    [("user", "Can you explain how photosynthesis works?"),
     ("assistant", "Plants turn light, water and carbon dioxide into glucose and oxygen.")],
    [("user", "What's a good way to learn SQL joins?"),
     ("assistant", "Start with inner joins on two small tables, then try left joins.")],
    [("user", "Give me a quick summary of the French Revolution."),
     ("assistant", "It began in 1789 and ended the absolute monarchy in France.")],
    [("user", "How do I make my code more readable?"),
     ("assistant", "Use clear names, small functions and consistent formatting.")],
    [("user", "What causes rainbows?"),
     ("assistant", "Sunlight refracts and reflects inside raindrops, splitting into colours.")],
]

SPECS = [
    ("single-session-user", "What is the name of my dog?", "Max",
     [[("user", "I adopted a beagle last month and named him Max.", True),
       ("assistant", "Max is a lovely name for a beagle!", False)]]),
    ("single-session-user", "What instrument am I learning?", "the cello",
     [[("user", "I have started learning the cello at a music school near my office.", True),
       ("assistant", "The cello is a great choice.", False)]]),
    ("single-session-assistant", "Which hill station did you suggest for my trip?", "Kodaikanal",
     [[("user", "I want a quiet hill station for a long weekend in May.", False),
       ("assistant", "I suggest Kodaikanal, it is calm and has lovely lake walks.", True)]]),
    ("single-session-assistant", "What book did you recommend for learning statistics?",
     "The Art of Statistics",
     [[("user", "Any book to learn statistics intuitively?", False),
       ("assistant", "I recommend The Art of Statistics by David Spiegelhalter.", True)]]),
    ("single-session-preference", "Can you suggest a dinner recipe for tonight?",
     "The user would prefer vegan recipes.",
     [[("user", "I am vegan, so I never eat dairy or eggs.", True),
       ("assistant", "Got it, I will keep that in mind.", False)]]),
    ("single-session-preference", "Any weekend activity ideas for me?",
     "The user would prefer outdoor activities like hiking.",
     [[("user", "I love hiking and being outdoors on weekends.", True),
       ("assistant", "Hiking is great exercise.", False)]]),
    ("multi-session", "How many plants did I buy in total?", "5",
     [[("user", "I bought 2 plants for my balcony today.", True),
       ("assistant", "Nice, balcony plants brighten a home.", False)],
      [("user", "I bought 3 more plants at the weekend market.", True),
       ("assistant", "Your balcony garden is growing!", False)]]),
    ("multi-session", "How many countries have I visited this year?", "3",
     [[("user", "I just got back from Japan, my first trip this year.", True),
       ("assistant", "Welcome back!", False)],
      [("user", "I visited Vietnam and Thailand on one trip last week.", True),
       ("assistant", "Two countries in one trip, impressive.", False)]]),
    ("knowledge-update", "Where do I work now?", "Flipkart",
     [[("user", "I work at Infosys as a data analyst.", True),
       ("assistant", "That sounds interesting.", False)],
      [("user", "I left Infosys and joined Flipkart this month.", True),
       ("assistant", "Congratulations on the new job at Flipkart!", False)]]),
    ("knowledge-update", "How many push-ups can I do now?", "40",
     [[("user", "I can do 20 push-ups in a row.", True),
       ("assistant", "Good baseline.", False)],
      [("user", "Update: I can now do 40 push-ups in a row.", True),
       ("assistant", "Doubling is great progress.", False)]]),
    ("temporal-reasoning", "How many days ago did I start guitar lessons?", "14 days",
     [[("user", "I started guitar lessons today!", True),
       ("assistant", "Exciting, enjoy learning guitar.", False)]]),
    ("temporal-reasoning", "Which did I do first, the pottery class or the salsa class?",
     "the pottery class",
     [[("user", "I took my first pottery class this morning.", True),
       ("assistant", "Pottery is relaxing.", False)],
      [("user", "I went to a salsa class tonight.", True),
       ("assistant", "Salsa is fun.", False)]]),
]


def main() -> None:
    rng = random.Random(7)
    items = []
    for n, (qtype, q, a, evid) in enumerate(SPECS):
        sessions, ids, dates = [], [], []
        evid_pos = sorted(rng.sample(range(6), len(evid)))
        if "days ago" in q:
            evid_pos = [0]          # 2023-03-01, so the gold answer (14 days) holds
        ei = 0
        answer_ids = []
        for day in range(6):
            date = f"2023/03/{1 + day * 2:02d} (Wed) 10:{day:02d}"
            if ei < len(evid) and day == evid_pos[ei]:
                turns = [{"role": r, "content": c, **({"has_answer": True} if h else {})}
                         for r, c, h in evid[ei]]
                sid = f"answer_{n}_{ei}"
                answer_ids.append(sid)
                ei += 1
            else:
                f = FILLERS[(n + day) % len(FILLERS)]
                turns = [{"role": r, "content": c} for r, c in f]
                sid = f"filler_{n}_{day}"
            sessions.append(turns)
            ids.append(sid)
            dates.append(date)
        items.append({"question_id": f"fx{n:03d}", "question_type": qtype, "question": q,
                      "answer": a, "question_date": "2023/03/15 (Wed) 12:00",
                      "haystack_session_ids": ids, "haystack_dates": dates,
                      "haystack_sessions": sessions, "answer_session_ids": answer_ids})
    # Two abstention questions (false premise), built on existing haystacks.
    for k, (src, q) in enumerate([(0, "What is the name of my cat?"),
                                  (8, "Where did I work before Infosys?")]):
        it = json.loads(json.dumps(items[src]))
        it.update({"question_id": f"fx{100 + k:03d}_abs", "question": q,
                   "answer": "The user never mentioned this."})
        items.append(it)
    out = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "mini_longmemeval.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, indent=1), encoding="utf-8", newline="\n")
    print(f"wrote {len(items)} questions to {out}")


if __name__ == "__main__":
    main()
