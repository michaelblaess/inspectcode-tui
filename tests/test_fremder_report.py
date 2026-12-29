"""Ein Report aus fremder Hand darf nur angezeigt werden, nichts ausloesen."""

from __future__ import annotations

import asyncio
import webbrowser
from pathlib import Path

import pytest
from textual.app import App
from textual.widgets import DataTable, Static

from inspectcode_tui.app import InspectCodeApp
from inspectcode_tui.services.fixer import local_path

MELDUNG = "a [/x] [@click=app.quit]KLICK[/] [Remix]"


def _report(ordner: Path, wiki: str) -> Path:
    datei = ordner / "report.xml"
    datei.write_text(
        '<?xml version="1.0"?><Report ToolsVersion="1"><Information><Solution>x.sln</Solution></Information>'
        f'<IssueTypes><IssueType Id="T1" Category="C" Severity="ERROR" WikiUrl="{wiki}" /></IssueTypes>'
        f'<Issues><Project Name="P"><Issue TypeId="T1" File="[/y].cs" Line="1" Message="{MELDUNG}" />'
        "</Project></Issues></Report>",
        encoding="utf-8",
    )
    return datei


@pytest.mark.parametrize(
    ("wiki", "offen"),
    [
        ("C:/fremd/programm.exe", "https://www.jetbrains.com/"),
        ("file:///C:/fremd/programm.exe", "https://www.jetbrains.com/"),
        ("https://www.jetbrains.com/help/T1", "https://www.jetbrains.com/help/T1"),
    ],
)
def test_report_loest_nichts_aus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, wiki: str, offen: str) -> None:
    monkeypatch.setattr(InspectCodeApp, "_find_whitelist", lambda self: None)
    geoeffnet: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda url: geoeffnet.append(url))

    async def drive() -> tuple[str, str]:
        app = InspectCodeApp(xml_path=str(_report(tmp_path, wiki)), severity="HINT")
        async with app.run_test(size=(160, 45)) as pilot:
            await pilot.pause()
            app._show_code(app._findings[0])
            app._current_finding = app._findings[0]
            app.action_open_wiki()
            await pilot.pause()
            zelle = str(app.query_one("#findings-data", DataTable).get_row_at(0)[5])
            return zelle, str(app.query_one("#code-file-label", Static).render())

    zelle, label = asyncio.run(drive())
    assert zelle == MELDUNG
    assert "y].cs" in label
    assert len(geoeffnet) == 1 and geoeffnet[0].startswith(offen)


@pytest.mark.parametrize("pfad", ["\\\\server\\freigabe\\x.cs", "//server/freigabe/x.cs", "\\\\?\\UNC\\server\\x.cs"])
def test_netzwerkpfad_bleibt_lokal(tmp_path: Path, pfad: str) -> None:
    assert tmp_path in local_path(tmp_path, pfad).parents


def test_uebliche_pfade_bleiben(tmp_path: Path) -> None:
    assert local_path(tmp_path, "Core\\A.cs") == tmp_path / "Core" / "A.cs"
    assert local_path(tmp_path, "../Shared/A.cs") == tmp_path / ".." / "Shared" / "A.cs"


def test_meldungen_sind_nie_markup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Widgets reichen ``markup=True`` von sich aus durch, auch das muss ins Leere laufen."""
    gesehen: list[object] = []
    monkeypatch.setattr(App, "notify", lambda self, message, *, markup=True, **rest: gesehen.append(markup))
    InspectCodeApp.notify(InspectCodeApp.__new__(InspectCodeApp), "Titel [/x]")
    InspectCodeApp.notify(InspectCodeApp.__new__(InspectCodeApp), "Titel [/x]", markup=True)
    assert gesehen == [False, False]
