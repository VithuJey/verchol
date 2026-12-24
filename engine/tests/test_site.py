import importlib.util
import json
from pathlib import Path

from verchol.dedr import DedrLexicon
from verchol.mtl import MtlLexicon
from verchol.origin import OriginEngine
from verchol.sorkuvai import EtymologicalDictionary

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_add_missing_keeps_what_is_there_and_adds_the_rest(tmp_path):
    add_missing, log = script("pull_reviews").add_missing, tmp_path / "x" / "origin.jsonl"
    a, b = {"id": "mtl:1:அ", "label": "tamil"}, {"id": "mtl:1:அ", "label": "unclear"}
    assert add_missing(log, [a, b, a]) == 3  # decided, withdrawn, decided again
    assert add_missing(log, [a, b, a, b]) == 1
    assert [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] == [a, b, a, b]


def test_shard_is_fnv1a():
    assert script("build_site").shard("a", 2**32) == 0xE40C292C  # published test vector


def test_every_listed_item_has_a_question(tmp_path):
    site = script("build_site")
    r = {"headword": "அகம்", "translit": "akam", "url": "https://x/?page=900", "gloss": "X"}
    engine = OriginEngine(MtlLexicon([r]), DedrLexicon([]))
    site.build(engine, EtymologicalDictionary(tmp_path / "none"), tmp_path / "out")
    data = tmp_path / "out" / "data"
    items = json.loads((data / "queue.json").read_text(encoding="utf-8"))
    assert items
    for x in items:
        shard = data / "questions" / f"{site.shard(x['id'], site.FILES['questions'])}.json"
        assert json.loads(shard.read_text(encoding="utf-8"))[x["id"]]["form"] == x["form"]
