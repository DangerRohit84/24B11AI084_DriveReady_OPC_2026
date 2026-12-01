import unittest
from unittest.mock import patch
from uuid import uuid4

from langgraph.types import Command
from team import build


class SupervisorTest(unittest.TestCase):
    def test_only_an_approved_booking_reaches_invoice_storage(self):
        graph = build(None)
        with patch("team.save_invoice", return_value="Invoice issued") as save:
            for message, decision in [
                ("rates", None), ("fuel", None), ("rent, Ravi", None),
                ("owner weekend trips", True), ("owner weekend trips", False),
                ("rent, Ravi, swift, 2026-12-18, 2", False),
                ("rent, Ravi, swift, 2026-12-18, 2", True),
            ]:
                with self.subTest(message=message, decision=decision):
                    number = str(uuid4())
                    config = {"configurable": {"thread_id": number}}
                    result = graph.invoke({"message": message, "number": number}, config)
                    self.assertEqual(bool(result.get("__interrupt__")), decision is not None)
                    if decision is not None:
                        result = graph.invoke(Command(resume=decision), config)
                    self.assertTrue(result["reply"])
                    self.assertEqual(save.call_count, int(result["reply"] == "Invoice issued"))
            save.assert_called_once()
