"""
Not1MM Contest logger
Email: michael.bridak@gmail.com
GPL V3
Class: Voice
Purpose: A voice keying class to handle playing soundfiles and activating PTT
         Run in it's own thread.
"""

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

try:
    import sounddevice as sd
except OSError as exception:
    print(exception)
    print("portaudio is not installed")
    sd = None
import numpy as np
import soundfile as sf
from PyQt6.QtCore import QObject, QThread, pyqtSignal

from not1mm.lib import custom_options
from not1mm.lib.preferences import Preferences

logger = logging.getLogger(__name__)


# --- PipeWire mode (custom branch) -------------------------------------------
# With Settings -> Custom -> "Play voice macros on" filled in, the macros play
# through pw-play/paplay on that sink instead of PortAudio.  The environment
# variables NOT1MM_VOICE_SINK / NOT1MM_MIC_SOURCE override the settings.


def _pipewire_sink() -> str:
    pref = Preferences.data()
    return os.environ.get("NOT1MM_VOICE_SINK") or custom_options.get(
        pref, "voice_pipewire_sink"
    )


def _mic_source() -> str:
    pref = Preferences.data()
    return os.environ.get("NOT1MM_MIC_SOURCE") or custom_options.get(
        pref, "voice_mute_mic_source"
    )


def _player():
    return shutil.which("pw-play") or shutil.which("paplay")


def _pipewire_mode() -> bool:
    return bool(_pipewire_sink() and _player())


def _player_cmd(player: str, sink: str, filename: str) -> list:
    if Path(player).name == "pw-play":
        return [player, f"--target={sink}", filename]
    return [player, f"--device={sink}", filename]


_mic_was_muted = None


def _source_muted(name: str):
    try:
        out = subprocess.check_output(
            ["pactl", "get-source-mute", name],
            text=True,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        )
        return "yes" in out.lower()
    except (OSError, subprocess.SubprocessError):
        return None


def _set_loopback_quiet(quiet: bool) -> None:
    """Mute the mic and any loopback while a macro plays; restore them after."""
    global _mic_was_muted
    mic = _mic_source()
    if not mic:
        return
    try:
        if quiet:
            _mic_was_muted = _source_muted(mic)
            subprocess.run(["pactl", "set-source-mute", mic, "1"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif _mic_was_muted is not None:
            subprocess.run(["pactl", "set-source-mute", mic, "1" if _mic_was_muted else "0"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out = subprocess.check_output(
            ["pactl", "list", "sink-inputs"], text=True, stderr=subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        )
        cur_id, is_lb = None, False
        for line in out.splitlines() + ["Sink Input #0"]:
            m = re.match(r"^Sink Input #(\d+)", line.strip())
            if m:
                if cur_id and is_lb:
                    subprocess.run(["pactl", "set-sink-input-mute", cur_id, "1" if quiet else "0"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                cur_id, is_lb = m.group(1), False
            elif "loopback" in line.lower():
                is_lb = True
    except (OSError, subprocess.SubprocessError):
        pass


def has_output_device(sounddevice_name="default") -> bool:
    """Return True when the selected output audio device is available."""
    if _pipewire_mode():
        return True
    if sd is None:
        return False
    try:
        sd.check_output_settings(device=sounddevice_name)
    except (sd.PortAudioError, ValueError, TypeError):
        return False
    return True


def resample(data, from_rate: float, to_rate: float):
    """Linearly resample mono (1-D) or multichannel (2-D) audio to to_rate."""
    if from_rate == to_rate or len(data) == 0:
        return data
    n_out = max(1, round(len(data) * to_rate / from_rate))
    src = np.arange(len(data))
    dst = np.linspace(0, len(data) - 1, n_out)
    if data.ndim == 1:
        return np.interp(dst, src, data).astype(np.float32)
    return np.column_stack(
        [np.interp(dst, src, data[:, ch]) for ch in range(data.shape[1])]
    ).astype(np.float32)


class Voice(QObject):
    """Voice class"""

    ptt_on = pyqtSignal()
    ptt_off = pyqtSignal()
    data_path = None
    sounddevice = None
    nonblocking = False
    voicings = []  # noqa: RUF012

    def __init__(self) -> None:
        super().__init__()
        """setup interface"""
        self.pref = Preferences.data()
        self.time_to_quit = False

    def _run_pipewire(self) -> None:
        """Play the queued files with pw-play/paplay on the configured sink."""
        player, sink = _player(), _pipewire_sink()
        _set_loopback_quiet(True)
        QThread.msleep(25)
        self.ptt_on.emit()
        while len(self.voicings):
            filename = self.voicings.pop(0)
            self.nonblocking = len(self.voicings)
            if not Path(filename).is_file():
                continue
            logger.debug("Voicing (PipeWire): %s", filename)
            try:
                self._proc = subprocess.Popen(
                    _player_cmd(player, sink, str(filename)),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                while self._proc.poll() is None:
                    QThread.msleep(40)
            except OSError as err:
                logger.warning("%s", f"{err}")
            finally:
                self._proc = None
        self.ptt_off.emit()
        QThread.msleep(25)
        _set_loopback_quiet(False)

    def run(self):
        self._proc = None
        while not self.time_to_quit:
            if len(self.voicings) and _pipewire_mode():
                self._run_pipewire()
                continue
            keyed = False
            while len(self.voicings):
                if not has_output_device(self.sounddevice):
                    logger.warning("No available output sound device for voice keying.")
                    self.voicings.clear()
                    break
                if not keyed:
                    self.ptt_on.emit()
                    keyed = True
                filename = self.voicings.pop(0)
                self.nonblocking = len(self.voicings)
                if Path(filename).is_file():
                    logger.debug("Voicing: %s", filename)
                    data, file_rate = sf.read(filename, dtype="float32")
                    try:
                        sd.default.device = self.sounddevice
                        # Play at the device's native rate: some host APIs
                        # (e.g. JACK/PipeWire) reject any other rate.
                        out_rate = sd.query_devices(self.sounddevice, "output")[
                            "default_samplerate"
                        ]
                        data = resample(data, file_rate, out_rate)
                        sd.play(data, out_rate, blocking=False)
                        if self.nonblocking > 0:
                            sd.wait()
                        # https://snyk.io/advisor/python/sounddevice/functions/sounddevice.PortAudioError
                    except sd.PortAudioError as err:
                        logger.warning("%s", f"{err}")
            try:
                while sd.get_stream().active:
                    QThread.msleep(100)
            except (RuntimeError, AttributeError):
                pass
            if keyed:
                self.ptt_off.emit()
            QThread.msleep(100)

    def stop_voice(self) -> None:
        """
        empty the voicings list and call sd.stop().


        Returns
        -------
        None
        """
        self.voicings.clear()
        proc = getattr(self, "_proc", None)
        if proc is not None and proc.poll() is None:
            proc.terminate()
        if sd is None:
            return
        if self.nonblocking == 0:
            sd.stop()

    def voice_string(self, the_string: str) -> None:
        """
        voices string using nato phonetics.

        Parameters
        ----------
        the_string : str
        String to voicify.

        Returns
        -------
        None
        """

        logger.debug("Voicing: %s", the_string)
        if sd is None and not _pipewire_mode():
            logger.warning("Sounddevice/portaudio not installed.")
            return
        if not has_output_device(self.sounddevice):
            logger.warning("No available output sound device for voice keying.")
            return
        op_path = self.data_path / self.pref.get("current_op", "").replace("/", "-")

        char_iterator = iter(the_string.lower())

        for char in char_iterator:
            if char == "[":
                substring = ""
                for sub_char in char_iterator:
                    if sub_char == "]":
                        break
                    substring += sub_char
                filename = f"{op_path!s}/{substring}.wav"
                if Path(filename).is_file():
                    self.voicings.append(filename)
            if char in "abcdefghijklmnopqrstuvwxyz 1234567890[]":
                if char == " ":
                    char = "space"
                filename = f"{op_path!s}/{char}.wav"
                if Path(filename).is_file():
                    logger.debug("Voicing: %s", filename)
                    self.voicings.append(filename)
