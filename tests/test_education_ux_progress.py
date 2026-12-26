import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))
from education.dashboard import filter_modules, lesson_neighbors, module_level, resume_target
from education.progress import Progress

MODS=[{"number":1,"title":"A","lessons":[{"id":"a1","title":"A1"},{"id":"a2","title":"A2"}]},
      {"number":7,"title":"Tax","lessons":[{"id":"t1","title":"T1"}]}]

def test_resume_last_unfinished():
    p={"completed_lessons":[],"last_lesson_id":"a2"}
    assert resume_target(MODS,p)[1]["id"]=="a2"
    p["completed_lessons"]=["a2"]
    assert resume_target(MODS,p)[1]["id"]=="a1"

def test_difficulty_filter():
    assert module_level(MODS[0])=="Beginner" and module_level(MODS[1])=="Advanced"
    assert [m["title"] for m in filter_modules(MODS,"Advanced")]==["Tax"]
    assert len(filter_modules(MODS,"All levels"))==2

def test_neighbors():
    prev,nxt=lesson_neighbors(MODS,"a2")
    assert prev[1]["id"]=="a1" and nxt[1]["id"]=="t1"

def test_attempts_roundtrip_and_legacy():
    p=Progress()
    p.record_check("a1",False)
    p.record_check("a1",True)
    p.record_interaction("a1")
    p.set_difficulty("Advanced")
    p.set_difficulty("bogus")
    q=Progress.from_json(p.to_json())
    assert q.check_attempts["a1"]=={"attempts":2,"correct":1}
    assert q.interaction_attempts=={"a1":1} and q.difficulty=="Advanced"
    assert q.last_lesson_id=="a1"
    old=Progress.from_dict({"version":1,"lessons_completed":["a1"]})
    assert old.lessons_completed=={"a1"} and old.check_attempts=={}
