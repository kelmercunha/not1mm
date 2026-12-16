"""Settings -> Custom: every option defaults to stock NOT1MM behaviour."""

from types import SimpleNamespace

from PyQt6 import QtWidgets

from not1mm.lib import custom_options


def test_defaults_are_stock_behaviour():
    assert custom_options.get({}, "cluster_mode_filter") == "off"
    assert custom_options.get({}, "bandmap_hide_other_modes") is False
    assert custom_options.get({}, "sp_callframe") is False
    assert custom_options.get({}, "nav_follows_filters") is False
    assert custom_options.get({}, "f1_cq_without_shift") is False
    assert custom_options.get({}, "auto_spot_sp") is False
    assert custom_options.get({}, "cluster_autoconnect") is False
    assert custom_options.get({}, "checkwindow_master_only") is False
    assert custom_options.get({}, "voice_pipewire_sink") == ""


def test_tab_round_trip(qtbot=None):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    pref = {"bandmap_hide_other_modes": True, "cluster_mode_filter": "CW",
            "voice_pipewire_sink": "my_sink"}
    dialog = SimpleNamespace(preference=pref, tabWidget=QtWidgets.QTabWidget())
    custom_options.add_tab(dialog)
    assert dialog.tabWidget.tabText(dialog.tabWidget.count() - 1) == "Custom"
    assert dialog.custom_checks["bandmap_hide_other_modes"].isChecked()
    assert dialog.custom_cluster_modes.currentData() == "CW"
    assert not dialog.custom_checks["f1_cq_without_shift"].isChecked()
    assert dialog.custom_voice_sink.currentText() == "my_sink"

    dialog.custom_checks["f1_cq_without_shift"].setChecked(True)
    dialog.custom_checks["bandmap_hide_other_modes"].setChecked(False)
    dialog.custom_cluster_modes.setCurrentIndex(custom_options.MODE_FILTERS.index("SSB+CW"))
    dialog.custom_voice_sink.setCurrentText("")
    custom_options.save(dialog)
    assert pref["f1_cq_without_shift"] is True
    assert pref["bandmap_hide_other_modes"] is False
    assert pref["cluster_mode_filter"] == "SSB+CW"
    assert pref["voice_pipewire_sink"] == ""
    assert app is not None
