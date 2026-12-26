import pytest

from qtconsole.rich_jupyter_widget import RichJupyterWidget


@pytest.mark.parametrize('env, expected', [
    ('equation', True),
    ('eqnarray', True),
    ('multline', True),
    ('eqnarray*', True),
    ('multline*', True),
    ('tabular', False),
])
def test_is_latex_math_environment(env, expected):
    latex = r'\begin{%s}x = 1\end{%s}' % (env, env)
    # The method doesn't use the widget, so no window is needed
    assert RichJupyterWidget._is_latex_math(None, latex) is expected
