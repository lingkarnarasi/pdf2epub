import pytest
from modules.mark2epub import convert_math_to_mathml

def test_convert_math_to_mathml_basic_inline():
    html = "<p>Some math: $x = 1$</p>"
    result = convert_math_to_mathml(html)
    assert '<span class="math-inline">' in result
    assert "<math" in result
    assert "x = 1" not in result # MathML version of it will be generated

def test_convert_math_to_mathml_basic_display_paragraph():
    html = "<p>$$y = x^2$$</p>"
    result = convert_math_to_mathml(html)
    assert '<div class="math-display">' in result
    assert "<math" in result
    assert "y = x^2" not in result
    assert "<p>" not in result # Paragraph is fully replaced by div

def test_convert_math_to_mathml_basic_display_inline():
    html = "<span>Here is an equation: $$y = x^2$$</span>"
    result = convert_math_to_mathml(html)
    assert '<span class="math-display">' in result
    assert "<math" in result
    assert "y = x^2" not in result

def test_convert_math_to_mathml_masking_pre_and_code():
    html = "<code>$x = 1$</code> and <pre>$$y = x^2$$</pre>"
    result = convert_math_to_mathml(html)
    assert result == html
    assert "math-inline" not in result
    assert "math-display" not in result

def test_convert_math_to_mathml_invalid_math():
    # MathML conversion usually skips gracefully, let's see how it behaves
    # If the converter throws an exception, it should return the original string
    html = "<p>$$\\invalidlatexcommand$$</p>"
    result = convert_math_to_mathml(html)
    # LaTeX to MathML conversion might just pass the raw text if it doesn't understand it
    # We just ensure it doesn't crash.
    assert result is not None

def test_convert_math_to_mathml_multiple_expressions():
    html = "<p>$a=1$ and $b=2$ so $$c=3$$</p>"
    result = convert_math_to_mathml(html)
    assert result.count("math-inline") == 2
    assert result.count("math-display") == 1

def test_convert_math_to_mathml_no_math():
    html = "<p>No math here, just a $ price tag.</p>"
    result = convert_math_to_mathml(html)
    assert result == html

def test_convert_math_to_mathml_complex_html():
    html = """
    <div>
        <h1>Test</h1>
        <p>Inline $x=1$ and display $$y=2$$</p>
        <pre>
            Code with $z=3$ and $$w=4$$
        </pre>
        <code>$v=5$</code>
    </div>
    """
    result = convert_math_to_mathml(html)
    assert result.count("math-inline") == 1
    assert result.count("math-display") == 1
    assert "<code>$v=5$</code>" in result
    assert "$z=3$" in result
    assert "$$w=4$$" in result
