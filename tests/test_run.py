import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agents import memory_key
from arena import Run
from factchecking import BANK, HELD_OUT, review
from game import Player, Triple
from memory import Store
from providers import JEV_MODEL, JEV_URL, Budget, ProviderError, chat, jev_choice


class RunTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Store(Path(self.temp) / "game.sqlite")

    def test_jev_choice_contract(self):
        body = {
            "answers": {
                "selection": {
                    "type": "choice",
                    "choice": "1",
                    "confidence": 0.6,
                    "probabilities": {"0": 0.2, "1": 0.8},
                }
            },
            "model": "typesafe/test",
            "usage": {"input_tokens": 10, "output_tokens": 2},
        }
        with (
            patch("providers.credential", return_value="synthetic"),
            patch("providers.build_opener") as opener,
        ):
            request = opener.return_value.open
            request.return_value = io.BytesIO(json.dumps(body).encode())
            reasons = {"fact": "A known fact", "detail": "A numeric detail"}
            body["answers"]["reason_0"] = {"type": "choice", "choice": "detail"}
            body["answers"]["reason_1"] = {"type": "choice", "choice": "fact"}
            request.return_value = io.BytesIO(json.dumps(body).encode())
            answer, metadata = jev_choice(
                {},
                "Pick",
                {"0": "first", "1": "second"},
                Budget(1),
                reason_question="Why candidate {option}?",
                reasons=reasons,
            )
            self.assertEqual(answer["choice"], "1")
            self.assertEqual(answer["reason"], "A known fact")
            self.assertEqual(metadata["tokens"], 12)
            sent = request.call_args.args[0]
            self.assertEqual(sent.full_url, JEV_URL)
            self.assertEqual(json.loads(sent.data)["model"], JEV_MODEL)
            self.assertEqual(
                json.loads(sent.data)["questions"]["reason_1"]["instructions"],
                "Why candidate 1?",
            )
            body["answers"]["selection"]["choice"] = "9"
            request.return_value = io.BytesIO(json.dumps(body).encode())
            with self.assertRaises(ProviderError):
                jev_choice({}, "Pick", {"0": "first", "1": "second"}, Budget(1))

    def test_mixed_round(self):
        run = Run(
            [Player("Human"), Player("Mock", provider="mock")], self.store, rounds=1
        )
        run.cast_human(("one", "two", "three"), 0)
        run.cast_ai("Mock")
        self.assertEqual(run.complete()["review"], "human")
        self.assertTrue(run.finished)
        self.assertEqual(sum(r["points"] for r in run.game.scoreboard()), 1)

    def test_arena_resume_and_reset(self):
        players = [
            Player("A", provider="mock", engine="structured"),
            Player("B", provider="mock", engine="structured"),
        ]
        run = Run(players, self.store, rounds=3, calls=0)
        for _ in range(3):
            run.step()
        key = memory_key(players[0])
        self.assertTrue(self.store.recall(key, "strategy"))
        self.store.reset(key, "strategy")
        resumed = Run.restore(run.game.id, self.store.load()[run.game.id], self.store)
        self.assertEqual(self.store.recall(key, "strategy"), [])
        self.assertTrue(self.store.recall(key, "fact"))
        for _ in range(10):
            resumed.step()
        self.assertEqual(len(resumed.game.history), 3)
        self.assertEqual(resumed.budget.calls, 0)
        self.assertTrue(all(r["review"] == "verified" for r in resumed.game.history))
        self.assertEqual(
            resumed.report(),
            Run.restore(
                run.game.id, self.store.load()[run.game.id], self.store
            ).report(),
        )

    def test_new_topics_rotate_and_controlled_packs_stay_separate(self):
        topics = {"Japan", "Mariefreds historia", "Romarriket", "Roblox"}
        players = [Player("A", provider="mock"), Player("B", provider="mock")]
        for controlled, rounds, bank in ((False, 8, BANK), (True, 4, HELD_OUT)):
            run = Run(
                players, self.store, rounds=rounds, calls=0, controlled=controlled
            )
            for _ in range(rounds * 3):
                run.step()
            results = run.game.history
            self.assertTrue(run.finished)
            self.assertTrue(all(result["review"] == "verified" for result in results))
            self.assertEqual(
                {result["fact_id"] for result in results}, {e.id for e in bank}
            )
            for start in range(0, rounds, 4):
                self.assertEqual(
                    {result["topic"] for result in results[start : start + 4]}, topics
                )

    def test_invalid_facts_and_arena_call_limit(self):
        triple = BANK[0].triple
        self.assertIsNone(review(Triple(triple.statements, (triple.answer + 1) % 3)))
        run = Run(
            [
                Player("Mock", "teller", "mock"),
                Player("Live", "guesser", "openai", "test", "direct"),
            ],
            self.store,
            rounds=1,
            calls=0,
        )
        run.step()
        with patch("providers.credential", return_value="synthetic"):
            with self.assertRaisesRegex(ProviderError, "Gränsen"):
                run.step()
        self.assertEqual(run.game.history, [])
        self.assertEqual(run.game.pending(), ["Live"])

    def test_invalid_proposals_are_excluded(self):
        run = Run(
            [Player("A", provider="mock"), Player("B", provider="mock")],
            self.store,
            rounds=1,
        )
        with patch("arena.propose", return_value=(Triple(("a", "b", "c"), 0), {})):
            run.step()
        self.assertTrue(run.finished)
        self.assertEqual(run.report()[0]["review"], "invalid")
        self.assertTrue(all(row["points"] == 0 for row in run.game.scoreboard(True)))

    def test_provider_errors_and_private_payload(self):
        with patch("providers.credential", return_value=""):
            with self.assertRaisesRegex(ProviderError, "saknas"):
                chat("openai", "test", "test", {}, Budget(1))
        run = Run(
            [
                Player("Mock", "teller", "mock"),
                Player("Live", "guesser", "openrouter", "test", "direct"),
            ],
            self.store,
            rounds=1,
            calls=2,
        )
        run.prepare()
        fake = patch("providers.credential", return_value="synthetic")
        with fake, patch("providers.build_opener") as opener:
            response = opener.return_value.open
            response.return_value = io.BytesIO(b"malformed")
            with self.assertRaisesRegex(ProviderError, "JSON"):
                run.cast_ai("Live")
            response.return_value = io.BytesIO(
                json.dumps(
                    {"choices": [{"message": {"content": '{"choice":0}'}}]}
                ).encode()
            )
            run.cast_ai("Live")
            payload = json.loads(response.call_args.args[0].data)
            data = json.loads(payload["messages"][1]["content"])
            self.assertEqual(
                set(data), {"teller", "statements", "players", "revealed_history"}
            )
            self.assertNotIn("tools", payload)
            self.assertEqual(run.complete()["votes"], {"Live": 0})


class InterfaceTests(unittest.TestCase):
    def test_mixed_and_arena_views(self):
        from streamlit.testing.v1 import AppTest

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"FORSOKLURAAI_DB": str(Path(tmp) / "game.sqlite")}),
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py")
            ).run()

            def click(label):
                next(b for b in app.button if b.label == label).click().run()
                self.assertFalse(app.exception)

            app.selectbox(key="preset-Individuellt-0").set_value("offline").run()
            click("Starta spelet")
            for field, value in zip(app.text_input, ["Ett", "Två", "Tre"]):
                field.set_value(value)
            app.radio[0].set_value(2)
            click("Lås påståendena")
            click("Jag är redo")
            click("Låt AI rösta")
            self.assertTrue(
                any("Berättaren markerade" in m.value for m in app.markdown)
            )
            click("Till spelmenyn")
            app.radio[0].set_value("AI Arena").run()
            app.selectbox(key="preset-AI Arena-0").set_value("offline")
            app.selectbox(key="preset-AI Arena-1").set_value("offline").run()
            click("Starta spelet")
            run = app.session_state.run
            for _ in range(12):
                run.step()
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(run.finished)
            self.assertEqual(len(run.report()), 3)

    def test_live_presets_need_no_configuration_input(self):
        from streamlit.testing.v1 import AppTest

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"FORSOKLURAAI_DB": str(Path(tmp) / "game.sqlite")}),
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py")
            ).run()
            picker = "preset-Individuellt-0"
            self.assertEqual(app.selectbox(key=picker).value, "openai")
            self.assertFalse(
                any(widget.label == "Exakt modell-ID" for widget in app.text_input)
            )
            for preset, name, model, engine in (
                ("openai", "OpenAI", "gpt-4.1-mini", "direct"),
                ("jev", "JEV", JEV_MODEL, "jev"),
            ):
                app.selectbox(key=picker).set_value(preset).run()
                next(b for b in app.button if b.label == "Starta spelet").click().run()
                self.assertFalse(app.exception)
                player = app.session_state.run.game.players[name]
                self.assertEqual((player.model, player.engine), (model, engine))
                next(
                    b for b in app.sidebar.button if b.label == "Till spelmenyn"
                ).click().run()
