"""render_html_report(): toistuvat merkkijonot escapoidaan kerran raporttia kohden."""
import html

from punakyna import report
from punakyna.rules import Suggestion


def _repeated(n):
    text = 'a<b ' * n
    suggs = [
        Suggestion(rule='DOUBLE_WORD', category='x', severity='warning', start=i * 4,
                   end=i * 4 + 3, message='Viesti <b> & "lainaus"', replacements=["a'b", 'a>b'])
        for i in range(n)
    ]
    return text, suggs


def test_repeated_strings_are_escaped_once(monkeypatch):
    calls = []
    real = html.escape

    def counting(s, quote=True):
        calls.append(s)
        return real(s, quote)

    monkeypatch.setattr(report.html, 'escape', counting)
    report.render_html_report(*_repeated(200))
    assert calls.count('Viesti <b> & "lainaus"') == 1
    assert calls.count('DOUBLE_WORD') == 1


def test_repeated_strings_stay_escaped_everywhere():
    out = report.render_html_report(*_repeated(3))
    assert out.count('<div>Viesti &lt;b&gt; &amp; &quot;lainaus&quot;</div>') == 3
    assert out.count('title="[DOUBLE_WORD] Viesti &lt;b&gt; &amp; &quot;lainaus&quot;">a&lt;b</mark>') == 3
    assert out.count('<span class="repl">a&#x27;b</span>, <span class="repl">a&gt;b</span>') == 3
    assert 'Viesti <b>' not in out
