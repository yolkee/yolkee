import pytest

from yolkee import files_ops


def test_move_into_folder_no_overwrite_and_undo(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path / "data"))
    desk = tmp_path / "Desktop"
    desk.mkdir()
    for n in ("Screenshot 1.png", "Screenshot 2.png"):
        (desk / n).write_text(n)
    (desk / "Screenshots").mkdir()
    (desk / "Screenshots" / "Screenshot 1.png").write_text("old")
    plan = files_ops.describe([{"from": str(desk / "Screenshot 1.png"), "to": str(desk / "Screenshots") + "/"},
                               {"from": str(desk / "Screenshot 2.png"), "to": "Screenshots/"}], [desk])
    assert [p["to"].split("/")[-2:] for p in plan] == [["Screenshots", "Screenshot 1.png"]] * 1 + [["Screenshots", "Screenshot 2.png"]]
    msg = files_ops.apply(plan, [desk])
    assert "moved 2" in msg
    assert (desk / "Screenshots" / "Screenshot 1.png").read_text() == "old"          # never overwritten
    assert (desk / "Screenshots" / "Screenshot 1 2.png").read_text() == "Screenshot 1.png"
    assert "Put 2" in files_ops.undo_last()
    assert (desk / "Screenshot 1.png").exists() and (desk / "Screenshot 2.png").exists()


def test_refuses_outside_allowed(tmp_path):
    desk = tmp_path / "Desktop"
    desk.mkdir()
    (desk / "a.txt").write_text("a")
    with pytest.raises(files_ops.FilesError):
        files_ops.describe([{"from": str(desk / "a.txt"), "to": str(tmp_path / "elsewhere") + "/"}], [desk])
    with pytest.raises(files_ops.FilesError):
        files_ops.describe([{"from": "/etc/hosts", "action": "trash"}], [desk])
