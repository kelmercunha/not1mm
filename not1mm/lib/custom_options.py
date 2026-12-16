"""Options of the kelmercunha/not1mm `custom` branch.

Every option defaults to the stock NOT1MM behaviour, so a new operator gets
plain NOT1MM until they turn something on in Settings -> Custom.
"""

from PyQt6 import QtWidgets

DEFAULTS = {
    # Voice keyer: play through PipeWire to this sink (node name), e.g. the
    # sound card wired to the rig's DATA jack.  Empty = stock playback through
    # the "Sound device" chosen in the Audio tab.
    "voice_pipewire_sink": "",
    # While the voice keyer plays, mute this PipeWire source (the operator's
    # microphone) and any loopback, so the mic does not mix into the macro.
    "voice_mute_mic_source": "",
    # Cluster: accept only SSB spots inside the phone segments of the bands the
    # loaded contest uses (20 m, 15 m and 10 m).
    "cluster_ssb_only": False,
    # Bandmap: hide spots below the phone segment (20 m, 15 m, 10 m).
    "bandmap_phone_only": False,
    # F1 calls CQ without Shift; Shift+F1 does what F1 normally does.
    "f1_cq_without_shift": False,
    # Spot every S&P contact on the cluster (the "Spot S&P" checkbox).
    "auto_spot_sp": False,
    # Connect to the cluster at startup when the cluster window is open.
    "cluster_autoconnect": False,
    # Check Partial window: only the Master list, in a large bold font.
    "checkwindow_master_only": False,
}

# Phone segments used by cluster_ssb_only and bandmap_phone_only (kHz).
PHONE_SEGMENTS = {
    "20m": (14100.0, 14350.0),
    "15m": (21200.0, 21450.0),
    "10m": (28350.0, 28800.0),
}


def get(pref: dict, key: str):
    """The option's value, or its stock default."""
    return pref.get(key, DEFAULTS[key])


_TEXTS = {
    "cluster_ssb_only": (
        "Cluster: only SSB spots in the phone segments (20/15/10 m) of the contest bands",
        "Drops CW, digital and out-of-segment spots before they reach the bandmap.",
    ),
    "bandmap_phone_only": (
        "Bandmap: hide spots below the phone segment (20/15/10 m)",
        "Below 14100, 21200 and 28350 kHz nothing is drawn.",
    ),
    "f1_cq_without_shift": (
        "F1 calls CQ without Shift (Shift+F1 does the normal F1)",
        "",
    ),
    "auto_spot_sp": (
        "Spot S&P contacts on the cluster automatically",
        "Same as the 'Spot S&P' checkbox above the callsign.",
    ),
    "cluster_autoconnect": (
        "Connect to the cluster at startup (when its window is open)",
        "",
    ),
    "checkwindow_master_only": (
        "Check Partial: show only the Master list, in a large font (takes effect on restart)",
        "",
    ),
}


def add_tab(dialog) -> None:
    """Add the Custom tab to the Settings dialog."""
    pref = dialog.preference
    page = QtWidgets.QWidget()
    form = QtWidgets.QVBoxLayout(page)

    box = QtWidgets.QGroupBox("Voice keyer (PipeWire)")
    grid = QtWidgets.QFormLayout(box)
    dialog.custom_voice_sink = QtWidgets.QComboBox()
    dialog.custom_voice_sink.setEditable(True)
    dialog.custom_mic_source = QtWidgets.QComboBox()
    dialog.custom_mic_source.setEditable(True)
    sinks, sources = _pipewire_devices()
    dialog.custom_voice_sink.addItems([""] + sinks)
    dialog.custom_mic_source.addItems([""] + sources)
    dialog.custom_voice_sink.setCurrentText(get(pref, "voice_pipewire_sink"))
    dialog.custom_mic_source.setCurrentText(get(pref, "voice_mute_mic_source"))
    dialog.custom_voice_sink.setToolTip(
        "Empty: the voice keyer uses the Sound device of the Audio tab."
    )
    dialog.custom_mic_source.setToolTip("Empty: nothing is muted while the keyer plays.")
    grid.addRow("Play voice macros on:", dialog.custom_voice_sink)
    grid.addRow("Mute this mic while playing:", dialog.custom_mic_source)
    form.addWidget(box)

    dialog.custom_checks = {}
    for key, (text, tip) in _TEXTS.items():
        chk = QtWidgets.QCheckBox(text)
        chk.setChecked(bool(get(pref, key)))
        if tip:
            chk.setToolTip(tip)
        dialog.custom_checks[key] = chk
        form.addWidget(chk)
    form.addStretch(1)
    dialog.tabWidget.addTab(page, "Custom")


def save(dialog) -> None:
    """Write the Custom tab back to the preferences."""
    pref = dialog.preference
    pref["voice_pipewire_sink"] = dialog.custom_voice_sink.currentText().strip()
    pref["voice_mute_mic_source"] = dialog.custom_mic_source.currentText().strip()
    for key, chk in dialog.custom_checks.items():
        pref[key] = chk.isChecked()


def _pipewire_devices():
    """(sink names, source names) known to PipeWire/PulseAudio, if any."""
    import shutil
    import subprocess

    if not shutil.which("pactl"):
        return [], []

    def names(kind):
        try:
            out = subprocess.run(
                ["pactl", "list", "short", kind], capture_output=True, text=True, timeout=3
            ).stdout
        except (OSError, subprocess.SubprocessError):
            return []
        return [
            line.split("\t")[1]
            for line in out.splitlines()
            if "\t" in line and not line.split("\t")[1].endswith(".monitor")
        ]

    return names("sinks"), names("sources")
