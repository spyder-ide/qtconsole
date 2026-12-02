import pytest
from qtpy import QtCore, QtGui, QtWidgets
from qtpy.QtTest import QTest

from qtconsole.jupyter_widget import JupyterWidget

from . import no_display


pytestmark = pytest.mark.skipif(no_display, reason="Does not work without a display")


@pytest.fixture(params=["plain", "rich"])
def make_shell(qtbot, monkeypatch, request):
    def clipboard_forbidden():
        raise AssertionError("Historical input recall must not use the clipboard")

    monkeypatch.setattr(QtWidgets.QApplication, "clipboard", clipboard_forbidden)

    def make(*, in_prompt="In [%i]: ", renumber=None):
        widget = JupyterWidget(kind=request.param, in_prompt=in_prompt)
        qtbot.addWidget(widget)
        widget._show_interpreter_prompt(1)
        sent = []
        monkeypatch.setattr(widget, "_execute", lambda *args: sent.append(args))
        source = "if first:\n    old_value = 2"
        widget.execute(source)
        assert sent == [(source, False)]
        widget.append_stream("ordinary output\nIn [99]: log entry")
        if renumber is not None:
            widget._update_prompt(renumber)
        widget._show_interpreter_prompt(2)
        widget.input_buffer = "draft = "
        executions = []
        monkeypatch.setattr(widget, "execute", lambda **kw: executions.append(kw))
        return widget, executions

    return make


@pytest.fixture
def shell(make_shell):
    return make_shell()


def test_return_copies_current_historical_input_line(shell):
    widget, executions = shell
    control = widget._control
    cursor = control.document().find("old_value")
    assert not cursor.isNull()
    cursor.clearSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft =     old_value = 2"
    assert not executions


def test_keypad_enter_copies_a_historical_selection_without_prompts(shell):
    widget, executions = shell
    control = widget._control
    start = control.document().find("first").selectionStart()
    end = control.document().find("old_value").selectionEnd()
    cursor = control.textCursor()
    cursor.setPosition(end)
    cursor.setPosition(start, QtGui.QTextCursor.KeepAnchor)
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Enter, QtCore.Qt.KeypadModifier)

    assert widget.input_buffer == "draft = first:\n    old_value"
    assert not executions


def test_return_on_unselected_output_leaves_the_prompt_unchanged(shell):
    widget, executions = shell
    control = widget._control
    cursor = control.document().find("ordinary output")
    assert not cursor.isNull()
    cursor.clearSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = "
    assert not executions


def test_return_in_the_current_prompt_still_executes(shell):
    widget, executions = shell
    control = widget._control
    control.moveCursor(QtGui.QTextCursor.End)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert executions == [{"interactive": True}]


def test_return_appends_explicitly_selected_output(shell):
    widget, executions = shell
    control = widget._control
    cursor = control.document().find("ordinary output")
    assert cursor.hasSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = ordinary output"
    assert not executions


def test_return_keeps_selection_that_reaches_current_prompt(shell):
    widget, executions = shell
    control = widget._control
    start = control.document().find("old_value").selectionStart()
    cursor = control.textCursor()
    cursor.movePosition(QtGui.QTextCursor.End)
    cursor.setPosition(start, QtGui.QTextCursor.KeepAnchor)
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = "
    assert not executions


def test_prompt_shaped_output_recalled_only_when_selected(shell):
    widget, executions = shell
    control = widget._control
    output = "In [99]: log entry"
    selected_output = control.document().find(output)
    assert selected_output.hasSelection()
    cursor = QtGui.QTextCursor(selected_output)
    cursor.clearSelection()
    control.setTextCursor(cursor)
    QTest.keyClick(control, QtCore.Qt.Key_Return)
    assert widget.input_buffer == "draft = "

    control.setTextCursor(selected_output)
    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = " + output
    assert not executions


@pytest.mark.parametrize("select_prompt", [False, True])
def test_recall_strips_a_custom_prompt(make_shell, select_prompt):
    widget, executions = make_shell(in_prompt="Run %i> ")
    control = widget._control
    cursor = control.document().find("if first:")
    assert cursor.hasSelection()
    if select_prompt:
        end = cursor.selectionEnd()
        cursor.movePosition(QtGui.QTextCursor.StartOfBlock)
        cursor.setPosition(end, QtGui.QTextCursor.KeepAnchor)
    else:
        cursor.clearSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = if first:"
    assert not executions


def test_recall_tracks_prompt_width_after_renumbering(make_shell):
    widget, executions = make_shell(in_prompt="Run %i> ", renumber=100)
    control = widget._control
    cursor = control.document().find("Run 100> if first:")
    assert cursor.hasSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = if first:"
    assert not executions


def test_recall_of_displayed_input_from_another_client(make_shell):
    widget, executions = make_shell(in_prompt="Run %i> ")
    widget._append_custom(
        widget._insert_other_input,
        {"execution_count": 8, "code": "from_other_client()"},
        before_prompt=True,
    )
    control = widget._control
    cursor = control.document().find("from_other_client()")
    assert cursor.hasSelection()
    cursor.clearSelection()
    control.setTextCursor(cursor)

    QTest.keyClick(control, QtCore.Qt.Key_Return)

    assert widget.input_buffer == "draft = from_other_client()"
    assert not executions
