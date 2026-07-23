import pytest
from modules.postprocessing.template import MarkdownPostprocessor, MarkdownFix

def test_add_single_fix():
    processor = MarkdownPostprocessor()
    fix1 = MarkdownFix(
        name="test_fix_1",
        pattern=r"test_pattern_1",
        replacement="test_replacement_1",
        description="Test description 1"
    )

    # Assert initial state
    assert len(processor.fixes) == 0

    # Add fix
    processor.add_fix(fix1)

    # Assert fix was added
    assert len(processor.fixes) == 1
    assert processor.fixes[0] is fix1
    assert processor.fixes[0].name == "test_fix_1"

def test_add_multiple_fixes():
    processor = MarkdownPostprocessor()
    fix1 = MarkdownFix(
        name="test_fix_1",
        pattern=r"test_pattern_1",
        replacement="test_replacement_1",
        description="Test description 1"
    )
    fix2 = MarkdownFix(
        name="test_fix_2",
        pattern=r"test_pattern_2",
        replacement="test_replacement_2",
        description="Test description 2"
    )
    fix3 = MarkdownFix(
        name="test_fix_3",
        pattern=r"test_pattern_3",
        replacement="test_replacement_3",
        description="Test description 3"
    )

    # Add fixes
    processor.add_fix(fix1)
    processor.add_fix(fix2)
    processor.add_fix(fix3)

    # Assert all fixes were added and order is preserved
    assert len(processor.fixes) == 3
    assert processor.fixes[0] is fix1
    assert processor.fixes[1] is fix2
    assert processor.fixes[2] is fix3

def test_add_fix_preserves_order():
    processor = MarkdownPostprocessor()
    fix_a = MarkdownFix(name="A", pattern="A", replacement="A", description="A")
    fix_b = MarkdownFix(name="B", pattern="B", replacement="B", description="B")

    processor.add_fix(fix_b)
    processor.add_fix(fix_a)

    assert [f.name for f in processor.fixes] == ["B", "A"]
