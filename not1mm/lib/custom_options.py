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
    # Cluster: which spot modes to accept, on every band of the contest:
    # "off" (all), "auto" (the loaded contest's mode), "SSB", "CW" or "SSB+CW".
    "cluster_mode_filter": "off",
    # Bandmap: hide spots of modes the loaded contest does not use
    # (SSB contest: CW and digital; CW contest: SSB and digital; mixed: digital).
    "bandmap_hide_other_modes": False,
    # S&P: show the spot on the VFO above the callsign box (green: workable,
    # click to fill; red: dupe) and clear the inputs when the VFO moves away.
    "sp_callframe": False,
    # Arrow keys (next/previous spot) skip the spots hidden by the bandmap
    # filters (Show Only Multipliers / Non-Multipliers / Mult+QSO).
    "nav_follows_filters": False,
    # F1 calls CQ without Shift; Shift+F1 does what F1 normally does.
    "f1_cq_without_shift": False,
    # Spot every S&P contact on the cluster (the "Spot S&P" checkbox).
    "auto_spot_sp": False,
    # Connect to the cluster at startup when the cluster window is open.
    "cluster_autoconnect": False,
    # Check Partial window: only the Master list, in a large bold font.
    "checkwindow_master_only": False,
}

MODE_FILTERS = ["off", "auto", "SSB", "CW", "SSB+CW"]
_PHONE = {"SSB", "AM", "FM"}
_MODE_SETS = {"SSB": _PHONE, "CW": {"CW"}, "SSB+CW": _PHONE | {"CW"}}
# The Mode a contest plugin declares (CW, SSB, BOTH, RTTY) -> accepted modes.
_CONTEST_MODES = {"SSB": "SSB", "CW": "CW", "BOTH": "SSB+CW"}
# Digital modes the cluster comment may name that the stock parser does not know.
_EXTRA_DIGITAL = ("JS8", "SSTV", "JT65", "JT9", "MSK144", "Q65", "DATA", "DIGI", "OLIVIA", "FT8", "FT4")


def contest_modes(contest):
    """Modes the loaded contest uses, or None when it cannot be told (RTTY, none)."""
    key = _CONTEST_MODES.get(str(getattr(contest, "Mode", "") or "").upper())
    return _MODE_SETS[key] if key else None


def filter_modes(choice: str, contest):
    """Accepted modes for a filter choice, or None for no filtering."""
    if choice == "auto":
        return contest_modes(contest)
    return _MODE_SETS.get(choice)


def spot_mode_of(spot: dict) -> str:
    """The spot's internal mode (CW, SSB, FT8, DIGI...): stored, else derived."""
    comment = str(spot.get("comment", "") or "").upper()
    if any(tag in comment for tag in _EXTRA_DIGITAL):
        return "DIGI"
    mode = spot.get("mode")
    if not mode:
        from not1mm.lib.spots import spot_mode

        mode = spot_mode(spot, "")
    return str(mode or "").upper()


def mode_allowed(spot: dict, modes) -> bool:
    """Whether the spot's mode is in *modes* (None = everything allowed)."""
    if not modes:
        return True
    mode = spot_mode_of(spot)
    return mode in modes if mode else True


def get(pref: dict, key: str):
    """The option's value, or its stock default."""
    return pref.get(key, DEFAULTS[key])


_TEXTS = {
    "bandmap_hide_other_modes": (
        "Bandmap: hide modes the contest does not use (SSB / CW / mixed)",
        "SSB contest: hides CW and digital. CW contest: hides SSB and digital. "
        "Mixed contest (e.g. ARRL 10): hides digital only.",
    ),
    "sp_callframe": (
        "S&P: show the spotted station above the callsign while tuning (green / red)",
        "Green: can be worked, click to fill the callsign. Red: dupe. "
        "Moving the VFO 200 Hz away clears the inputs.",
    ),
    "nav_follows_filters": (
        "Arrow keys jump only to spots shown by the bandmap filters",
        "Show Only Multipliers / Non-Multipliers / Mult+QSO in the bandmap menu.",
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

    row = QtWidgets.QHBoxLayout()
    row.addWidget(QtWidgets.QLabel("Cluster: accept spots of mode"))
    dialog.custom_cluster_modes = QtWidgets.QComboBox()
    labels = {"off": "All (no filter)", "auto": "Contest mode (automatic)",
              "SSB": "SSB", "CW": "CW", "SSB+CW": "SSB + CW"}
    for value in MODE_FILTERS:
        dialog.custom_cluster_modes.addItem(labels[value], value)
    dialog.custom_cluster_modes.setCurrentIndex(
        max(0, MODE_FILTERS.index(get(pref, "cluster_mode_filter"))
            if get(pref, "cluster_mode_filter") in MODE_FILTERS else 0)
    )
    dialog.custom_cluster_modes.setToolTip(
        "On every band of the contest. Automatic: SSB contest -> SSB, CW contest -> CW, "
        "mixed contest -> SSB + CW. Digital spots are dropped by every choice but 'All'."
    )
    row.addWidget(dialog.custom_cluster_modes)
    row.addStretch(1)
    form.addLayout(row)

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
    pref["cluster_mode_filter"] = dialog.custom_cluster_modes.currentData()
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
