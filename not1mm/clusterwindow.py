"""
not1mm Contest logger
Email: michael.bridak@gmail.com
GPL V3
Class: ClusterWindow
Purpose: Standalone dock widget for DX cluster traffic.
"""

import html
import logging
import re
from datetime import UTC, datetime
from typing import Any

from PyQt6 import QtGui, QtNetwork
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QDockWidget

from not1mm import fsutils
from not1mm.lib import custom_options
from not1mm.lib.i18n import load_ui
from not1mm.lib.preferences import Preferences

logger = logging.getLogger(__name__)


def parse_cluster_spot(data: str) -> dict | None:
    """Split a ``DX de ...`` cluster line into a spot dict, or None."""
    parts = data.split()
    if len(parts) < 5:
        return None
    try:
        freq = float(parts[3])
    except ValueError:
        logger.debug("couldn't parse freq from datablock %s", data)
        return None
    return {
        "ts": datetime.now(UTC).isoformat(" ")[:19],
        "dx": parts[4],
        "spotter": parts[2],
        "comment": " ".join(parts[5:-1]),
        "freq": freq,
    }


class ClusterWindow(QDockWidget):
    """The Cluster window."""

    message = pyqtSignal(dict)
    clusterwindow_closed = pyqtSignal()

    def __init__(self, action, parent, spots):
        super().__init__()
        self.action = action
        self.parent = parent
        self.spots = spots

        self.clustertype = "unknown"
        self.pref = Preferences.data()
        load_ui(self, fsutils.APP_DATA_PATH / "clusterwindow.ui")
        self.setObjectName("cluster-window")
        self.clusterOutput.document().setMaximumBlockCount(1000)
        self.clusterInput.returnPressed.connect(self.input_to_cluster)
        self.connectButton.clicked.connect(self.cluster_connect)
        self.fontSizeMinus.clicked.connect(lambda: self._change_font_size(-1))
        self.fontSizePlus.clicked.connect(lambda: self._change_font_size(+1))

        font = self.clusterOutput.font()
        font.setPointSize(self.pref.get("cluster_font_size", 10))
        self.clusterOutput.setFont(font)

        # wire up the socket
        self.connected = False
        self.socket = QtNetwork.QTcpSocket()
        self.test_for_data = self.socket.bytesAvailable
        self.socket.readyRead.connect(self.cluster_receive)
        self.socket.connected.connect(self.cluster_maybeconnected)
        self.socket.disconnected.connect(self.cluster_disconnected)
        self.socket.errorOccurred.connect(self.cluster_socket_error)

        from PyQt6.QtCore import QTimer
        QTimer.singleShot(3000, self._auto_connect_cluster)

    def _auto_connect_cluster(self) -> None:
        """Automatically trigger the cluster Connect button after startup."""
        # Settings -> Custom; and the window is created at startup even when
        # it is closed: only connect when the operator has it open.
        if not custom_options.get(self.pref, "cluster_autoconnect") or not self.isVisible():
            return
        from PyQt6.QtWidgets import QPushButton
        btn = getattr(self, "connectButton", None)
        if btn is None:
            for child in self.findChildren(QPushButton):
                label = child.text().strip().lower()
                if "connect" in label and "disconnect" not in label:
                    btn = child
                    break
        if btn is not None and btn.isEnabled() and "disconnect" not in btn.text().strip().lower():
            btn.click()

    def append_message(self, message: str, bold: bool = False) -> None:
        sb = self.clusterOutput.verticalScrollBar()
        # tolerance of 4 px to account for overscroll/elastic scrolling
        at_bottom = sb.value() >= sb.maximum() - 4

        # Every line sets its own weight: QTextEdit.append() would otherwise
        # carry the bold of a sent command into all the lines after it.
        weight = "bold" if bold else "normal"
        self.clusterOutput.append(
            f'<span style="font-weight:{weight}; white-space:pre">{html.escape(message)}</span>'
        )

        if at_bottom:
            sb.setValue(sb.maximum())

    def _change_font_size(self, delta: int) -> None:
        font = self.clusterOutput.font()
        size = max(6, min(72, font.pointSize() + delta))
        font.setPointSize(size)
        self.clusterOutput.setFont(font)
        self.pref["cluster_font_size"] = size
        Preferences.save()

    def cluster_connect(self):
        """Connect to the cluster."""
        if self.connected is True:
            self.close_cluster()
            return
        server = self.pref.get("cluster_server", "dxc.nc7j.com")
        port = self.pref.get("cluster_port", 7373)
        logger.info(f"connecting to dx cluster {server} {port}")
        self.socket.connectToHost(server, port)
        self.test_for_data = self.socket.bytesAvailable
        self.setWindowTitle(f"Cluster: {server}")
        time = datetime.now(UTC).strftime("%H:%M")
        self.append_message(f"[{time}] Connecting.")
        self.connectButton.setText("Connecting")
        self.connected = True

    def cluster_maybeconnected(self) -> None:
        """Update visual state of the connect button."""
        self.connectButton.setText("Connecting")

    def cluster_socket_error(self) -> None:
        """Oopsie"""
        logger.warning(f"Socket error: {self.socket.errorString()}")

    def cluster_disconnected(self) -> None:
        """Called when socket is disconnected."""
        self.connected = False
        self.setWindowTitle("Cluster")
        time = datetime.now(UTC).strftime("%H:%M")
        self.append_message(f"[{time}] Disconnected.")
        self.connectButton.setText("Connect")

    def close_cluster(self) -> None:
        """Close socket connection"""
        if self.socket and self.socket.isOpen():
            self.socket.close()
            self.connected = False

    def _station_spotter_call(self) -> str:
        p = getattr(self, "parent", None)
        if p is not None and hasattr(p, "_configured_spotter_call"):
            c = p._configured_spotter_call()
            if c:
                return c
        st = getattr(p, "station", None)
        if isinstance(st, dict):
            c = str(st.get("Call", "") or "").strip().upper()
            if c:
                return c
        for k in ("current_op", "cluster_login"):
            c = str(self.pref.get(k, "") or "").strip().upper()
            if c:
                return c
        return ""

    def _flush_pending_spot(self) -> None:
        pend = getattr(self, "_pending_spot", "")
        if pend:
            self._pending_spot = ""
            self.cluster_send(pend)

    def cluster_send(self, cmd: str) -> None:
        """Send a command to the cluster."""
        self.append_message(f">>> {cmd}", bold=True)
        tosend = bytes(cmd + "\r\n", encoding="ascii")
        logger.debug(f">>> {cmd}")
        if self.socket and self.socket.isOpen():
            self.socket.write(tosend)

    def cluster_receive(self) -> None:
        """Process waiting bytes"""
        while self.test_for_data():
            data = self.socket.readLine()

            try:  # strip BEL chars from messages, no one wants these
                data = str(data, "utf-8").replace("\x07", "").strip()
            except UnicodeDecodeError:
                continue

            logger.debug(f"< {data}")
            self.append_message(data)

            if data.startswith("DX de"):
                spot = parse_cluster_spot(data)
                if spot is not None:
                    logger.debug(f"{spot}")
                    _allowed = getattr(self.parent, "_spot_allowed_for_contest", None)
                    if _allowed is not None and not _allowed(spot):
                        continue
                    self.spots.ingest(spot)
                continue

            if "ar-cluster" in data.lower():
                self.clustertype = "ar-cluster"
            if "dxspider" in data.lower():
                self.clustertype = "dxspider"

            if (
                "login:" in data.lower()
                or "call:" in data.lower()
                or "callsign:" in data.lower()
            ):
                login = (
                    self._station_spotter_call()
                    or self.pref.get("cluster_login", "")
                    or self.pref.get("current_op", "")
                )
                self._logged_call = str(login).strip().upper()
                self.cluster_send(login)
                try:
                    from PyQt6.QtCore import QTimer
                    QTimer.singleShot(1500, self._flush_pending_spot)
                except Exception:
                    pass

            if "password:" in data.lower():
                self.cluster_send(self.pref.get("cluster_password", ""))

            if "HELLO" in data.upper():
                self.test_for_data = self.socket.canReadLine
                self.connectButton.setText("Connected")
                self.cluster_send(self.pref.get("cluster_filter", ""))
                if self.clustertype == "ar-cluster":
                    self.cluster_send("set dx extension Section")
                    self.cluster_send(
                        "set dx mode " + self.pref.get("cluster_mode", "OPEN")
                    )
                    self.cluster_send("sh wwv 1")
                else:
                    self.cluster_send("show/wwv 1")
                logger.debug(f"callsign login acknowledged {data}")
                _pend = getattr(self, "_pending_spot", "")
                if _pend:
                    self._pending_spot = ""
                    self.cluster_send(_pend)

            if "BEACON" in data:
                pass

            # wwv data
            if match := re.search(
                r"(\d{2}-\w{3}-\d{4})\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(.*?)\s+<(\w+)>",
                data,
            ):
                cmd: dict[Any, Any] = {}
                cmd["cmd"] = "SPACEWEATHER"
                cmd["date"] = match.group(1)
                cmd["hour"] = match.group(2)
                cmd["sfi"] = match.group(3)
                cmd["aindex"] = match.group(4)
                cmd["kindex"] = match.group(5)
                cmd["conditions"] = match.group(6).strip()
                cmd["source"] = match.group(7)
                self.message.emit(cmd)

    def input_to_cluster(self):
        data = self.clusterInput.text()
        self.cluster_send(data)
        self.clusterInput.clear()

    def msg_from_main(self, packet):
        """Process messages from the main screen."""

        if packet.get("cmd", "") == "SPOTDX":
            if "dx" in packet and "freq" in packet:
                dx = str(packet.get("dx", "")).strip().upper()
                freq_val = f"{float(packet.get('freq', 0)):.1f}"
                spotter = str(packet.get("spotter", "") or self._station_spotter_call()).strip().upper()
                spotdx = f"dx {freq_val} {dx}"
                logged = getattr(self, "_logged_call", "")
                if not self.isVisible():
                    self.show()
                if not self.connected:
                    self._pending_spot = spotdx
                    self.cluster_connect()
                elif spotter and logged and spotter != logged:
                    self._pending_spot = spotdx
                    self.close_cluster()
                    self.cluster_connect()
                else:
                    self.cluster_send(spotdx)

    def closeEvent(self, _event: QtGui.QCloseEvent) -> None:
        """Triggered when instance closes. Cluster connection stays open."""
        if self.parent.main_window_closing is False:
            self.action.setChecked(False)
        self.clusterwindow_closed.emit()
        _event.accept()
