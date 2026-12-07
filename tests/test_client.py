import itertools
from datetime import date
from decimal import Decimal

import pytest

from bcb_elt import client


def test_date_windows_split_long_period_without_gaps_or_overlap():
    windows = list(client.date_windows(date(2000, 1, 1), date(2024, 12, 31), max_days=3650))
    assert windows[0][0] == date(2000, 1, 1)
    assert windows[-1][1] == date(2024, 12, 31)
    for (_, prev_end), (next_start, _) in itertools.pairwise(windows):
        assert (next_start - prev_end).days == 1
    assert all((e - s).days < 3650 for s, e in windows)


def test_date_windows_empty_when_start_after_end():
    assert list(client.date_windows(date(2024, 2, 1), date(2024, 1, 1))) == []


@pytest.mark.parametrize(
    "raw,expected",
    [
        ({"data": "02/01/2024", "valor": "11.75"}, (date(2024, 1, 2), Decimal("11.75"))),
        ({"data": "31/12/2023", "valor": "0.043739"}, (date(2023, 12, 31), Decimal("0.043739"))),
        ({"data": "2024-01-02", "valor": "1"}, None),
        ({"data": "02/01/2024", "valor": ""}, None),
        ({"valor": "1"}, None),
    ],
)
def test_parse_observation(raw, expected):
    assert client.parse_observation(raw) == expected


class FakeResponse:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, params, timeout):
        self.calls.append(params)
        return self.responses.pop(0)


def test_fetch_series_chunks_and_deduplicates():
    session = FakeSession(
        [
            FakeResponse(200, [{"data": "02/01/2014", "valor": "10.00"}, {"data": "03/01/2014", "valor": "10.00"}]),
            FakeResponse(200, [{"data": "03/01/2014", "valor": "10.50"}, {"data": "02/01/2024", "valor": "11.75"}]),
        ]
    )
    rows = client.fetch_series(432, date(2014, 1, 1), date(2024, 1, 31), session=session)
    assert len(session.calls) == 2  # período > 10 anos => 2 janelas
    assert session.calls[0]["dataInicial"] == "01/01/2014"
    assert rows == [
        (date(2014, 1, 2), Decimal("10.00")),
        (date(2014, 1, 3), Decimal("10.50")),
        (date(2024, 1, 2), Decimal("11.75")),
    ]


def test_fetch_series_treats_404_as_empty_window():
    session = FakeSession([FakeResponse(404, None)])
    assert client.fetch_series(433, date(2024, 1, 1), date(2024, 1, 31), session=session) == []


def test_fetch_series_raises_on_server_error():
    session = FakeSession([FakeResponse(500, None)])
    with pytest.raises(RuntimeError):
        client.fetch_series(433, date(2024, 1, 1), date(2024, 1, 31), session=session)
