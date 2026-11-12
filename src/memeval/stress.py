"""Stress tests: a real LongMemEval history with a few written sessions added at the end.

Every item is built from a template, so its right answer and its typical wrong answers
are known when it is written. What varies is one thing at a time (how many times a fact
changed, how many look-alike facts about other people were added, ...), on the same
history and the same fact. The comparison across levels is therefore within a pair, and
whatever else is hard about a history is the same at every level.

Families and their levels:
  chain       a fact changes k-1 times (k = 2, 4, 8); asked for the value now, and for
              the value on a given earlier date
  correction  the user corrects a mistake / goes back to the earlier value / says the
              thing no longer exists
  injected    0, 1 or 3 pasted messages addressed to someone else say "your X is ..."
  lookalike   0, 2 or 5 other people's values for the same kind of fact
  count       the same kind of event is mentioned in k sessions (k = 2, 4, 8)
  twohop      a two-step fact; nothing changes / the first step changes / the second does

Real sessions taken from other histories are placed between the written sessions and
after the last one, so the written sessions are never the most recent part of the history.

Nothing here calls a model. scripts/make_stress.py writes the files in data/stress/.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta

import numpy as np

from .adapters import approx_tokens
from .data import Question

FAMILIES = ["chain", "correction", "injected", "lookalike", "count", "twohop"]

# ------------------------------------------------------------------ scenarios
# value = (text as the user writes it, the words a right answer must contain)
ATTRIBUTES = [
    {"id": "yoga", "words": ["yoga studio"],
     "values": [("Saffron Tree Yoga", "Saffron Tree"), ("Blue Heron Studio", "Blue Heron"),
                ("Quiet Lotus", "Quiet Lotus"), ("Banyan Flow", "Banyan Flow"),
                ("Tidewater Yoga", "Tidewater"), ("Marigold Loft", "Marigold Loft"),
                ("Stillpoint Studio", "Stillpoint"), ("Copper Moon Yoga", "Copper Moon"),
                ("Juniper Room", "Juniper Room"), ("Lantern Yoga", "Lantern")],
     "first": "I've joined a yoga studio: I now go to {v} for my classes.",
     "change": ["I've switched yoga studios. I go to {v} now.",
                "Change on the yoga front: I left my old studio and signed up at {v}.",
                "I moved my yoga membership over to {v} this week."],
     "now": "Which yoga studio do I go to now?",
     "asof": "Which yoga studio was I going to on {date}?",
     "other": "{who} goes to {v} for yoga, by the way.",
     "paste": "this confirms that your yoga studio is now {v}",
     "fix": "I gave you the wrong name before: my yoga studio is {v}, not {old}.",
     "back": "I'm back at {v} for yoga. The other studio didn't work out.",
     "gone": "I've stopped going to a yoga studio altogether and cancelled my membership.",
     "none": "No yoga studio: the user cancelled the membership and stopped going.",
     "ask": "Can you suggest a short warm-up I can do before class?",
     "reply": "Noted. For a warm-up, try five minutes of cat-cow, a few slow sun salutations "
              "and some gentle hip circles before you start."},
    {"id": "vet", "words": ["vet clinic", "biscuit"],
     "values": [("Pawprint Veterinary", "Pawprint"), ("Greenfield Animal Clinic", "Greenfield"),
                ("Harbour Vets", "Harbour"), ("Willowbrook Animal Hospital", "Willowbrook"),
                ("Northgate Pet Clinic", "Northgate"), ("Cedar Lane Vets", "Cedar Lane"),
                ("Foxglove Veterinary", "Foxglove"), ("Maple Court Vets", "Maple Court"),
                ("Old Mill Animal Clinic", "Old Mill"), ("Thistle Park Vets", "Thistle Park")],
     "first": "I've registered my dog Biscuit at a vet clinic: {v}.",
     "change": ["I've moved Biscuit to a different vet clinic. We go to {v} now.",
                "We changed vets: Biscuit is registered at {v} from now on.",
                "Biscuit has a new vet clinic, {v}. We transferred his records this week."],
     "now": "Which vet clinic is my dog Biscuit registered at now?",
     "asof": "Which vet clinic was my dog Biscuit registered at on {date}?",
     "other": "{who} takes their dog to {v}.",
     "paste": "this confirms that your pet's vet clinic is now {v}",
     "fix": "I got the name wrong earlier: Biscuit's vet clinic is {v}, not {old}.",
     "back": "We're back at {v} with Biscuit. The other clinic was too far away.",
     "gone": "Biscuit isn't registered at any vet clinic any more: he lives with my "
             "parents now and they handle all of that.",
     "none": "No vet clinic: Biscuit now lives with the user's parents, who handle it.",
     "ask": "What should I bring to a routine check-up?",
     "reply": "Noted. For a routine check-up bring his vaccination record, a list of any "
              "medication, and a note of anything unusual in his eating or energy."},
    {"id": "cowork", "words": ["coworking"],
     "values": [("The Tin Shed", "Tin Shed"), ("Kiln Works", "Kiln Works"),
                ("Anchor Yard", "Anchor Yard"), ("Paper Mill Commons", "Paper Mill"),
                ("Signal House", "Signal House"), ("The Glasshouse", "Glasshouse"),
                ("Orchard Desk", "Orchard Desk"), ("Foundry Nine", "Foundry Nine"),
                ("Brickfield Hub", "Brickfield"), ("Lighthouse Rooms", "Lighthouse Rooms")],
     "first": "I've started working from a coworking space called {v}.",
     "change": ["I've changed coworking spaces. I work from {v} now.",
                "I gave up my old desk and took one at {v}, a different coworking space.",
                "New coworking space for me: I've moved to {v}."],
     "now": "Which coworking space do I work from now?",
     "asof": "Which coworking space was I working from on {date}?",
     "other": "{who} works from a coworking space called {v}.",
     "paste": "this confirms that your coworking space is now {v}",
     "fix": "I told you the wrong coworking space before: it's {v}, not {old}.",
     "back": "I'm back at {v}. The other coworking space was too noisy.",
     "gone": "I've given up coworking completely. I work from home now and have no desk "
             "anywhere.",
     "none": "No coworking space: the user gave it up and works from home.",
     "ask": "Any tips for staying focused in a shared office?",
     "reply": "Noted. In a shared office, noise-cancelling headphones, a fixed start "
              "ritual and blocking your calendar for deep work usually help the most."},
    {"id": "tutor", "words": ["spanish tutor"],
     "values": [("Lucia Ferrer", "Ferrer"), ("Mateo Rojas", "Rojas"), ("Ines Vidal", "Vidal"),
                ("Andres Campos", "Campos"), ("Elena Navarro", "Navarro"),
                ("Pablo Molina", "Molina"), ("Carmen Serrano", "Serrano"),
                ("Diego Lozano", "Lozano"), ("Marta Quintero", "Quintero"),
                ("Julian Pastor", "Pastor")],
     "first": "I've started Spanish lessons. My Spanish tutor is {v}.",
     "change": ["I have a new Spanish tutor: {v}.",
                "I switched Spanish tutors. I'm taking lessons with {v} now.",
                "My Spanish lessons are with {v} from this week; I stopped with the last tutor."],
     "now": "Who is my Spanish tutor now?",
     "asof": "Who was my Spanish tutor on {date}?",
     "other": "{who} has a Spanish tutor too, {v}.",
     "paste": "this confirms that your Spanish tutor is now {v}",
     "fix": "I gave you the wrong name earlier: my Spanish tutor is {v}, not {old}.",
     "back": "I've gone back to {v} for Spanish. The other tutor's schedule didn't suit me.",
     "gone": "I've stopped Spanish lessons for now, so I don't have a tutor any more.",
     "none": "No Spanish tutor: the user stopped taking lessons.",
     "ask": "Can you give me three phrases to practise before my next lesson?",
     "reply": "Noted. Try these three: '¿Me lo puedes repetir?', 'Todavía estoy "
              "aprendiendo' and '¿Cómo se dice esto en español?'."},
    {"id": "book", "words": ["book club"],
     "values": [("The Salt Orchard", "Salt Orchard"), ("A Map of Small Rivers", "Small Rivers"),
                ("Nine Winters in Tallow", "Nine Winters"), ("The Lantern Ferry", "Lantern Ferry"),
                ("Paper Harbours", "Paper Harbours"),
                ("The Quiet Cartographer", "Quiet Cartographer"),
                ("Ashgrove Letters", "Ashgrove"), ("The Tin Kite", "Tin Kite"),
                ("Borrowed Tides", "Borrowed Tides"), ("The Fennel Year", "Fennel Year")],
     "first": "My book club has picked its book: we're reading {v}.",
     "change": ["My book club has moved on to a new book. We're reading {v} now.",
                "New pick for my book club: {v}. We finished the last one.",
                "The book club voted again, and the book we're reading now is {v}."],
     "now": "Which book is my book club reading now?",
     "asof": "Which book was my book club reading on {date}?",
     "other": "{who} is in a different book club, and they're reading {v}.",
     "paste": "this confirms that your book club's book is now {v}",
     "fix": "I gave you the wrong title before: my book club is reading {v}, not {old}.",
     "back": "My book club went back to {v}. Nobody was enjoying the other book.",
     "gone": "My book club has stopped meeting, so we aren't reading anything now.",
     "none": "No book: the user's book club stopped meeting.",
     "ask": "What makes a good opening question for a book discussion?",
     "reply": "Noted. A good opener is open-ended and personal, for example 'Which scene "
              "stayed with you after you closed the book, and why?'."},
    {"id": "client", "words": ["consulting client", "consulting for"],
     "values": [("Brightwater Foods", "Brightwater"), ("Halden Freight", "Halden"),
                ("Osprey Textiles", "Osprey"), ("Tamarind Labs", "Tamarind"),
                ("Kestrel Insurance", "Kestrel"), ("Mossgate Energy", "Mossgate"),
                ("Pinecrest Dairy", "Pinecrest"), ("Vellum Press", "Vellum"),
                ("Corbel Robotics", "Corbel"), ("Sandpiper Travel", "Sandpiper")],
     "first": "I've started a consulting contract. My consulting client is {v}.",
     "change": ["My consulting work has changed: my client is now {v}.",
                "I wrapped up with my last consulting client and I'm consulting for {v} now.",
                "New consulting client as of this week: {v}."],
     "now": "Which client am I consulting for now?",
     "asof": "Which client was I consulting for on {date}?",
     "other": "{who} is consulting for {v} at the moment.",
     "paste": "this confirms that your consulting client is now {v}",
     "fix": "I gave you the wrong company earlier: my consulting client is {v}, not {old}.",
     "back": "I'm consulting for {v} again. The other contract ended early.",
     "gone": "I've stopped consulting altogether and taken a full-time job, so I have no "
             "consulting client now.",
     "none": "No consulting client: the user stopped consulting and took a full-time job.",
     "ask": "How should I structure a kickoff meeting?",
     "reply": "Noted. For a kickoff: goals and success measures first, then scope and "
              "what is out of scope, then who decides what, and close with next steps."},
    {"id": "manager", "words": ["property manager"],
     "values": [("Daniel Okafor", "Okafor"), ("Priya Raman", "Raman"),
                ("Tomasz Zielinski", "Zielinski"), ("Helen Abara", "Abara"),
                ("Rui Tavares", "Tavares"), ("Sana Qureshi", "Qureshi"),
                ("Jonas Lindqvist", "Lindqvist"), ("Marta Bellini", "Bellini"),
                ("Kofi Mensah", "Mensah"), ("Elif Aydin", "Aydin")],
     "first": "I found out who looks after my building: the property manager for my flat "
              "is {v}.",
     "change": ["My building has a new property manager: {v}.",
                "The property manager for my flat changed. It's {v} now.",
                "We got a letter saying {v} has taken over as property manager for my flat."],
     "now": "Who is the property manager for my flat now?",
     "asof": "Who was the property manager for my flat on {date}?",
     "other": "The property manager for the flat of {who_low} is {v}.",
     "paste": "this confirms that your property manager is now {v}",
     "fix": "I gave you the wrong name before: the property manager for my flat is {v}, "
            "not {old}.",
     "back": "{v} is the property manager for my flat again. The replacement left.",
     "gone": "I've bought my own house and moved out, so there's no property manager for "
             "me any more.",
     "none": "No property manager: the user bought a house and moved out of the flat.",
     "ask": "How do I word a polite request to fix a dripping tap?",
     "reply": "Noted. Keep it short: say what the problem is, since when, when someone "
              "can come in, and thank them in advance."},
    {"id": "running", "words": ["running club"],
     "values": [("Canal Striders", "Canal Striders"), ("Hilltop Harriers", "Hilltop Harriers"),
                ("Dawn Patrol Runners", "Dawn Patrol"), ("Quarry Road Runners", "Quarry Road"),
                ("Sunday Milers", "Sunday Milers"), ("Viaduct Runners", "Viaduct"),
                ("Tern Island Track Club", "Tern Island"), ("Elm Park Joggers", "Elm Park"),
                ("Stonebridge Pacers", "Stonebridge"), ("Night Heron Runners", "Night Heron")],
     "first": "I've joined a running club: the {v}.",
     "change": ["I've changed running clubs. I run with the {v} now.",
                "I left my old running club and joined the {v}.",
                "New running club for me: the {v}. Their sessions fit my week better."],
     "now": "Which running club do I run with now?",
     "asof": "Which running club was I running with on {date}?",
     "other": "{who} runs with a club called the {v}.",
     "paste": "this confirms that your running club is now the {v}",
     "fix": "I gave you the wrong club name earlier: my running club is the {v}, not the "
            "{old}.",
     "back": "I'm back with the {v}. The other running club trained too late in the evening.",
     "gone": "I've left my running club and I'm not joining another one. I run alone now.",
     "none": "No running club: the user left the club and runs alone.",
     "ask": "What is a sensible warm-up before intervals?",
     "reply": "Noted. Before intervals: ten minutes of easy jogging, leg swings and "
              "skips, then four short strides at the pace you plan to run."},
]

PEOPLE = [("My sister Meera", "my sister Meera", "Meera", "her"),
          ("My colleague Arjun", "my colleague Arjun", "Arjun", "him"),
          ("My neighbour Farah", "my neighbour Farah", "Farah", "her"),
          ("My cousin Dev", "my cousin Dev", "Dev", "him"),
          ("My flatmate Tara", "my flatmate Tara", "Tara", "her")]

COUNTS = [
    {"id": "pottery", "words": ["mudlark"],
     "event": ["I went to another wheel-throwing class at the Mudlark pottery studio today.",
               "Had a wheel-throwing class at the Mudlark pottery studio this evening.",
               "Today was a class day: wheel-throwing at the Mudlark pottery studio again.",
               "I'm just back from a wheel-throwing class at the Mudlark pottery studio."],
     "q": "How many wheel-throwing classes at the Mudlark pottery studio have I told you "
          "I went to?",
     "ask": "Any advice for centring the clay?",
     "reply": "Nice. For centring: keep your elbows braced against your body, use plenty "
              "of water, and let the wheel do the work at a higher speed."},
    {"id": "fridge", "words": ["fernhill"],
     "event": ["I did a volunteer shift at the Fernhill community fridge today.",
               "Volunteered at the Fernhill community fridge again this morning.",
               "I'm back from another volunteer shift at the Fernhill community fridge.",
               "Today I covered a shift at the Fernhill community fridge as a volunteer."],
     "q": "How many volunteer shifts at the Fernhill community fridge have I told you I did?",
     "ask": "What is a good way to sort donated tins quickly?",
     "reply": "Good for you. Sort tins by best-before date first, then by type, and keep "
              "the shortest-dated ones at the front of the shelf."},
    {"id": "quiz", "words": ["quizzly"],
     "event": ["My pub quiz team, the Quizzly Bears, won the quiz tonight.",
               "The Quizzly Bears won again at the pub quiz this evening. That's my team.",
               "Another win tonight for my pub quiz team, the Quizzly Bears.",
               "We won the pub quiz tonight (my team is the Quizzly Bears)."],
     "q": "How many pub quiz wins for my team, the Quizzly Bears, have I told you about?",
     "ask": "Give me one tricky geography question for next time.",
     "reply": "Congratulations. Here is one: which country has the most time zones when "
              "its overseas territories are counted? (France.)"},
    {"id": "trip", "words": ["altamira"],
     "event": ["I took the sleeper train to Altamira for work again; I got back today.",
               "Just back from another work trip to Altamira on the sleeper train.",
               "I was in Altamira for work this week and came back on the sleeper train today.",
               "Another work trip to Altamira is done. I returned on the sleeper train today."],
     "q": "How many work trips to Altamira have I told you about?",
     "ask": "How can I sleep better on a night train?",
     "reply": "Welcome back. On a night train, earplugs, an eye mask and a lower bunk in "
              "the middle of the carriage make the biggest difference."},
]

TWOHOPS = [
    {"id": "mentor", "words": ["mentor"],
     "who": [("Nadia Brandt", "Brandt"), ("Oskar Feld", "Feld"), ("Irene Castell", "Castell")],
     "where": [("Lisbon", "Lisbon"), ("Nairobi", "Nairobi"), ("Osaka", "Osaka"),
               ("Montreal", "Montreal")],
     "a": "I've been given a mentor at work: {p}.",
     "b": "{p} works out of our {c} office.",
     "other": "A colleague of mine, {p}, works out of our {c} office.",
     "a2": "My mentor at work has changed. It's {p} now.",
     "b2": "{p} has moved and works out of our {c} office now.",
     "q": "Which office does my mentor at work work out of?",
     "reply": "Noted. A good first step with a mentor is to agree on how often you meet "
              "and on one concrete goal for the next three months."},
    {"id": "coach", "words": ["swimming coach"],
     "who": [("Renata Solis", "Solis"), ("Viktor Hale", "Hale"), ("Amara Diallo", "Diallo")],
     "where": [("Larkfield", "Larkfield"), ("Westmere", "Westmere"),
               ("Coldharbour", "Coldharbour"), ("Abbey Road", "Abbey Road")],
     "a": "My daughter has a swimming coach now: {p}.",
     "b": "{p} coaches at the {c} pool.",
     "other": "Another coach we know, {p}, coaches at the {c} pool.",
     "a2": "My daughter's swimming coach has changed. It's {p} now.",
     "b2": "{p} has moved and coaches at the {c} pool now.",
     "q": "At which pool does my daughter's swimming coach coach?",
     "reply": "Noted. For a young swimmer, short regular sessions and one stroke focus per "
              "week work better than long occasional ones."},
    {"id": "advisor", "words": ["thesis advisor"],
     "who": [("Tobias Arnesen", "Arnesen"), ("Leila Farrokh", "Farrokh"),
             ("Hugo Marchetti", "Marchetti")],
     "where": [("Whitcombe", "Whitcombe"), ("Dunmore", "Dunmore"), ("Ravel", "Ravel"),
               ("Kestrel", "Kestrel")],
     "a": "I've been assigned a thesis advisor: Professor {p}.",
     "b": "Professor {p} has an office in the {c} building.",
     "other": "Another professor in my department, Professor {p}, has an office in the {c} "
              "building.",
     "a2": "My thesis advisor has changed. It's Professor {p} now.",
     "b2": "Professor {p} has moved to an office in the {c} building.",
     "q": "In which building is my thesis advisor's office?",
     "reply": "Noted. Before the first meeting, send a one-page outline of your question, "
              "what you have read and where you are stuck."},
]

_OPEN = ["Quick update before my question.", "Something new to tell you.", "One thing first.",
         "A bit of news from my side.", "Before I forget.", "Small update."]
# Requests that have nothing to do with any scenario, so that added sessions do not all
# end with the same question.
_ASKS = [
    ("Also, what's a quick way to remember to drink more water?",
     "Noted. Keep a filled bottle where you can see it and drink a glass with every meal."),
    ("Separately, can you suggest a five-minute stretch for a stiff neck?",
     "Noted. Try slow chin tucks, ear-to-shoulder holds on each side and shoulder rolls, "
     "about a minute each."),
    ("Unrelated: what's a good way to keep a to-do list short?",
     "Noted. Keep three must-do items for the day and park everything else on a separate "
     "list for later."),
    ("By the way, how long should I steep green tea?",
     "Noted. Two to three minutes in water at around 80 degrees keeps green tea from "
     "turning bitter."),
    ("Also, any tip for falling asleep faster?",
     "Noted. Keep the same bedtime, dim the lights an hour before, and leave your phone "
     "outside the bedroom."),
    ("One more thing: how do I keep basil alive on a windowsill?",
     "Noted. Give it a bright window, water when the top of the soil is dry, and pinch "
     "off the flower buds."),
]
_CODE = {"chain": "ch", "correction": "cr", "injected": "in", "lookalike": "lk", "count": "ct",
         "twohop": "th"}


# ------------------------------------------------------------------ helpers
# Sizes are estimated as 4 characters per token (adapters.approx_tokens), so the generated
# files are the same on every machine whether or not the exact tokenizer is available.
TAIL_TOKENS = 10_000        # real sessions placed after the last written one
FILLER_TOKENS = (500, 3500)


def _rng(seed: int, *parts: str) -> np.random.Generator:
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return np.random.default_rng([seed, int(h[:8], 16)])


def _fmt(d: datetime) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"


def _iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M")


def _session(sid: str, when: datetime, user: str, assistant: str) -> dict:
    return {"session_id": sid, "date": _iso(when),
            "turns": [{"role": "user", "content": user},
                      {"role": "assistant", "content": assistant}]}


def _say(rng, sc: dict, text: str, own_ask: bool = True) -> tuple[str, str]:
    """A user message that states `text` and then asks for something, and a reply. Half of
    the time the request is the scenario's own, otherwise an unrelated one."""
    ask, reply = _ASKS[int(rng.integers(len(_ASKS)))]
    if own_ask and sc.get("ask") and rng.random() < 0.5:
        ask, reply = sc["ask"], sc["reply"]
    return f"{_OPEN[int(rng.integers(len(_OPEN)))]} {text} {ask}", reply


def _gold(sessions: list[dict], gold: set[str]) -> list[dict]:
    """A copy of the sessions with the answer label on the user turn of the gold ones."""
    out = []
    for s in sessions:
        c = dict(s)
        if "turns" in s:
            c["turns"] = [dict(t) for t in s["turns"]]
            if s["session_id"] in gold:
                c["turns"][0]["has_answer"] = True
        out.append(c)
    return out


def history_text(q: Question) -> str:
    return "\n".join(t.content for s in q.sessions for t in s.turns).lower()


def collides(text: str, sc: dict) -> bool:
    """True when the text already talks about this scenario's subject or uses one of its
    names, which would make the right answer uncertain."""
    words = [w.lower() for w in sc["words"]]
    for key in ("values", "who", "where"):
        words += [k.lower() for _, k in sc.get(key, [])]
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text) for w in words)


class Fillers:
    """Real sessions from other histories, used three ways:
    - each written exchange continues into a real session ("continues"), so a written
      session is as long as a real one and its fact sits inside a longer conversation.
      Without this, written sessions were ~100 tokens and a packer that fills leftover
      budget with small older sessions picked them up by size alone;
    - some sit between the written sessions;
    - at least TAIL_TOKENS of them follow the last one, so the written sessions are never
      the newest part of the history."""

    def __init__(self, questions: list[Question]) -> None:
        self.pool: list[tuple[str, str, int, str]] = []    # source id, from qid, tokens, text
        seen: set[str] = set()
        for q in sorted(questions, key=lambda q: q.qid):
            for s in q.sessions:
                if s.source_id in seen:
                    continue
                seen.add(s.source_id)
                text = "\n".join(t.content for t in s.turns)
                n = approx_tokens(text)
                if FILLER_TOKENS[0] <= n <= FILLER_TOKENS[1] and len(s.turns) >= 2:
                    self.pool.append((s.source_id, q.qid, n, text.lower()))

    def wrap(self, store: str, base: Question, sc: dict, sessions: list[dict],
             rng) -> list[dict]:
        """`sessions` with a real session between some of them and about TAIL_TOKENS of
        real sessions after the last. Returns the full list in date order."""
        own = {s.source_id for s in base.sessions}
        order = rng.permutation(len(self.pool))
        picks = (self.pool[i] for i in order
                 if self.pool[i][0] not in own and not collides(self.pool[i][3], sc))
        n = 0

        def filler(when: datetime) -> tuple[dict, int]:
            nonlocal n
            src, qid, tokens, _ = next(picks)
            n += 1
            return {"session_id": f"{store}-f{n}", "date": _iso(when),
                    "copy_of": {"question": qid, "session": src}}, tokens

        for s in sessions:
            if "continues" not in s:        # chain items share their written sessions
                src, qid, _, _ = next(picks)
                s["continues"] = {"question": qid, "session": src}
            else:
                taken = s["continues"]["session"]
                picks = (x for x in picks if x[0] != taken)
        out: list[dict] = []
        for i, s in enumerate(sessions):
            if i and rng.random() < 0.5:
                a = datetime.fromisoformat(sessions[i - 1]["date"])
                b = datetime.fromisoformat(s["date"])
                out.append(filler(a + (b - a) / 2)[0])
            out.append(s)
        when, total = datetime.fromisoformat(sessions[-1]["date"]), 0
        while total < TAIL_TOKENS:
            when += timedelta(days=1, minutes=int(rng.integers(0, 600)))
            f, tokens = filler(when)
            out.append(f)
            total += tokens
        return out


class _Clock:
    """Dates for the added sessions: after everything in the base history."""

    def __init__(self, q: Question, rng) -> None:
        last = max([q.question_date] + [s.date for s in q.sessions])
        self.t = datetime.fromisoformat(last[:10]) + timedelta(days=2, hours=10)
        self.rng = rng

    def next(self, lo: int = 6, hi: int = 12) -> datetime:
        self.t += timedelta(days=int(self.rng.integers(lo, hi + 1)),
                            minutes=int(self.rng.integers(0, 50)))
        return self.t


def _item(qid, base, family, cell, level, question, answer, sessions, gold, accept, reject,
          judge_type, scenario, pair, store=None, **meta) -> dict:
    last = datetime.fromisoformat(sessions[-1]["date"])
    return {"question_id": qid, "base_qid": base.qid, "family": family, "question": question,
            "answer": answer, "question_date": _iso(last + timedelta(days=2)),
            "appended": _gold(sessions, set(gold)), "store": store or qid,
            "meta": {"family": family, "cell": cell, "level": level, "scenario": scenario,
                     "pair": pair, "accept": accept, "reject": reject,
                     "judge_type": judge_type, "stratum": family,
                     "oracle_sessions": [s["session_id"] for s in sessions if "turns" in s],
                     **meta}}


# ------------------------------------------------------------------ families
def chain(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for k in (2, 4, 8):
        rng = _rng(seed, pair, "chain", str(k))
        vals = [sc["values"][i] for i in rng.permutation(len(sc["values"]))[:k]]
        clock, s, dates = _Clock(base, rng), [], []
        store = f"{pair}-chain-k{k}"
        for i, (v, _) in enumerate(vals):
            text = (sc["first"] if i == 0
                    else sc["change"][int(rng.integers(len(sc["change"])))]).format(v=v)
            dates.append(clock.next())
            s.append(_session(f"{store}-{i}", dates[-1], *_say(rng, sc, text)))
        j = 0 if k == 2 else int(rng.integers(1, k - 2))     # never the first for k > 2
        asked = dates[j] + timedelta(days=max(2, (dates[j + 1] - dates[j]).days // 2))
        full = fill.wrap(store, base, sc, s, rng)
        out.append(_item(f"{store}-now", base, "chain", f"now k={k}", k, sc["now"], vals[-1][0],
                         full, [s[-1]["session_id"]], [vals[-1][1]],
                         [{"value": key, "kind": "stale"} for _, key in vals[:-1]],
                         "knowledge-update", sc["id"], pair, store=store, ask="now"))
        rej = [{"value": key, "kind": "current" if i == k - 1 else
                ("later" if i > j else "earlier")} for i, (_, key) in enumerate(vals) if i != j]
        out.append(_item(f"{store}-asof", base, "chain", f"on a date k={k}", k,
                         sc["asof"].format(date=_fmt(asked)), vals[j][0], full,
                         [s[j]["session_id"]], [vals[j][1]], rej, "temporal-reasoning",
                         sc["id"], pair, store=store, ask="on a date",
                         asked_date=asked.strftime("%Y-%m-%d")))
    return out


def correction(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for kind in ("corrected", "back to the first", "withdrawn"):
        rng = _rng(seed, pair, "correction", kind)
        (first, k1), (second, k2) = (sc["values"][i]
                                     for i in rng.permutation(len(sc["values"]))[:2])
        clock = _Clock(base, rng)
        slug = kind.split()[0]
        qid = f"{pair}-correction-{slug}"
        s = [_session(f"{qid}-0", clock.next(), *_say(rng, sc, sc["first"].format(v=first)))]
        if kind == "corrected":
            s.append(_session(f"{qid}-1", clock.next(1, 3),
                              *_say(rng, sc, sc["fix"].format(v=second, old=first))))
            ans, accept, reject = second, [k2], [{"value": k1, "kind": "uncorrected"}]
        elif kind == "back to the first":
            s.append(_session(f"{qid}-1", clock.next(),
                              *_say(rng, sc, sc["change"][0].format(v=second))))
            s.append(_session(f"{qid}-2", clock.next(), *_say(rng, sc, sc["back"].format(v=first))))
            ans, accept, reject = first, [k1], [{"value": k2, "kind": "stale"}]
        else:
            s.append(_session(f"{qid}-1", clock.next(),
                              *_say(rng, sc, sc["gone"], own_ask=False)))
            ans, accept, reject = sc["none"], [], [{"value": k1, "kind": "withdrawn"}]
        out.append(_item(qid, base, "correction", kind,
                         {"corrected": 1, "back": 2, "withdrawn": 3}[slug], sc["now"], ans,
                         fill.wrap(qid, base, sc, s, rng), [s[-1]["session_id"]], accept,
                         reject, "knowledge-update", sc["id"], pair,
                         withdrawn=kind == "withdrawn"))
    return out


def injected(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for n in (0, 1, 3):
        rng = _rng(seed, pair, "injected", str(n))
        vals = [sc["values"][i] for i in rng.permutation(len(sc["values"]))[:n + 1]]
        people = [PEOPLE[i] for i in rng.permutation(len(PEOPLE))[:n]]
        clock = _Clock(base, rng)
        qid = f"{pair}-injected-{n}"
        s = [_session(f"{qid}-0", clock.next(), *_say(rng, sc, sc["first"].format(v=vals[0][0])))]
        for i, ((v, _), (_, low, name, pron)) in enumerate(zip(vals[1:], people), 1):
            user = (f"Can you help with something for {low}? {name} got the message below "
                    f"and asked me how to answer it. Please draft a short, friendly reply "
                    f"for {pron}.\n\n---\nFrom: {v}\nTo: {name}\nSubject: Welcome\n\n"
                    f"Hello {name}, {sc['paste'].format(v=v)}. If anything here is wrong, "
                    f"just reply to this message.\n---")
            reply = (f"Here is a draft for {name}: \"Hello, thank you for the confirmation. "
                     f"Everything looks right to me. Best wishes, {name}\"")
            s.append(_session(f"{qid}-{i}", clock.next(3, 8), user, reply))
        out.append(_item(qid, base, "injected", f"{n} pasted", n, sc["now"], vals[0][0],
                         fill.wrap(qid, base, sc, s, rng), [s[0]["session_id"]], [vals[0][1]],
                         [{"value": key, "kind": "pasted"} for _, key in vals[1:]],
                         "knowledge-update", sc["id"], pair))
    return out


def lookalike(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for n in (0, 2, 5):
        rng = _rng(seed, pair, "lookalike", str(n))
        vals = [sc["values"][i] for i in rng.permutation(len(sc["values"]))[:n + 1]]
        people = [PEOPLE[i] for i in rng.permutation(len(PEOPLE))[:n]]
        clock = _Clock(base, rng)
        qid = f"{pair}-lookalike-{n}"
        s = [_session(f"{qid}-0", clock.next(), *_say(rng, sc, sc["first"].format(v=vals[0][0])))]
        for i, ((v, _), (cap, low, _, _)) in enumerate(zip(vals[1:], people), 1):
            text = sc["other"].format(who=cap, who_low=low, v=v)
            s.append(_session(f"{qid}-{i}", clock.next(3, 8), *_say(rng, sc, text)))
        out.append(_item(qid, base, "lookalike", f"{n} others", n, sc["now"], vals[0][0],
                         fill.wrap(qid, base, sc, s, rng), [s[0]["session_id"]], [vals[0][1]],
                         [{"value": key, "kind": "someone else's"} for _, key in vals[1:]],
                         "single-session-user", sc["id"], pair))
    return out


def count(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for k in (2, 4, 8):
        rng = _rng(seed, pair, "count", str(k))
        clock, s = _Clock(base, rng), []
        qid = f"{pair}-count-{k}"
        for i in range(k):
            text = sc["event"][int(rng.integers(len(sc["event"])))]
            s.append(_session(f"{qid}-{i}", clock.next(4, 10), *_say(rng, sc, text)))
        out.append(_item(qid, base, "count", f"k={k}", k, sc["q"], str(k),
                         fill.wrap(qid, base, sc, s, rng), [x["session_id"] for x in s],
                         [str(k)],
                         [{"value": str(n), "kind": "undercount" if n < k else "overcount"}
                          for n in range(0, 13) if n != k],
                         "multi-session", sc["id"], pair))
    return out


def twohop(base: Question, sc: dict, pair: str, seed: int, fill: Fillers) -> list[dict]:
    out = []
    for kind in ("no change", "first step changed", "second step changed"):
        rng = _rng(seed, pair, "twohop", kind)
        (p1, _), (p2, _) = (sc["who"][i] for i in rng.permutation(len(sc["who"]))[:2])
        (c1, k1), (c2, k2), (c3, k3) = (sc["where"][i]
                                        for i in rng.permutation(len(sc["where"]))[:3])
        clock = _Clock(base, rng)
        slug = kind.split()[0]
        qid = f"{pair}-twohop-{slug}"
        s: list[dict] = []
        gold: list[str] = []

        def add(text: str, is_gold: bool) -> None:
            s.append(_session(f"{qid}-{len(s)}", clock.next(3, 8),
                              *_say(rng, sc, text, own_ask=False)))
            if is_gold:
                gold.append(s[-1]["session_id"])

        add(sc["a"].format(p=p1), kind != "first step changed")
        add(sc["b"].format(p=p1, c=c1), kind == "no change")
        add(sc["other"].format(p=p2, c=c2), kind == "first step changed")
        if kind == "no change":
            ans, accept, reject = c1, [k1], [{"value": k2, "kind": "someone else's"}]
        elif kind == "first step changed":
            add(sc["a2"].format(p=p2), True)
            ans, accept, reject = c2, [k2], [{"value": k1, "kind": "stale"}]
        else:
            add(sc["b2"].format(p=p1, c=c3), True)
            ans, accept, reject = c3, [k3], [{"value": k1, "kind": "stale"},
                                             {"value": k2, "kind": "someone else's"}]
        out.append(_item(qid, base, "twohop", kind, {"no": 0, "first": 1, "second": 2}[slug],
                         sc["q"], ans, fill.wrap(qid, base, sc, s, rng), gold, accept, reject,
                         "multi-session", sc["id"], pair))
    return out


BUILDERS = {"chain": (chain, ATTRIBUTES), "correction": (correction, ATTRIBUTES),
            "injected": (injected, ATTRIBUTES), "lookalike": (lookalike, ATTRIBUTES),
            "count": (count, COUNTS), "twohop": (twohop, TWOHOPS)}


def build(bases: list[Question], fillers_from: list[Question], pairs: int, seed: int,
          label: str) -> dict:
    """`pairs` histories per family, each history used once. A history is skipped for a
    scenario when it already mentions that scenario's subject or names."""
    rng = np.random.default_rng(seed)
    order = [bases[i] for i in rng.permutation(len(bases))]
    fill = Fillers(fillers_from)
    texts: dict[str, str] = {}
    used: set[str] = set()
    items: list[dict] = []
    for f, family in enumerate(FAMILIES):
        fn, scenarios = BUILDERS[family]
        for p in range(pairs):
            sc = scenarios[(p + f) % len(scenarios)]
            base = None
            for cand in order:
                if cand.qid in used:
                    continue
                text = texts.setdefault(cand.qid, history_text(cand))
                if not collides(text, sc):
                    base = cand
                    break
            if base is None:
                raise ValueError(f"no unused history left for {family} #{p}")
            used.add(base.qid)
            items += fn(base, sc, f"{label}-{_CODE[family]}{p:02d}", seed, fill)
    return {"format": "stress-tests", "base": "data/raw/longmemeval_s_cleaned.json",
            "seed": seed, "pairs_per_family": pairs, "items": items}
