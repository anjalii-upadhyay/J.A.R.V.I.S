# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L26-27 def R
# L30-34 def T
# L37-42 def weekday
# L136-137 def tasks
# L140-186 class Home: A temporary Jarvis home with the fixture roadmap, a fixed clock and no…
# L189-220 class ScheduleTests
# L223-236 class ExtraBlockTests
# L239-310 class ProgressTests
# L313-385 class CoachTests
# L388-461 class CalendarTests
# ==== END FILE MAP ====
"""D123: the roadmap coach. The schedule port is checked against days worked out by hand from the page's script."""

import json
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from jarvis.tools import roadmap, roadmap_calendar


def R(time, label="Routine"):
    return {"time": time, "label": label}


def T(time, label, track, hours, slot, *conditions):
    block = {"time": time, "label": label, "track": track, "hours": hours, "slot": slot}
    if conditions:
        block["if"] = list(conditions)
    return block


def weekday(commute, rot):
    return {"wake": "07:00", "blocks": [
        R("7:00 am"), T("8:00–9:30 am", commute[1], commute[0], 1.5, "commute"), R("9:30 am–6:30 pm", "Work"),
        R("6:30–8:00 pm"), T("8:00–8:45 pm", "Workout", "workout", 0.75, "workout"), R("8:45–9:45 pm"),
        T("9:45–11:15 pm", "DSA practice", "dsa", 1.5, "dsa"), T("11:15 pm–12:15 am", rot[1], rot[0], 1, "rot"),
        R("12:30 am", "Sleep")]}


# The page's schedule, with the routine labels made generic (the owner's real file is checked separately below).
SCHEDULE = {
    "start": "2026-11-13", "end": "2027-03-31", "target": "2027-03-31",
    "pitch_saturdays": ["2026-11-21", "2026-12-05"], "alternate_base": "2026-11-15",
    "tracks": {
        "dsa": {"name": "DSA (C++)", "prep": True, "aliases": ["dsa", "leetcode"], "topics": [
            ["C++ syntax and STL refresh", 6], ["Arrays and strings", 8], ["Hashing", 4], ["Two pointers and sliding window", 6],
            ["Recursion and backtracking basics", 6], ["Linked lists", 5], ["Stacks and queues", 5], ["Binary search", 5],
            ["Trees and BSTs", 10], ["Graphs: BFS and DFS", 8], ["Dynamic programming basics", 10], ["Heaps and greedy", 5]]},
        "cs": {"name": "CS fundamentals", "prep": True, "aliases": ["cs", "dbms"], "topics": [
            ["OOP in C++", 8], ["DBMS and SQL", 12], ["Operating systems", 10], ["Computer networks basics", 8]]},
        "ml": {"name": "ML via lead-scoring model", "prep": True, "aliases": ["ml", "lead scoring"], "topics": [
            ["ML concepts: supervised learning basics", 3], ["Data cleaning and EDA on CRM data", 3],
            ["Logistic regression and decision trees", 4], ["Metrics: precision, recall, F1", 3],
            ["Overfitting and validation", 2], ["Ship the model into RHYS", 3]]},
        "apt": {"name": "Aptitude", "prep": True, "aliases": ["aptitude"], "topics": [
            ["Quantitative aptitude", 8], ["Logical reasoning", 6], ["Verbal ability", 4], ["Timed mock tests", 4]]},
        "rhys": {"name": "RHYS build", "prep": False, "aliases": ["rhys"], "topics": [
            ["Pitch script and pricing", 2], ["Prospect meetings", 6], ["FastAPI wrapper", 4], ["Docker container", 3],
            ["Cloud deploy (free tier)", 4], ["Vector DB and real RAG", 5]]},
        "apps": {"name": "Job applications", "ongoing": True, "aliases": ["applications", "apply"]},
        "workout": {"name": "Workout", "ongoing": True, "aliases": ["workout", "gym"]},
        "lease": {"name": "Lease module", "ongoing": True, "aliases": ["lease"]},
    },
    "days": {
        "mon": weekday(["cs", "Commute: CS fundamentals videos"], ["cs", "CS fundamentals practice"]),
        "tue": weekday(["ml", "Commute: ML concept videos"], ["ml", "Lead-scoring model"]),
        "wed": weekday(["cs", "Commute: CS fundamentals videos"], ["apps", "Job applications and outreach"]),
        "thu": weekday(["dsa", "Commute: DSA concept videos"], ["rhys", "RHYS build"]),
        "fri": {"wake": "07:00", "blocks": [
            R("7:00 am"), T("8:00–9:30 am", "Commute: aptitude shortcuts", "apt", 1.5, "commute"), R("9:30 am–6:30 pm", "Work"),
            R("6:30–8:00 pm"), T("8:00–8:45 pm", "Workout", "workout", 0.75, "workout"), R("9:00 pm onward", "Flex night")]},
        "sat": {"wake": "08:30", "blocks": [
            T("10:00 am–1:00 pm", "RHYS prospect meetings", "rhys", 3, "pitch", "pitch"),
            {**R("Rest of the day", "Day off"), "if": ["pitch"]}, {**R("All day", "Day off"), "if": ["!pitch"]}]},
        "sun": {"wake": "09:30", "blocks": [
            R("9:30 am", "Wake up"), T("10:00 am–12:00 pm", "DSA: harder problems or a timed contest", "dsa", 2, "dsa"),
            R("12:00–1:00 pm", "Lunch"), {**R("1:00–3:00 pm", "Light Sunday: rest"), "if": ["light"]},
            T("1:00–2:00 pm", "Lead-scoring model", "ml", 1, "ml", "!light"),
            T("2:00–3:00 pm", "RHYS build", "rhys", 1, "rhys1", "!light"),
            T("3:00–5:00 pm", "Job applications", "apps", 2, "apps"),
            T("5:00–5:30 pm", "Aptitude practice", "apt", 0.5, "apt", "!light", "alternate"),
            R("5:30–8:00 pm", "Free"), T("8:00–8:45 pm", "Workout", "workout", 0.75, "workout"), R("8:45–9:30 pm", "Dinner"),
            T("9:30–10:30 pm", "RHYS build", "rhys", 1, "rhys2", "!light"), R("After 10:30 pm", "Free")]},
    },
    "makeup": [{"day": "fri", "time": "9:00–10:30 pm", "hours": 1.5}, {"day": "sun", "time": "5:30–7:00 pm", "hours": 1.5}],
}
CALENDAR = {"name": "Roadmap", "account": "personal", "time_zone": "Asia/Kolkata", "colors": {
    "dsa": "Peacock", "cs": "Blueberry", "ml": "Banana", "apt": "Lavender", "rhys": "Flamingo", "apps": "Basil",
    "workout": "Tangerine", "lease": "Sage", "done": "Graphite", "missed": "Tomato"}}
JOURNEY = {"start": "n1", "stops": {
    "n1": {"kind": "start", "t": "Start here", "s": "Nov 2026", "when": "Now", "tag": "Start", "body": "B.", "moves": ["Pitch"], "next": ["d1"]},
    "d1": {"kind": "decision", "t": "Decision 1", "s": "Mid-Dec 2026", "date": "2026-12-15", "when": "Mid-December", "tag": "Fork",
           "body": "B.", "question": "a paying client? an offer?", "forks": [{"to": "b1", "label": "Offer yes", "note": "Take it"}]},
    "b1": {"kind": "stop", "t": "AI internship", "s": "Jan 2027", "when": "Jan", "tag": "Plan B1", "body": "B.", "moves": ["Own a feature"], "next": []}}}

# Hand-computed from the page's blocksFor(d): (id, time, label, track, hours) for every task block.
EXPECTED = {
    "2026-11-16": [  # Monday
        ("2026-11-16_commute", "8:00–9:30 am", "Commute: CS fundamentals videos", "cs", 1.5),
        ("2026-11-16_workout", "8:00–8:45 pm", "Workout", "workout", 0.75),
        ("2026-11-16_dsa", "9:45–11:15 pm", "DSA practice", "dsa", 1.5),
        ("2026-11-16_rot", "11:15 pm–12:15 am", "CS fundamentals practice", "cs", 1.0)],
    "2026-11-20": [  # Friday
        ("2026-11-20_commute", "8:00–9:30 am", "Commute: aptitude shortcuts", "apt", 1.5),
        ("2026-11-20_workout", "8:00–8:45 pm", "Workout", "workout", 0.75)],
    "2026-11-21": [("2026-11-21_pitch", "10:00 am–1:00 pm", "RHYS prospect meetings", "rhys", 3.0)],  # pitch Saturday
    "2026-11-28": [],  # normal Saturday
    "2026-12-13": [  # Sunday on an aptitude week (4 weeks after 15 Nov), not the last of the month
        ("2026-12-13_dsa", "10:00 am–12:00 pm", "DSA: harder problems or a timed contest", "dsa", 2.0),
        ("2026-12-13_ml", "1:00–2:00 pm", "Lead-scoring model", "ml", 1.0),
        ("2026-12-13_rhys1", "2:00–3:00 pm", "RHYS build", "rhys", 1.0),
        ("2026-12-13_apps", "3:00–5:00 pm", "Job applications", "apps", 2.0),
        ("2026-12-13_apt", "5:00–5:30 pm", "Aptitude practice", "apt", 0.5),
        ("2026-12-13_workout", "8:00–8:45 pm", "Workout", "workout", 0.75),
        ("2026-12-13_rhys2", "9:30–10:30 pm", "RHYS build", "rhys", 1.0)],
    "2026-11-29": [  # last Sunday of November: light (and an aptitude week, which a light Sunday skips)
        ("2026-11-29_dsa", "10:00 am–12:00 pm", "DSA: harder problems or a timed contest", "dsa", 2.0),
        ("2026-11-29_apps", "3:00–5:00 pm", "Job applications", "apps", 2.0),
        ("2026-11-29_workout", "8:00–8:45 pm", "Workout", "workout", 0.75)],
}
ROUTINE_TIMES = {
    "2026-11-16": ["7:00 am", "9:30 am–6:30 pm", "6:30–8:00 pm", "8:45–9:45 pm", "12:30 am"],
    "2026-11-20": ["7:00 am", "9:30 am–6:30 pm", "6:30–8:00 pm", "9:00 pm onward"],
    "2026-11-21": ["Rest of the day"],
    "2026-11-28": ["All day"],
    "2026-12-13": ["9:30 am", "12:00–1:00 pm", "5:30–8:00 pm", "8:45–9:30 pm", "After 10:30 pm"],
    "2026-11-29": ["9:30 am", "12:00–1:00 pm", "1:00–3:00 pm", "5:30–8:00 pm", "8:45–9:30 pm", "After 10:30 pm"],
}


def tasks(rm, day):
    return [(b.id, b.time, b.label, b.track, b.hours) for b in rm.tasks_for(date.fromisoformat(day))]


class Home(unittest.TestCase):
    """A temporary Jarvis home with the fixture roadmap, a fixed clock and no Google."""

    tracking_from = "2026-11-30"
    extra: list = []

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        env = patch.dict(os.environ, {"JARVIS_HOME": self.home.name, "JARVIS_ROADMAP_NUDGES": "on"})
        env.start()
        self.addCleanup(env.stop)
        schedule = {**SCHEDULE, "extra_blocks": list(self.extra)}
        data = {"tracking_from": self.tracking_from, "schedule": schedule, "calendar": CALENDAR, "journey": JOURNEY}
        folder = Path(self.home.name) / "roadmap"
        folder.mkdir()
        (folder / "roadmap.json").write_text(json.dumps(data), encoding="utf-8")
        roadmap._cache.clear()
        roadmap_calendar._days.clear()
        self.now = datetime(2026, 12, 3, 23, 20)  # Thursday night, during the RHYS build
        clock = patch.object(roadmap, "clock", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.calls = []
        runner = patch.object(roadmap_calendar, "runner", self.fake_gws)
        runner.start()
        self.addCleanup(runner.stop)
        spawn = patch.object(roadmap_calendar, "spawn", lambda function: function())
        spawn.start()
        self.addCleanup(spawn.stop)
        self.events: dict[str, dict] = {}
        self.rm = roadmap.load()

    def fake_gws(self, command, params, body):
        self.calls.append((command, params, body))
        if command == ("calendar", "calendars", "insert"):
            return {"id": "cal-1"}
        if command == ("calendar", "events", "insert"):
            event_id = f"ev{len(self.events) + 1}"
            self.events[event_id] = {"id": event_id, **body}
            return {"id": event_id}
        if command == ("calendar", "events", "patch"):
            self.events[params["eventId"]].update(body)
            return self.events[params["eventId"]]
        if command == ("calendar", "events", "list"):
            return {"items": list(self.events.values())}
        raise AssertionError(command)


class ScheduleTests(Home):
    def test_six_hand_computed_days_match_the_page(self):
        for day, expected in EXPECTED.items():
            self.assertEqual(tasks(self.rm, day), expected, day)
            routine = [b.time for b in self.rm.blocks_for(date.fromisoformat(day)) if not b.track]
            self.assertEqual(routine, ROUTINE_TIMES[day], day)

    def test_aptitude_only_on_alternate_sundays(self):
        self.assertNotIn("2026-11-22_apt", [t[0] for t in tasks(self.rm, "2026-11-22")])  # week 1
        self.assertIn("2026-11-15_apt", [t[0] for t in tasks(self.rm, "2026-11-15")])  # week 0
        self.assertNotIn("2026-12-27_apt", [t[0] for t in tasks(self.rm, "2026-12-27")])  # light, though week 6

    def test_times_parse_across_midnight(self):
        start, end = roadmap.parse_time("11:15 pm–12:15 am", date(2026, 12, 3))
        self.assertEqual((start, end), (datetime(2026, 12, 3, 23, 15), datetime(2026, 12, 4, 0, 15)))
        self.assertEqual(roadmap.parse_time("8:00–9:30 am", date(2026, 12, 3))[0], datetime(2026, 12, 3, 8, 0))
        self.assertEqual(roadmap.parse_time("10:00 am–12:00 pm", date(2026, 12, 3))[1], datetime(2026, 12, 3, 12, 0))
        self.assertEqual(roadmap.parse_time("All day", date(2026, 12, 3)), (None, None))

    def test_planned_weekly_hours_like_the_page(self):
        self.assertEqual(len(self.rm.days), 139)  # 13 Nov 2026 to 31 Mar 2027
        total = sum(b.hours for d in self.rm.days for b in self.rm.tasks_for(d) if b.track == "dsa")
        self.assertAlmostEqual(self.rm.planned_weekly["dsa"], total / (139 / 7))

    @unittest.skipUnless((Path.home() / ".jarvis" / "roadmap" / "roadmap.json").exists(), "no owner roadmap on this machine")
    def test_the_owners_file_has_the_same_task_blocks(self):
        data = json.loads((Path.home() / ".jarvis" / "roadmap" / "roadmap.json").read_text(encoding="utf-8"))
        data["schedule"]["extra_blocks"] = []  # the page's own blocks; agreed extras (the Lease module) come on top
        owner = roadmap.Roadmap(data)
        for day, expected in EXPECTED.items():
            self.assertEqual(tasks(owner, day), expected, day)
            self.assertEqual([b.time for b in owner.blocks_for(date.fromisoformat(day)) if not b.track], ROUTINE_TIMES[day])


class ExtraBlockTests(Home):
    extra = [
        {"date": "2026-12-11", "time": "9:00–10:30 pm", "label": "Lease module", "track": "lease", "hours": 1.5,
         "slot": "lease", "remove": ["Flex night"]},
        {"days": ["sun"], "from": "2026-12-20", "time": "5:30–7:00 pm", "label": "Lease module", "track": "lease", "hours": 1.5},
    ]

    def test_dated_and_weekly_extra_blocks(self):
        friday = self.rm.blocks_for(date(2026, 12, 11))
        self.assertIn("2026-12-11_lease", [b.id for b in friday])
        self.assertNotIn("Flex night", [b.label for b in friday])
        self.assertEqual([b.id for b in friday if b.track][-1], "2026-12-11_lease")  # sorted by time
        self.assertIn("2026-12-20_lease1", [b.id for b in self.rm.tasks_for(date(2026, 12, 20))])
        self.assertNotIn("lease", [b.track for b in self.rm.tasks_for(date(2026, 12, 13))])  # before "from"


class ProgressTests(Home):
    def mark_week(self):
        for b in self.rm.tasks_for(date(2026, 11, 30)):
            roadmap.record(b, "done")
        for b in self.rm.tasks_for(date(2026, 12, 1)):
            if b.track != "dsa":
                roadmap.record(b, "done")
        roadmap.record(self.rm.block("2026-12-01_dsa"), "missed", reason="tired")

    def test_backlog_hours_and_pace(self):
        self.mark_week()
        a = roadmap.analyse(self.rm, date(2026, 12, 3), roadmap.progress())
        # Tue DSA missed, all of Wed unmarked; anything before tracking_from (30 Nov) is not backlog.
        self.assertEqual(a.behind, {"dsa": 3.0, "cs": 1.5, "apps": 1.0})
        self.assertEqual(a.workouts_missed, 1)
        self.assertAlmostEqual(a.ratios["dsa"], 1.5 / 4.5)
        self.assertEqual(roadmap.behind_line(self.rm, a),
                         "You're 3 h behind on DSA, 1.5 h on CS fundamentals and 1 h on Job applications. 1 workout missed.")

    def test_done_matches_the_block_the_owner_means(self):
        self.assertIn("Done: DSA practice", roadmap.roadmap_done("done with DSA"))
        self.assertTrue(roadmap.progress().done("2026-12-03_dsa"))  # the evening block, not the morning commute
        roadmap.roadmap_done("finished the commute videos")
        self.assertTrue(roadmap.progress().done("2026-12-03_commute"))
        roadmap.roadmap_done("I did the RHYS build")
        self.assertTrue(roadmap.progress().done("2026-12-03_rot"))
        self.now = datetime(2026, 12, 4, 0, 10)  # after midnight it is still Thursday's plan
        roadmap.roadmap_done("the workout")
        self.assertTrue(roadmap.progress().done("2026-12-03_workout"))
        self.assertIn("No block", roadmap.roadmap_done("pottery"))

    def test_done_records_the_topic_and_counts_hours(self):
        roadmap.roadmap_done("dsa")
        row = roadmap.progress().blocks["2026-12-03_dsa"]
        self.assertEqual((row["topic"], row["hours"]), ("Two pointers and sliding window", 1.5))  # 21 h assumed before 30 Nov

    def test_missed_keeps_the_reason_and_says_where_to_make_it_up(self):
        reply = roadmap.roadmap_missed("DSA", reason="headache")
        self.assertEqual(roadmap.progress().blocks["2026-12-03_dsa"]["reason"], "headache")
        self.assertIn("Make it up: Fri 4 Dec 9:00–10:30 pm: DSA (1.5 h)", reply)

    def test_yesterday_and_topics(self):
        roadmap.roadmap_done("dsa", day="yesterday")
        self.assertTrue(roadmap.progress().done("2026-12-02_dsa"))
        self.assertIn("Arrays and strings", roadmap.roadmap_done(topic="arrays and strings"))
        self.assertIn("dsa:1", roadmap.progress().topics)

    def test_everything_before_today(self):
        reply = roadmap.roadmap_done("everything", day="before today")
        self.assertIn("Marked", reply)
        a = roadmap.analyse(self.rm, date(2026, 12, 3), roadmap.progress())
        self.assertEqual((a.behind, a.workouts_missed), ({}, 0))

    def test_status_and_plan(self):
        self.mark_week()
        status = roadmap.roadmap_status()
        self.assertIn("3 h behind on DSA", status)
        self.assertIn("Next decision: Decision 1 (Mid-Dec 2026) in 12 days: a paying client? an offer?", status)
        self.assertIn("31 March", status)
        plan = roadmap.roadmap_plan()
        self.assertIn("Now: Start here", plan)
        self.assertIn("Moves: Pitch.", plan)
        self.assertIn("Current stop set to AI internship", roadmap.roadmap_plan(stop="AI internship"))
        self.assertEqual(roadmap.current_stop(self.rm), "b1")

    def test_today_shows_status_and_what_is_next(self):
        roadmap.roadmap_done("dsa")
        text = roadmap.roadmap_today()
        self.assertIn("9:45–11:15 pm: DSA practice", text)
        self.assertIn("DONE", text)
        self.assertIn("Now: RHYS build until 12:15 am.", text)
        self.assertIn("no task blocks", roadmap.roadmap_today("2026-11-28"))


class CoachTests(Home):
    def tick(self, when, in_use=True):
        self.now = when
        return roadmap.check(self.rm, when, in_use)

    def test_morning_once_with_yesterdays_misses_and_backlog(self):
        roadmap.record(self.rm.block("2026-12-02_dsa"), "missed", reason="exam")
        for b in self.rm.tasks_for(date(2026, 12, 2)):
            if b.track != "dsa":
                roadmap.record(b, "done")
        self.assertEqual(self.tick(datetime(2026, 12, 3, 6, 59)), [])
        alerts = self.tick(datetime(2026, 12, 3, 7, 0))
        self.assertEqual([a["title"] for a in alerts], ["Today's roadmap"])
        text = alerts[0]["text"]
        self.assertTrue(text.startswith("Thu 3 Dec: Commute: DSA concept videos 8:00–9:30 am"))
        self.assertIn("Yesterday you missed DSA practice (exam).", text)
        self.assertIn("behind on DSA", text)
        self.assertIs(alerts[0]["speak"], False)
        self.assertEqual(self.tick(datetime(2026, 12, 3, 7, 1)), [])

    def test_no_morning_on_a_day_off_but_a_note_on_a_pitch_saturday(self):
        self.assertEqual([a for a in self.tick(datetime(2026, 12, 12, 8, 30)) if a["title"] == "Today's roadmap"], [])
        alerts = self.tick(datetime(2026, 12, 5, 8, 30))
        self.assertIn("RHYS prospect meetings", alerts[0]["text"])

    def test_nudge_at_the_start_of_a_block_spoken_only_when_in_use(self):
        self.tick(datetime(2026, 12, 3, 7, 0))
        alerts = self.tick(datetime(2026, 12, 3, 21, 46), in_use=False)
        self.assertEqual(alerts[0]["text"], "DSA practice now, 9:45 to 11:15 pm. Topic: Two pointers and sliding window.")
        self.assertIs(alerts[0]["speak"], False)
        self.assertEqual(self.tick(datetime(2026, 12, 3, 21, 47)), [])
        late = self.tick(datetime(2026, 12, 3, 23, 16), in_use=True)
        self.assertTrue(late[0]["speak"] and late[0]["speak_in_quiet"])
        self.assertEqual(self.tick(datetime(2026, 12, 3, 22, 0)), [])  # more than 10 minutes in: no nudge
        with patch.dict(os.environ, {"JARVIS_ROADMAP_NUDGES": "off"}):
            alerts = self.tick(datetime(2026, 12, 4, 8, 1))
        self.assertEqual([a["title"] for a in alerts], ["Today's roadmap"])  # Friday's morning, no commute nudge

    def test_review_then_the_morning_flags_what_was_left(self):
        self.tick(datetime(2026, 12, 3, 7, 0))
        roadmap.record(self.rm.block("2026-12-03_commute"), "done")
        alerts = self.tick(datetime(2026, 12, 4, 0, 16))
        review = [a for a in alerts if a["kind"] == "review"][0]
        self.assertIn("Review time for Thu 3 Dec. 3 blocks to check", review["text"])
        self.assertIn("did you do Workout, 8:00–8:45 pm?", review["text"])
        note, tools = roadmap._context()
        self.assertIn("review for Thu 3 Dec is open", note)
        self.assertIn("roadmap_missed", tools)
        roadmap.roadmap_done("workout")
        reply = roadmap.roadmap_missed("dsa", reason="sick")
        self.assertIn("Still to review: RHYS build", reply)
        # The owner went to bed: the morning counts the rest as missed and says so.
        alerts = self.tick(datetime(2026, 12, 4, 7, 0))
        self.assertIn("Last night's review wasn't done: 1 block unmarked, counted as missed.", alerts[0]["text"])
        self.assertIn("Yesterday you missed DSA practice (sick)", alerts[0]["text"])
        self.assertEqual(roadmap.progress().blocks["2026-12-03_rot"]["reason"], "not reviewed")

    def test_a_finished_review_closes(self):
        alerts = self.tick(datetime(2026, 12, 4, 0, 16))
        self.assertEqual(alerts[-1]["kind"], "review")
        roadmap.roadmap_done("everything", day="2026-12-03")
        self.assertEqual(roadmap._context(), ("", ()))

    def test_coach_never_raises(self):
        coach = roadmap.Coach(on_alert=lambda alert: 1 / 0, in_use=lambda: True)
        self.now = datetime(2026, 12, 3, 7, 0)
        self.assertEqual(len(coach.tick(self.now)), 1)  # the broken alert is reported, not raised
        with patch.object(roadmap, "check", side_effect=RuntimeError("boom")):
            self.assertEqual(coach.tick(self.now), [])

    def test_briefing_line(self):
        line = roadmap.briefing_line(datetime(2026, 12, 3, 8, 30))
        self.assertTrue(line.startswith("Roadmap: 4 blocks today, next Workout at 8:00 pm."))


class CalendarTests(Home):
    def test_colours_come_from_one_map(self):
        expected = {"dsa": "7", "cs": "9", "ml": "5", "apt": "1", "rhys": "4", "apps": "10", "workout": "6",
                    "lease": "2", "done": "8", "missed": "11"}
        self.assertEqual({key: roadmap_calendar.color_id(self.rm, key) for key in expected}, expected)
        self.assertEqual(roadmap_calendar.GOOGLE_COLORS["grape"], "3")

    def test_setup_makes_the_calendar_and_events_once(self):
        self.now = datetime(2027, 3, 28, 9, 0)  # a short run: 28 to 31 March
        result = roadmap_calendar.setup(self.rm, today=date(2027, 3, 28), report=lambda text: None)
        inserted = [body for command, _p, body in self.calls if command == ("calendar", "events", "insert")]
        expected = sum(len(self.rm.tasks_for(date(2027, 3, d))) for d in range(28, 32))
        self.assertEqual(len(inserted), expected)
        self.assertIn(f"{expected} events added", result)
        first = inserted[0]
        self.assertEqual(first["summary"], "DSA: harder problems or a timed contest")
        self.assertEqual(first["colorId"], "7")
        self.assertEqual(first["start"], {"dateTime": "2027-03-28T10:00:00", "timeZone": "Asia/Kolkata"})
        self.assertEqual(first["extendedProperties"]["private"]["roadmap_block"], "2027-03-28_dsa")
        self.assertIn("DSA (C++)", first["description"])
        self.assertEqual(roadmap_calendar.calendar_id(), "cal-1")
        self.calls.clear()
        again = roadmap_calendar.setup(self.rm, today=date(2027, 3, 28), report=lambda text: None)
        self.assertIn("0 events added", again)
        self.assertNotIn(("calendar", "calendars", "insert"), [c[0] for c in self.calls])

    def test_a_lost_database_is_rebuilt_from_the_calendar(self):
        roadmap_calendar.setup(self.rm, today=date(2027, 3, 30), report=lambda text: None)
        connection = roadmap_calendar._db()
        connection.execute("DELETE FROM roadmap_events")
        connection.commit()
        connection.close()
        self.calls.clear()
        roadmap_calendar.setup(self.rm, today=date(2027, 3, 30), report=lambda text: None)
        self.assertNotIn(("calendar", "events", "insert"), [c[0] for c in self.calls])

    def test_marks_are_written_with_colour_prefix_and_reason(self):
        self.now = datetime(2027, 3, 31, 21, 0)
        roadmap_calendar.setup(self.rm, today=date(2027, 3, 31), report=lambda text: None)
        roadmap.roadmap_done("workout")
        roadmap.roadmap_missed("dsa", reason="fever")
        by_block = {e["extendedProperties"]["private"]["roadmap_block"]: e for e in self.events.values()}
        workout, dsa = by_block["2027-03-31_workout"], by_block["2027-03-31_dsa"]
        self.assertEqual((workout["summary"], workout["colorId"]), ("✓ Workout", "8"))
        self.assertEqual((dsa["summary"], dsa["colorId"]), ("✗ DSA practice", "11"))
        self.assertIn("Missed: fever", dsa["description"])

    def test_no_calendar_writes_before_setup(self):
        roadmap.roadmap_done("dsa")
        self.assertEqual(self.calls, [])

    def test_the_day_follows_the_calendar(self):
        self.now = datetime(2027, 3, 31, 7, 0)
        roadmap_calendar.setup(self.rm, today=date(2027, 3, 31), report=lambda text: None)
        by_block = {e["extendedProperties"]["private"]["roadmap_block"]: e for e in self.events.values()}
        by_block["2027-03-31_dsa"]["start"] = {"dateTime": "2027-03-31T22:00:00+05:30"}
        by_block["2027-03-31_dsa"]["end"] = {"dateTime": "2027-03-31T23:30:00+05:30"}
        by_block["2027-03-31_workout"]["summary"] = "✓ Workout"  # ticked by the owner in Calendar
        del self.events[by_block["2027-03-31_commute"]["id"]]  # deleted by the owner
        with patch.object(roadmap_calendar, "_local", side_effect=lambda v: datetime.fromisoformat(v["dateTime"][:19]) if v else None):
            blocks = roadmap.day_tasks(self.rm, date(2027, 3, 31))
        ids = [b.id for b in blocks]
        self.assertNotIn("2027-03-31_commute", ids)
        dsa = next(b for b in blocks if b.id == "2027-03-31_dsa")
        self.assertEqual((dsa.start, dsa.time), (datetime(2027, 3, 31, 22, 0), "10:00 pm–11:30 pm"))
        prog = roadmap.progress()
        self.assertTrue(prog.done("2027-03-31_workout"))
        self.assertEqual(prog.status("2027-03-31_commute"), "removed")
        self.assertNotIn("2027-03-31_commute", [b.id for b in roadmap.analyse(self.rm, date(2027, 4, 1), prog).missed])

    def test_google_failing_falls_back_to_the_schedule(self):
        roadmap_calendar._save_calendar_id("cal-1", "Roadmap")
        with patch.object(roadmap_calendar, "runner", side_effect=RuntimeError("offline")):
            self.assertEqual(len(roadmap.day_tasks(self.rm, date(2026, 12, 3))), 4)


if __name__ == "__main__":
    unittest.main()
