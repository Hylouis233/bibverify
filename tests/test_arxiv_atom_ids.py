"""Regression tests for preserving complete arXiv identifiers in Atom entries."""

import json

import pytest
from typer.testing import CliRunner

from bibverify.checker import BibTeXChecker
from bibverify.cli import app
from bibverify.config import PROVIDER_DEFAULTS
from bibverify.models import QueryStatus


def feed(identifier, scheme="https"):
    return f"""<feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>{scheme}://arxiv.org/abs/{identifier}</id>
        <title>Example bibliographic fixture</title>
        <author><name>Ada Lovelace</name></author>
        <published>2003-07-07T00:00:00Z</published>
      </entry>
    </feed>""".encode()


@pytest.mark.parametrize(
    ("identifier", "scheme", "base_id"),
    [
        ("hep-ex/0307015", "http", "hep-ex/0307015"),
        ("hep-ex/0307015v2", "https", "hep-ex/0307015"),
        ("math.GT/0309136v12", "https", "math.gt/0309136"),
        ("0706.0001v2", "http", "0706.0001"),
        ("2601.00001v1", "https", "2601.00001"),
    ],
)
def test_atom_ids_preserve_archive_and_version(
    tmp_path, requests_mock, identifier, scheme, base_id
):
    checker = BibTeXChecker(tmp_path / "missing.json", dry_run=True)
    route = requests_mock.get(
        "https://export.arxiv.org/api/query", content=feed(identifier, scheme)
    )

    result = checker.provider_registry["arxiv"].lookup(
        "", {"eprint": identifier, "archiveprefix": "arXiv"}
    )

    assert route.last_request.qs["id_list"] == [base_id]
    assert result.status is QueryStatus.MATCHED
    assert result.best.entry["eprint"] == identifier
    assert result.best.assessment.signals["shared_identifiers"] == "arxiv"


def test_same_serial_in_different_archives_is_identifier_conflict(tmp_path, requests_mock):
    checker = BibTeXChecker(tmp_path / "missing.json", dry_run=True)
    requests_mock.get("https://export.arxiv.org/api/query", content=feed("hep-ex/0307015"))
    entry = {
        "eprint": "hep-ph/0307015",
        "archiveprefix": "arXiv",
        "title": "Example bibliographic fixture",
        "author": "Ada Lovelace",
        "year": "2003",
    }

    result = checker.provider_registry["arxiv"].lookup(entry["title"], entry)

    assert result.status is QueryStatus.IDENTIFIER_CONFLICT
    assert result.best.assessment.signals["identifier_conflicts"] == "arxiv"


def test_cli_dry_run_resolves_legacy_id(tmp_path, requests_mock):
    bib = tmp_path / "refs.bib"
    original = b"@article{demo, eprint={hep-ex/0307015}, archivePrefix={arXiv}}\n"
    bib.write_bytes(original)
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "language": "EN",
                "platforms": {name: {"enabled": name == "arxiv"} for name in PROVIDER_DEFAULTS},
                "output_dir": "output",
                "query_settings": {"delay_between_requests": 0},
            }
        ),
        encoding="utf-8",
    )
    requests_mock.get("https://export.arxiv.org/api/query", content=feed("hep-ex/0307015v2"))

    result = CliRunner().invoke(
        app, ["check", str(bib), "--config", str(config), "--dry-run", "--json"]
    )

    assert result.exit_code == 0, result.stdout
    report = json.loads(result.stdout)
    assert report["complete"] is True
    assert report["counts"]["verified"] == 1
    candidate = report["entries"][0]["candidates"][0]
    assert candidate["entry"]["eprint"] == "hep-ex/0307015v2"
    assert bib.read_bytes() == original
    assert not (tmp_path / "output").exists()
