"""Offline regression checks for the session integrations."""
import sqlite3
import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock, patch

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import advisor
from agent import Needs, match_rows
from dealership import main
from dealer_tools import emi, sync_approved


class ScriptedModel(BaseChatModel):
    @property
    def _llm_type(self):
        return "test"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            response = AIMessage(content=last.content)
        else:
            response = AIMessage(content="", tool_calls=[dict(name="find_vehicles",
                args={"budget_inr": 600000}, id="find1", type="tool_call")])
        return ChatResult(generations=[ChatGeneration(message=response)])


class SessionTests(unittest.TestCase):
    def test_chat_tool_and_isolation(self):
        graph = advisor.build(ScriptedModel())
        first = {"configurable": {"thread_id": "buyer-a"}}
        result = graph.invoke({"messages": [("user", "petrol under six lakh")]}, first)
        self.assertIn("DEMO-01", result["messages"][-1].content)
        self.assertTrue(graph.get_state(first).values["messages"])
        self.assertFalse(graph.get_state({"configurable": {"thread_id": "buyer-b"}}).values)

    def test_legacy_sheet_without_body_type(self):
        row = dict(vehicle_id="X", make="Example", model="Car", asking_price_inr="500000",
                   fuel_type="Petrol", transmission="Manual", location="Vizag", status="AVAILABLE",
                   last_verified_at="2026-11-30T12:00:00Z")
        def matches(rows, **kwargs):
            return match_rows(rows, row.keys(), Needs(budget_inr=600000, **kwargs), date(2026,11,30))
        self.assertEqual(matches([row]), [row])
        self.assertFalse(matches([row], body_type="SUV"))
        self.assertFalse(matches([row, row]))
        self.assertFalse(matches([dict(row, last_verified_at="2026-11-01")]))

    def test_emi(self):
        self.assertIn("10,000.00", emi(150000, 30000, 0, 12))
        self.assertIn("10,623.52", emi(600000, 100000, 10, 60))
        with self.assertRaises(ValueError):
            emi(1000, 1000, 2, 12)

    def test_consent_review_and_sheet_retry(self):
        with TemporaryDirectory() as folder:
            dbfile = str(Path(folder) / "pipeline.db")
            def run(command, responses):
                with patch("sys.argv", ["app.py","--db",dbfile,*command]), patch(
                        "builtins.input", side_effect=responses):
                    main()
            fields = ["Demo buyer","Manual hatchback","600000","hatchback","petrol",
                      "manual","Vizag",""]
            run(["new"], fields + ["no"])
            db = sqlite3.connect(dbfile)
            self.addCleanup(db.close)
            db.row_factory = sqlite3.Row
            self.assertEqual(db.execute("select count(*) from leads").fetchone()[0], 0)
            run(["new"], fields + ["yes","2026-12-01"])
            with self.assertRaises(ValueError):
                sync_approved(db, 1, True)
            run(["review","1"], ["approve"])
            with self.assertRaises(ValueError):
                sync_approved(db, 1, False)
            sheet = Mock()
            sheet.row_values.return_value = ("lead_id created_at_utc customer_name contact budget_max_inr "
                "preferred_vehicle fuel_preference transmission_preference location purchase_timeline "
                "notes consent_confirmed").split()
            sheet.col_values.return_value = ["lead_id"]
            with patch("dealer_tools.worksheet", return_value=sheet):
                sync_approved(db, 1, True)
                sheet.col_values.return_value.append(sheet.append_row.call_args.args[0][0])
                self.assertIn("already", sync_approved(db, 1, True))
                sheet.append_row.assert_called_once()
            db.close()


if __name__ == "__main__":
    unittest.main()
