"""Settings -> Custom: every option defaults to stock NOT1MM behaviour."""

from types import SimpleNamespace

from PyQt6 import QtWidgets

from not1mm.lib import custom_options


def test_defaults_are_stock_behaviour():
    assert custom_options.get({}, "cluster_ssb_only") is False
    assert custom_options.get({}, "bandmap_phone_only") is False
    assert custom_options.get({}, "f1_cq_without_shift") is False
    assert custom_options.get({}, "auto_spot_sp") is False
    assert custom_options.get({}, "cluster_autoconnect") is False
    assert custom_options.get({}, "checkwindow_master_only") is False
    assert custom_options.get({}, "voice_pipewire_sink") == ""


def test_tab_round_trip(qtbot=None):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    pref = {"cluster_ssb_only": True, "voice_pipewire_sink": "my_sink"}
    dialog = SimpleNamespace(preference=pref, tabWidget=QtWidgets.QTabWidget())
    custom_options.add_tab(dialog)
    assert dialog.tabWidget.tabText(dialog.tabWidget.count() - 1) == "Custom"
    assert dialog.custom_checks["cluster_ssb_only"].isChecked()
    assert not dialog.custom_checks["f1_cq_without_shift"].isChecked()
    assert dialog.custom_voice_sink.currentText() == "my_sink"

    dialog.custom_checks["f1_cq_without_shift"].setChecked(True)
    dialog.custom_checks["cluster_ssb_only"].setChecked(False)
    dialog.custom_voice_sink.setCurrentText("")
    custom_options.save(dialog)
    assert pref["f1_cq_without_shift"] is True
    assert pref["cluster_ssb_only"] is False
    assert pref["voice_pipewire_sink"] == ""
    assert app is not None
