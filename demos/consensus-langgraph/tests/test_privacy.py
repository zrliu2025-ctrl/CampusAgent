import pytest

from app.agents.privacy import assert_private_constraints_absent, contains_private_constraint


def test_public_boundary_is_not_mistaken_for_its_private_reason():
    hard_constraints = ["周三不能值夜班（需要陪家人治疗）"]

    assert not contains_private_constraint("周三不安排夜班，改由自愿者轮换。", hard_constraints)
    assert_private_constraints_absent(["周三不安排夜班，改由自愿者轮换。"], hard_constraints)


@pytest.mark.parametrize(
    "public_text",
    [
        "因为需要陪家人治疗，所以周三不能值夜班。",
        "用户有痔疮，因此不适合久坐。",
    ],
)
def test_private_reason_is_still_blocked_from_public_speech(public_text):
    hard_constraints = ["周三不能值夜班（需要陪家人治疗）", "我有痔疮，不能久坐"]

    assert contains_private_constraint(public_text, hard_constraints)
    with pytest.raises(ValueError, match="隐私"):
        assert_private_constraints_absent([public_text], hard_constraints)
