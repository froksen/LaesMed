"""Ret teksten: vinduet, knappen og indstillingerne."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QTextCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed.config import (  # noqa: E402
    COMMA_UNSET,
    COMMA_WITH,
    COMMA_WITHOUT,
    GRAMMAR_ALL,
    GRAMMAR_ONE,
    Config,
)
from laesmed.ordmotor.grammatik import check  # noqa: E402
from laesmed.ui.grammar_window import (  # noqa: E402
    ALL_DONE,
    EDITED,
    LIVE_ERRORS,
    LIVE_OK,
    NO_ERRORS,
    ONLY_DANISH,
    GrammarHooks,
    GrammarWindow,
    preview,
    spoken,
)

TEXT = "Jeg vil gerne lærer at spille. Når jeg kommer hjem øver jeg men min bror larmer."
FIXED = "Jeg vil gerne lære at spille. Når jeg kommer hjem, øver jeg, men min bror larmer."


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make_window(comma=COMMA_WITHOUT, mode=GRAMMAR_ONE, language="da", insert=None, say=None):
    cfg = Config(grammar_enabled=True, grammar_comma=comma, grammar_mode=mode, language=language)
    saved: list[Config] = []
    hooks = GrammarHooks(cfg, lambda c: saved.append(c), say=say, insert=insert)
    return GrammarWindow(hooks), cfg, saved


def test_config_roundtrips() -> None:
    cfg = Config(grammar_enabled=False, grammar_mode=GRAMMAR_ALL, grammar_comma=COMMA_WITH)
    cfg.grammar_skip = ["dobbelt-ord", "mellemrum"]
    cfg.grammar_chosen = ["forvekslinger"]
    back = Config.from_toml(cfg.to_toml())
    assert back.grammar_skip == ["dobbelt-ord", "mellemrum"]
    assert back.grammar_chosen == ["forvekslinger"]
    assert (back.grammar_enabled, back.grammar_mode, back.grammar_comma) == (
        False,
        GRAMMAR_ALL,
        COMMA_WITH,
    )
    default = Config.from_toml("")
    assert default.grammar_enabled  # pennen er i knaplinjen som standard (brugerens ønske)
    assert default.grammar_skip == []  # alle slags fejl
    assert default.grammar_chosen == []  # forvekslinger er slået fra
    assert default.grammar_mode == GRAMMAR_ONE  # standard: én ad gangen
    assert default.grammar_comma == COMMA_UNSET  # eleven vælger selv første gang
    bad = Config.from_toml('[ret_teksten]\nmaade = "x"\nkomma = "y"\n')
    assert (bad.grammar_mode, bad.grammar_comma) == (GRAMMAR_ONE, COMMA_UNSET)


def test_first_time_asks_which_comma_and_remembers_it(app) -> None:
    w, cfg, saved = make_window(comma=COMMA_UNSET)
    w.open_text("Jeg tror at han kommer.", from_selection=False)
    assert w._pages.currentIndex() == 0  # spørgsmålet om komma
    QTest.mouseClick(w.comma_with, Qt.MouseButton.LeftButton)
    assert cfg.grammar_comma == COMMA_WITH and saved
    assert w._pages.currentIndex() == 1
    assert [c.replacement for c in w.pending] == ["tror,"]  # med startkomma
    w.close()


def test_one_at_a_time(app) -> None:
    w, *_ = make_window()
    w.open_text(TEXT, from_selection=False)
    assert w.one_panel.isVisible() and not w.all_panel.isVisible()
    assert w.counter.text() == "1 af 3"
    assert w.change.text() == "lærer  →  lære"
    assert w.rule_title.text() == "Nutids-r"
    w.fix_current()
    assert w.text.startswith("Jeg vil gerne lære at")
    assert w.counter.text() == "1 af 2"
    assert "(forslag)" in w.rule_title.text()  # komma efter ledsætningen er et forslag
    w.skip_current()  # lad være
    w.fix_current()
    assert (
        w.text == "Jeg vil gerne lære at spille. Når jeg kommer hjem øver jeg, men min bror larmer."
    )
    assert w.status.text() == ALL_DONE and not w.one_panel.isVisible()
    w.close()


def test_fix_all(app) -> None:
    w, *_ = make_window()
    w.open_text(TEXT, from_selection=False)
    w.fix_all()
    assert w.text == FIXED


def test_approve_all_with_check_boxes(app) -> None:
    w, *_ = make_window(mode=GRAMMAR_ALL)
    w.open_text(TEXT, from_selection=False)
    assert w.all_panel.isVisible() and not w.one_panel.isVisible()
    assert w.list.count() == 3
    assert w.fix_selected_button.text() == "Ret de valgte (3)"
    w.list.item(1).setCheckState(Qt.CheckState.Unchecked)  # ikke kommaet efter "hjem"
    assert w.fix_selected_button.text() == "Ret de valgte (2)"
    w.fix_selected()
    assert (
        w.text == "Jeg vil gerne lære at spille. Når jeg kommer hjem øver jeg, men min bror larmer."
    )


def test_switching_mode_is_remembered(app) -> None:
    w, cfg, saved = make_window()
    w.open_text(TEXT, from_selection=False)
    w.mode_all.click()
    assert cfg.grammar_mode == GRAMMAR_ALL and saved
    assert w.all_panel.isVisible()


def test_editing_the_text_asks_to_check_again(app) -> None:
    w, *_ = make_window()
    w.open_text(TEXT, from_selection=False)
    w.editor.insertPlainText("x")
    assert w.pending == [] and w.status.text() == EDITED
    w.check()
    assert w.pending


def test_no_errors_and_empty_window(app) -> None:
    w, *_ = make_window()
    w.open_text("", from_selection=False)
    assert not w.status.isVisible()
    assert w.editor.placeholderText()
    w.editor.setPlainText("Jeg går hjem nu.")
    w.check()
    assert w.status.text() == NO_ERRORS


def test_only_danish_for_now(app) -> None:
    w, *_ = make_window(language="en")
    w.open_text("I wants to goes home.", from_selection=False)
    assert w.status.text() == ONLY_DANISH
    assert not w.check_button.isEnabled() and w.pending == []


def test_insert_back_replaces_the_selection(app) -> None:
    inserted: list[str] = []
    w, *_ = make_window(insert=inserted.append)
    w.open_text(TEXT, from_selection=True)
    assert w.insert_button.isVisible()
    w.fix_all()
    w.insert_back()
    assert not w.isVisible()  # så programmet med markeringen får fokus igen
    QTest.qWait(600)
    assert inserted == [FIXED]


def test_insert_is_only_offered_for_a_selection(app) -> None:
    w, *_ = make_window(insert=lambda t: None)
    w.open_text("", from_selection=False)
    assert not w.insert_button.isVisible()


def test_speak_reads_the_explanation(app) -> None:
    said: list[str] = []
    w, *_ = make_window(say=said.append)
    w.open_text(TEXT, from_selection=False)
    w.speak_current()
    assert said == [
        'Efter "vil" skal udsagnsordet stå i navneform (uden r). lærer bliver til lære.'
    ]
    w2, *_ = make_window()
    assert not w2.speak_button.isVisibleTo(w2)  # uden stemme: ingen knap


def test_preview_shows_whole_words() -> None:
    text = "Jeg har har en hund. Når jeg kommer hjem øver jeg."
    found = {c.rule: c for c in check(text)}
    assert preview(text, found["dobbelt-ord"]) == ("har har", "har")
    assert preview(text, found["komma-ledsætning"]) == ("hjem", "hjem,")
    assert spoken(text, found["komma-ledsætning"]).endswith("Efter hjem.")


# -- knappen og menuen ---------------------------------------------------------
def _wait_for(condition, timeout_ms: int = 2000) -> None:
    for _ in range(timeout_ms // 20):
        if condition():
            return
        QTest.qWait(20)
    raise AssertionError("ventede forgæves")


def make_tray(grammar_enabled=True, language="da", selected="Han vil spiser."):
    from test_toolbar import make_tray as make

    tray, service, dictation, hooks = make()
    cfg = hooks.config
    cfg.grammar_enabled = grammar_enabled
    cfg.grammar_comma = COMMA_WITHOUT
    cfg.language = language
    tray._grammar = GrammarHooks(cfg, lambda c: None, selected_text=lambda: selected)
    tray.set_view(cfg.view)
    return tray, hooks


@pytest.fixture
def own_config_dir(tmp_path, monkeypatch):
    from laesmed import config as config_mod

    monkeypatch.setattr(config_mod, "config_dir", lambda: tmp_path)


def test_button_and_menu_follow_the_setting(app, own_config_dir) -> None:
    tray, hooks = make_tray(grammar_enabled=False)
    button = tray.toolbar.buttons["ret"]
    assert not button.isVisibleTo(tray.toolbar) and not tray._act_grammar.isVisible()
    hooks.set_grammar_enabled(True)  # fra indstillingerne, uden genstart
    assert button.isVisibleTo(tray.toolbar) and tray._act_grammar.isVisible()
    assert button.isEnabled()
    tray.toolbar.hide()


def test_button_is_gray_in_english(app, own_config_dir) -> None:
    tray, _ = make_tray(language="en")
    button = tray.toolbar.buttons["ret"]
    assert not button.isEnabled()
    assert button.toolTip() == "Ret teksten virker kun på dansk indtil videre"
    tray.toolbar.hide()


def test_button_opens_the_selected_text(app, own_config_dir) -> None:
    tray, _ = make_tray()
    tray.grammar_from_selection()
    _wait_for(lambda: tray._grammar_window is not None)
    w = tray._grammar_window
    assert w.text == "Han vil spiser."
    assert [c.replacement for c in w.pending] == ["spise"]
    assert w.insert_button.isVisibleTo(w) is False  # ingen tekstindsætter i testen
    w.close()
    tray.toolbar.hide()


def test_nothing_selected_opens_an_empty_window(app, own_config_dir) -> None:
    tray, _ = make_tray(selected=None)
    tray.grammar_from_selection()
    _wait_for(lambda: tray._grammar_window is not None)
    assert tray._grammar_window.text == ""
    assert "Ingen tekst markeret" in tray.toolbar.message
    tray._grammar_window.close()
    tray.toolbar.hide()


def test_menu_opens_an_empty_window(app, own_config_dir) -> None:
    tray, _ = make_tray()
    tray._act_grammar.trigger()
    assert tray._grammar_window is not None and tray._grammar_window.isVisible()
    tray._grammar_window.close()
    tray.toolbar.hide()


def test_check_boxes_choose_what_to_look_for(app) -> None:
    w, cfg, saved = make_window()
    w.open_text(TEXT, from_selection=False)
    assert set(w.kind_boxes) == {
        "nutids-r",
        "småord",
        "ordstilling",
        "komma",
        "stort-bogstav",
        "dobbelt-ord",
        "mellemrum",
        "forvekslinger",
    }
    # Alle undtagen forvekslinger, der er ny og slået fra, til eleven vælger den
    assert [k for k, b in w.kind_boxes.items() if not b.isChecked()] == ["forvekslinger"]
    w.kind_boxes["komma"].setChecked(False)
    assert cfg.grammar_skip == ["komma"] and saved
    assert [c.rule for c in w.pending] == ["nutids-r"]  # tjekket igen uden komma
    w.kind_boxes["komma"].setChecked(True)
    assert len(w.pending) == 3


def type_text(w: GrammarWindow, text: str) -> None:
    w.editor.setFocus()
    w.editor.moveCursor(QTextCursor.MoveOperation.End)
    QTest.keyClicks(w.editor, text)


def test_sentence_is_checked_at_full_stop(app) -> None:
    said: list[str] = []
    w, cfg, _ = make_window(say=said.append)
    cfg.grammar_live = True
    w.open_text("", from_selection=False)
    type_text(w, "Jeg vil gerne lærer at spille")
    assert said == [] and w.status.text() == ""  # ingen punktum endnu
    type_text(w, ".")
    assert said == [LIVE_ERRORS] and w.status.text() == LIVE_ERRORS
    assert w.pending == []  # den siger ikke hvilken fejl
    type_text(w, " Jeg kan godt lide fisk.")
    assert said == [LIVE_ERRORS] and w.status.text() == LIVE_OK  # kun den nye sætning
    type_text(w, " Hvad hedder du??")
    assert w.status.text() == LIVE_OK and said == [LIVE_ERRORS]  # "??" tjekkes én gang
    type_text(w, " jeg spise nu!")
    assert said == [LIVE_ERRORS, LIVE_ERRORS]
    w.check()  # Tjek teksten viser fejlene som før
    assert w.pending and w.status.text() != LIVE_ERRORS


def test_sentence_check_is_off_by_default(app) -> None:
    said: list[str] = []
    w, cfg, _ = make_window(say=said.append)
    assert not cfg.grammar_live
    w.open_text("", from_selection=False)
    type_text(w, "Jeg vil gerne lærer at spille.")
    assert said == [] and w.status.text() == ""


def test_mix_ups_are_off_until_chosen(app) -> None:
    w, cfg, saved = make_window()
    w.open_text("Jeg er hjem.", from_selection=False)
    assert w.pending == []
    w.kind_boxes["forvekslinger"].setChecked(True)
    assert cfg.grammar_chosen == ["forvekslinger"] and cfg.grammar_skip == [] and saved
    assert [c.replacement for c in w.pending] == ["hjemme"]
    w.kind_boxes["forvekslinger"].setChecked(False)
    assert cfg.grammar_chosen == [] and w.pending == []


def test_comma_drop_down(app) -> None:
    w, cfg, _ = make_window(comma=COMMA_WITHOUT)
    w.open_text("Jeg tror at han kommer.", from_selection=False)
    assert w.comma_choice.currentData() == COMMA_WITHOUT and w.pending == []
    w.comma_choice.setCurrentIndex(w.comma_choice.findData(COMMA_WITH))
    assert cfg.grammar_comma == COMMA_WITH
    assert [c.replacement for c in w.pending] == ["tror,"]


def test_choosing_comma_the_first_time_sets_the_drop_down(app) -> None:
    w, *_ = make_window(comma=COMMA_UNSET)
    w.open_text("Hej.", from_selection=False)
    w.choose_comma(COMMA_WITH)
    assert w.comma_choice.currentData() == COMMA_WITH
