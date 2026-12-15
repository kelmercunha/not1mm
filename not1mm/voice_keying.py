import os
import re
import shutil
import subprocess
"""
Not1MM Contest logger
Email: michael.bridak@gmail.com
GPL V3
Class: Voice
Purpose: A voice keying class to handle playing soundfiles and activating PTT
         Run in it's own thread.
"""

import logging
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

from not1mm.lib.preferences import Preferences

logger = logging.getLogger(__name__)


# Placa que leva o audio ao radio (entrada DATA traseira do FT-891) e o
# microfone do headset.  Podem ser trocados pelas variaveis de ambiente
# NOT1MM_VOICE_SINK e NOT1MM_MIC_SOURCE.
VOICE_SINK = os.environ.get(
    "NOT1MM_VOICE_SINK",
    "alsa_output.usb-C-Media_Electronics_Inc._USB_PnP_Sound_Device-00.analog-stereo-output",
)
MIC_SOURCE = os.environ.get(
    "NOT1MM_MIC_SOURCE", "alsa_input.usb-0d8c_USB_Sound_Device-00.analog-stereo"
)
_mic_was_muted = None


def _source_muted(name: str):
    try:
        out = subprocess.check_output(
            ["pactl", "get-source-mute", name], text=True, stderr=subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        )
        return "yes" in out.lower()
    except Exception:
        return None


def _set_loopback_quiet(quiet: bool) -> None:
    """Cala o microfone e o loopback (mic -> radio) enquanto o voice keyer toca.

    Usa mute em vez de volume, para devolver o microfone exatamente como estava.
    """
    global _mic_was_muted
    try:
        if quiet:
            _mic_was_muted = _source_muted(MIC_SOURCE)
            subprocess.run(["pactl", "set-source-mute", MIC_SOURCE, "1"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif _mic_was_muted is not None:
            subprocess.run(["pactl", "set-source-mute", MIC_SOURCE,
                            "1" if _mic_was_muted else "0"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        mute_flag = "1" if quiet else "0"
        out = subprocess.check_output(
            ["pactl", "list", "sink-inputs"],
            text=True,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        )
        cur_id = None
        is_lb = False
        for line in out.splitlines() + ["Sink Input #0"]:
            m = re.match(r"^Sink Input #(\d+)", line.strip())
            if m:
                if cur_id and is_lb:
                    subprocess.run(
                        ["pactl", "set-sink-input-mute", cur_id, mute_flag],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                cur_id = m.group(1)
                is_lb = False
            elif "loopback" in line.lower():
                is_lb = True
    except Exception:
        pass


def _player_cmd(player: str, filename: str) -> list:
    """Linha de comando para tocar o arquivo na placa do radio."""
    name = Path(player).name
    if name == "pw-play":
        return [player, f"--target={VOICE_SINK}", filename]
    if name == "paplay":
        return [player, f"--device={VOICE_SINK}", filename]
    return [player, filename]


def has_output_device(sounddevice_name="default") -> bool:
    """Return True when a native system audio player is available."""
    return bool(shutil.which("pw-play") or shutil.which("paplay") or shutil.which("aplay"))


def _resolve_usb_audio_device():
    """Retorna o índice do dispositivo de saída USB ICUSBAUDIO7D no sounddevice."""
    try:
        import sounddevice as sd
        for idx, dev in enumerate(sd.query_devices()):
            if dev.get("max_output_channels", 0) > 0 and "ICUSBAUDIO7D" in dev.get("name", ""):
                return idx
    except Exception:
        pass
    return None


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

    def run(self):
        self._proc = None
        player = shutil.which("pw-play") or shutil.which("paplay") or shutil.which("aplay")
        while not self.time_to_quit:
            keyed = False
            while len(self.voicings):
                if not keyed:
                    _set_loopback_quiet(True)
                    QThread.msleep(25)
                    self.ptt_on.emit()
                    keyed = True
                filename = self.voicings.pop(0)
                self.nonblocking = len(self.voicings)
                if Path(filename).is_file() and player:
                    logger.debug("Voicing: %s", filename)
                    try:
                        self._proc = subprocess.Popen(
                            _player_cmd(player, str(filename)),
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        while self._proc.poll() is None:
                            QThread.msleep(40)
                    except Exception as err:
                        logger.warning("%s", f"{err}")
                    finally:
                        self._proc = None
            if keyed:
                self.ptt_off.emit()
                QThread.msleep(25)
                _set_loopback_quiet(False)
            QThread.msleep(50)

    def stop_voice(self) -> None:
        """
        empty the voicings list and terminate active audio process.
        """
        self.voicings.clear()
        proc = getattr(self, "_proc", None)
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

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
        if sd is None:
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
