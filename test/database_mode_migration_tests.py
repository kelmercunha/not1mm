"""Logs written before 26.12.13 keep rig mode spellings (USB, LSB, CW-R)."""

import sqlite3

from not1mm import fsutils
from not1mm.lib.database import DataBase


def _db(path):
    return DataBase(str(path), fsutils.APP_DATA_PATH)


def test_old_modes_are_normalized_with_a_backup(tmp_path):
    path = tmp_path / "old.db"
    db = _db(path)
    rows = [("HK1T", "USB"), ("W1AW", "LSB"), ("K1ABC", "CW-R"), ("G4X", "SSB")]
    for n, (call, mode) in enumerate(rows):
        c = dict(db.empty_contact, TS=f"2026-12-12 00:0{n}:00", Call=call, Mode=mode,
                 Band=28.0, ContestNR=1, ID=str(n), Run1Run2="", NetBiosName="")
        cols = ", ".join(c)
        db.conn.execute(f"insert into DXLOG ({cols}) values ({', '.join('?' * len(c))})",
                        tuple(c.values()))
    db.conn.commit()
    db.conn.close()

    db = _db(path)
    modes = {r["Call"]: r["Mode"] for r in db.conn.execute("select Call, Mode from DXLOG")}
    assert modes == {"HK1T": "SSB", "W1AW": "SSB", "K1ABC": "CW", "G4X": "SSB"}

    backup = tmp_path / "old.db.antes_modos"
    assert backup.exists()
    old = dict(sqlite3.connect(backup).execute("select Call, Mode from DXLOG").fetchall())
    assert old["HK1T"] == "USB"


def test_a_normalized_log_is_left_alone(tmp_path):
    path = tmp_path / "new.db"
    _db(path).conn.close()
    _db(path).conn.close()
    assert not (tmp_path / "new.db.antes_modos").exists()
