"""Each AI's tools run in their own process, so memory is written by several at once: no line may be lost."""
import multiprocessing as mp

from yolkee.identity import Identity


def _remember_many(home, who):
    me = Identity(home)
    for i in range(15):
        me.remember(f"Fact {who}-{i} about the user", by="test")


def test_memories_from_several_processes_at_once_are_all_kept(tmp_path):
    Identity(tmp_path)
    ctx = mp.get_context("spawn")
    procs = [ctx.Process(target=_remember_many, args=(tmp_path, w)) for w in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0
    texts = {f["text"] for f in Identity(tmp_path).facts()}
    assert len([t for t in texts if t.startswith("Fact ")]) == 60
