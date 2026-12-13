"""Synthetic headers only. No Windows log access in automated tests."""
import json
import unittest

from device_window import BOOT,CLEAR,MARK,END,summarize,ticks

WHEA=("Microsoft-Windows-WHEA-Logger",17)
GPU=("nvlddmkm",153)
OTHER=("test", 10)
STOPS={"A":ticks("2026-12-07T11:01:09.7348221+09:00"),"B":ticks("2026-12-07T15:59:43.0441686+09:00")}


def document(during_b=None, machine="test.example", remove=False, gaps=False):
    records=[("2026-12-06T05:10:00Z",OTHER)]
    if not remove:
        records.append(("2026-12-07T01:49:55.9620396Z",WHEA))
    records.extend(during_b or [])
    records.append(("2026-12-07T10:10:00Z",OTHER))
    body="<Events>"
    for i,(stamp,(provider,identifier)) in enumerate(records,1):
        identity=i+5 if gaps and i>1 else i
        body+=(f'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System>'
               f'<Provider Name="{provider}"/><EventID>{identifier}</EventID><EventRecordID>{identity}</EventRecordID>'
               f'<TimeCreated SystemTime="{stamp}"/><Channel>System</Channel><Computer>{machine}</Computer>'
               '</System><EventData><Data>redact-me</Data></EventData></Event>')
    return (body+"</Events>").encode("utf-16")


class TestWindowsRecount(unittest.TestCase):
    def test_seventh_decimal_and_zone(self):
        self.assertEqual(ticks(MARK)-ticks("2026-12-07T01:49:55.9620395Z"),1)
        with self.assertRaises(ValueError):
            ticks("2026-12-07T10:49:55")

    def test_relevant_event_in_second_run_is_not_cleared_by_old_snapshot(self):
        r=summarize(document([(END["B"],GPU)]),"test",STOPS)
        a,b=r["runs"]["A"],r["runs"]["B"]
        self.assertEqual((a["strict24h"]["count"],a["afterBootMarker"]["count"]),(1,0))
        self.assertEqual((b["strict24h"]["count"],b["afterBootMarker"]["nvlddmkm153"]),(2,1))
        self.assertEqual(r["status"],"RETROSPECTIVE_REVIEW_REQUIRED")
        self.assertNotIn("test.example",json.dumps(r))
        self.assertNotIn("redact-me",json.dumps(r))

    def test_event_after_completion_and_other_provider_are_excluded(self):
        r=summarize(document([("2026-12-07T09:20:00Z",("different",153)),
                              ("2026-12-07T09:46:06.8191436Z",GPU)]),"test",STOPS)
        self.assertEqual(r["runs"]["B"]["afterBootMarker"]["count"],0)

    def test_wrong_device_missing_marker_or_missing_records(self):
        for args in ({"machine":"other"},{"remove":True},{"gaps":True}):
            with self.assertRaises(ValueError):
                summarize(document(**args),"test",STOPS)

    def test_insufficient_tail(self):
        raw=document().decode("utf-16").replace("T10:10:00Z","T09:10:00Z").encode("utf-8")
        with self.assertRaisesRegex(ValueError,"bracket"):
            summarize(raw,"test",STOPS)

    def test_restarts_and_log_clearance(self):
        for k in (BOOT,CLEAR):
            with self.assertRaises(ValueError):
                summarize(document([("2026-12-07T08:00:00Z",k)]),"test",STOPS)

    def test_reconcile_both_archived_snapshots(self):
        with self.assertRaisesRegex(ValueError,"contradicts"):
            summarize(document([("2026-12-07T05:30:00Z",GPU)]),"test",STOPS)

    def test_coarse_endpoint_cannot_hide_event(self):
        with self.assertRaisesRegex(ValueError,"unresolved"):
            summarize(document([("2026-12-07T06:59:24.0100000Z",WHEA)]),"test",STOPS)
