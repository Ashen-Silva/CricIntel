import unittest

from backend.api.simulator_service import (
    ChaseSimulator,
    ChaseSimulatorError,
    DeliveryTransition,
    SimulationState,
)


class ChaseSimulatorTests(unittest.TestCase):
    def setUp(self):
        transitions = []
        for _ in range(50):
            transitions.extend(
                [
                    DeliveryTransition(
                        runs_needed=2,
                        balls_left=1,
                        wickets_in_hand=1,
                        runs_added=2,
                        wickets_lost=0,
                        legal_balls_used=1,
                        required_run_rate=12.0,
                    ),
                    DeliveryTransition(
                        runs_needed=2,
                        balls_left=1,
                        wickets_in_hand=1,
                        runs_added=0,
                        wickets_lost=1,
                        legal_balls_used=1,
                        required_run_rate=12.0,
                    ),
                ]
            )
        self.simulator = ChaseSimulator(transitions, training_matches=50)

    def test_seed_reproduces_outcome_distribution_and_convergence(self):
        state = SimulationState(runs_needed=2, balls_left=1, wickets_in_hand=1)

        first = self.simulator.simulate(state, [100, 500], seed=17)
        second = self.simulator.simulate(state, [100, 500], seed=17)

        self.assertEqual(first, second)
        self.assertEqual(
            [checkpoint["simulations"] for checkpoint in first["checkpoints"]],
            [100, 500],
        )
        self.assertIsNone(first["checkpoints"][0]["change_from_previous"])
        self.assertIsNotNone(first["checkpoints"][1]["change_from_previous"])
        final = first["checkpoints"][-1]
        self.assertEqual(final["chasing_team_wins"] + final["defending_team_wins"], 500)
        self.assertEqual(
            sum(final["outcome_distribution"].values()),
            500,
        )
        self.assertEqual(first["initial_transition_support"], 100)

    def test_missing_transition_support_is_an_explicit_error(self):
        simulator = ChaseSimulator([], training_matches=0)

        with self.assertRaisesRegex(
            ChaseSimulatorError, "No historical delivery transitions"
        ):
            simulator.simulate(
                SimulationState(runs_needed=50, balls_left=36, wickets_in_hand=5),
                [100],
                seed=1,
            )


if __name__ == "__main__":
    unittest.main()
