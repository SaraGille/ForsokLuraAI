import unittest

from game import Game, Player, Triple


class GameTests(unittest.TestCase):
    def test_validation(self):
        for statements, answer in [
            (("a", "b"), 0),
            (("a", "A", "b"), 0),
            (("a", "b", "c"), True),
            (("a", "b", "c"), 3),
        ]:
            with self.assertRaises(ValueError):
                Triple(statements, answer)
        with self.assertRaises(ValueError):
            Game([Player("a", role="teller"), Player("b", role="teller")])

    def test_private_voting_and_scoring(self):
        game = Game(
            [
                Player("a", role="teller"),
                Player("b", role="guesser"),
                Player("c", role="guesser"),
            ]
        )
        game.lock(Triple(("a", "b", "c"), 1), "human")
        for voter, choice in [("a", 1), ("b", 3)]:
            with self.assertRaises(ValueError):
                game.vote(voter, choice)
        game.vote("b", 1)
        self.assertEqual(set(game.public()), {"teller", "statements"})
        with self.assertRaises(ValueError):
            game.vote("b", 0)
        with self.assertRaises(ValueError):
            game.reveal()
        game.vote("c", 2)
        result = game.reveal()
        self.assertEqual(game.reveal(), result)
        self.assertEqual(
            [(r["points"], r["detection"], r["deception"]) for r in game.scoreboard()],
            [(1, 0, 1), (1, 1, 0), (0, 0, 0)],
        )


if __name__ == "__main__":
    unittest.main()
