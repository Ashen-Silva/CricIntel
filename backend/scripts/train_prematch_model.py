"""Train and evaluate a date-safe pre-match IPL winner model."""

import argparse
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


INITIAL_ELO = 1500.0
ELO_K_FACTOR = 20.0
ELO_SCALE = 400.0
VENUE_PRIOR_MATCHES = 10.0
FEATURE_NAMES = (
    "elo_difference",
    "venue_win_rate_difference",
    "venue_experience_difference",
    "venue_experience_share_difference",
)
MODEL_VERSION = "prematch-elo-venue-v1"
TEAM_ALIASES = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiant": "Rising Pune Supergiants",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
}


def canonical_team_name(team: str) -> str:
    return TEAM_ALIASES.get(team, team)


class PrematchDataError(Exception):
    """Raised when source match data cannot support a reproducible evaluation."""


def load_matches(matches_path: Path, archive_path: Path) -> list[dict]:
    try:
        with matches_path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {
                "match_id",
                "match_date",
                "team_1",
                "team_2",
                "recorded_winner",
            }
            missing = required.difference(reader.fieldnames or [])
            if missing:
                raise PrematchDataError(
                    "Matches CSV is missing columns: "
                    + ", ".join(sorted(missing))
                )
            match_rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as error:
        raise PrematchDataError(
            f"Unable to read match data: {matches_path.name}."
        ) from error

    match_ids = [row["match_id"] for row in match_rows]
    if not all(match_ids) or len(match_ids) != len(set(match_ids)):
        raise PrematchDataError("Matches CSV has an empty or duplicate match_id.")

    matches = []
    try:
        with ZipFile(archive_path) as archive:
            archive_names = set(archive.namelist())
            for row in match_rows:
                match_id = row["match_id"]
                if not row["recorded_winner"]:
                    continue
                if row["recorded_winner"] not in {row["team_1"], row["team_2"]}:
                    raise PrematchDataError(
                        f"Match {match_id} has a winner outside its listed teams."
                    )
                if f"{match_id}.json" not in archive_names:
                    raise PrematchDataError(
                        f"Match {match_id} is missing from the source archive."
                    )
                try:
                    match_date = date.fromisoformat(row["match_date"])
                    source = json.loads(archive.read(f"{match_id}.json"))
                    info = source["info"]
                    source_teams = info["teams"]
                    source_date = date.fromisoformat(str(info["dates"][0]))
                    venue = str(info.get("venue") or "Unknown venue")
                except (KeyError, IndexError, TypeError, ValueError) as error:
                    raise PrematchDataError(
                        f"Match {match_id} has invalid source metadata."
                    ) from error
                if (
                    match_date != source_date
                    or set(source_teams) != {row["team_1"], row["team_2"]}
                ):
                    raise PrematchDataError(
                        f"Match {match_id} does not match the processed match record."
                    )
                matches.append(
                    {
                        "match_id": match_id,
                        "match_date": match_date.isoformat(),
                        "team_1": row["team_1"],
                        "team_2": row["team_2"],
                        "winner": row["recorded_winner"],
                        "venue": venue,
                        "outcome": int(row["recorded_winner"] == row["team_1"]),
                    }
                )
    except (OSError, BadZipFile) as error:
        raise PrematchDataError(
            f"Unable to read source archive: {archive_path.name}."
        ) from error

    if len(matches) < 3:
        raise PrematchDataError(
            "At least three matches with known winners are required."
        )
    return sorted(matches, key=lambda match: (match["match_date"], match["match_id"]))


def chronological_splits(matches: list[dict]) -> dict[str, str]:
    date_counts: dict[str, int] = {}
    for match in matches:
        match_date = match["match_date"]
        date_counts[match_date] = date_counts.get(match_date, 0) + 1
    counts = sorted(date_counts.items())
    total = len(matches)
    train_count, train_cutoff = _closest_date_cut(
        counts, total * 0.70, 1, total - 2
    )
    _, validation_cutoff = _closest_date_cut(
        counts, total * 0.85, train_count + 1, total - 1
    )
    return {
        match["match_id"]: (
            "train"
            if match["match_date"] <= train_cutoff
            else "validation"
            if match["match_date"] <= validation_cutoff
            else "test"
        )
        for match in matches
    }


def _closest_date_cut(
    date_counts: list[tuple[str, int]],
    target_count: float,
    minimum: int,
    maximum: int,
) -> tuple[int, str]:
    cumulative = 0
    candidates = []
    for match_date, count in date_counts:
        cumulative += count
        if minimum <= cumulative <= maximum:
            candidates.append((cumulative, match_date))
    if not candidates:
        raise PrematchDataError("Unable to create non-empty chronological splits.")
    return min(
        candidates,
        key=lambda candidate: (
            abs(candidate[0] - target_count),
            candidate[0],
        ),
    )


def build_prematch_features(
    matches: list[dict],
    k_factor: float = ELO_K_FACTOR,
    venue_prior_matches: float = VENUE_PRIOR_MATCHES,
) -> dict[str, dict[str, float | int]]:
    if k_factor <= 0 or venue_prior_matches <= 0:
        raise ValueError("Elo K factor and venue prior strength must be positive.")
    ratings: dict[str, float] = {}
    team_match_counts: dict[str, int] = {}
    venue_records: dict[tuple[str, str], list[int]] = {}
    features: dict[str, dict[str, float | int]] = {}

    sorted_matches = sorted(
        matches, key=lambda match: (match["match_date"], match["match_id"])
    )
    index = 0
    while index < len(sorted_matches):
        current_date = sorted_matches[index]["match_date"]
        end = index
        while (
            end < len(sorted_matches)
            and sorted_matches[end]["match_date"] == current_date
        ):
            end += 1

        day_matches = sorted_matches[index:end]
        rating_deltas: dict[str, float] = {}
        venue_updates: list[tuple[str, str, int]] = []
        for match in day_matches:
            team_1 = canonical_team_name(match["team_1"])
            team_2 = canonical_team_name(match["team_2"])
            venue = match["venue"]
            rating_1 = ratings.get(team_1, INITIAL_ELO)
            rating_2 = ratings.get(team_2, INITIAL_ELO)
            elo_difference = rating_1 - rating_2
            elo_probability = 1 / (
                1 + 10 ** ((rating_2 - rating_1) / ELO_SCALE)
            )
            venue_1_wins, venue_1_matches = venue_records.get(
                (venue, team_1), [0, 0]
            )
            venue_2_wins, venue_2_matches = venue_records.get(
                (venue, team_2), [0, 0]
            )
            venue_rate_1 = (
                venue_1_wins + venue_prior_matches * 0.5
            ) / (venue_1_matches + venue_prior_matches)
            venue_rate_2 = (
                venue_2_wins + venue_prior_matches * 0.5
            ) / (venue_2_matches + venue_prior_matches)
            team_1_prior_matches = team_match_counts.get(team_1, 0)
            team_2_prior_matches = team_match_counts.get(team_2, 0)
            features[match["match_id"]] = {
                "elo_difference": elo_difference,
                "elo_probability": elo_probability,
                "venue_win_rate_difference": venue_rate_1 - venue_rate_2,
                "venue_experience_difference": (
                    math.log1p(venue_1_matches) - math.log1p(venue_2_matches)
                ),
                "venue_experience_share_difference": (
                    (venue_1_matches / team_1_prior_matches)
                    if team_1_prior_matches
                    else 0.0
                )
                - (
                    (venue_2_matches / team_2_prior_matches)
                    if team_2_prior_matches
                    else 0.0
                ),
                "team_1_prior_matches": team_1_prior_matches,
                "team_2_prior_matches": team_2_prior_matches,
                "team_1_venue_prior_matches": venue_1_matches,
                "team_2_venue_prior_matches": venue_2_matches,
            }
            actual = float(match["outcome"])
            rating_change = k_factor * (actual - elo_probability)
            rating_deltas[team_1] = rating_deltas.get(team_1, 0.0) + rating_change
            rating_deltas[team_2] = rating_deltas.get(team_2, 0.0) - rating_change
            venue_updates.append((venue, team_1, int(actual)))
            venue_updates.append((venue, team_2, int(not actual)))

        for team, delta in rating_deltas.items():
            ratings[team] = ratings.get(team, INITIAL_ELO) + delta
            team_match_counts[team] = team_match_counts.get(team, 0) + sum(
                team
                in {
                    canonical_team_name(match["team_1"]),
                    canonical_team_name(match["team_2"]),
                }
                for match in day_matches
            )
        for venue, team, won in venue_updates:
            record = venue_records.setdefault((venue, team), [0, 0])
            record[0] += won
            record[1] += 1
        index = end

    return features


def metric_values(outcomes: list[int], probabilities: list[float]) -> dict:
    if not outcomes or len(outcomes) != len(probabilities):
        raise ValueError("Metrics require paired outcome and probability values.")
    bounded = [min(1.0 - 1e-15, max(1e-15, value)) for value in probabilities]
    return {
        "matches": len(outcomes),
        "brier_score": brier_score_loss(outcomes, probabilities),
        "log_loss": log_loss(outcomes, bounded, labels=[0, 1]),
        "accuracy": accuracy_score(outcomes, [int(value >= 0.5) for value in probabilities]),
    }


def calibration_report(
    outcomes: list[int],
    probabilities: list[float],
    bin_count: int = 5,
) -> list[dict]:
    buckets: list[list[tuple[int, float]]] = [
        [] for _ in range(bin_count)
    ]
    for outcome, probability in zip(outcomes, probabilities):
        bucket_index = min(bin_count - 1, int(probability * bin_count))
        buckets[bucket_index].append((outcome, probability))
    return [
        {
            "probability_bin": (
                f"{index / bin_count:.1f}-{(index + 1) / bin_count:.1f}"
            ),
            "matches": len(rows),
            "mean_predicted_probability": sum(
                probability for _, probability in rows
            ) / len(rows),
            "observed_team_1_win_rate": sum(
                outcome for outcome, _ in rows
            ) / len(rows),
        }
        for index, rows in enumerate(buckets)
        if rows
    ]


def evaluate_split(
    matches: list[dict],
    split_name: str,
    assignments: dict[str, str],
    features: dict[str, dict[str, float | int]],
    model,
) -> dict:
    rows = [match for match in matches if assignments[match["match_id"]] == split_name]
    if not rows:
        raise PrematchDataError(f"No {split_name} matches are available.")
    outcomes = [match["outcome"] for match in rows]
    model_probabilities = [
        float(probability)
        for probability in model.predict_proba(
            [_feature_vector(features[match["match_id"]]) for match in rows]
        )[:, 1]
    ]
    elo_probabilities = [
        float(features[match["match_id"]]["elo_probability"]) for match in rows
    ]
    baseline_probabilities = [0.5] * len(rows)
    result = {
        "matches": len(rows),
        "date_range": [rows[0]["match_date"], rows[-1]["match_date"]],
        "team_1_wins": sum(outcomes),
        "team_2_wins": len(outcomes) - sum(outcomes),
        "metrics": {
            "coin_flip_baseline": metric_values(outcomes, baseline_probabilities),
            "elo_expected_probability": metric_values(outcomes, elo_probabilities),
            "elo_venue_logistic": metric_values(outcomes, model_probabilities),
        },
        "calibration": {
            "coin_flip_baseline": calibration_report(outcomes, baseline_probabilities),
            "elo_expected_probability": calibration_report(outcomes, elo_probabilities),
            "elo_venue_logistic": calibration_report(outcomes, model_probabilities),
        },
        "venue_history_support": {
            "team_1_has_5_prior_matches_at_venue": sum(
                features[match["match_id"]]["team_1_venue_prior_matches"] >= 5
                for match in rows
            ),
            "team_2_has_5_prior_matches_at_venue": sum(
                features[match["match_id"]]["team_2_venue_prior_matches"] >= 5
                for match in rows
            ),
            "both_teams_have_5_prior_matches_at_venue": sum(
                features[match["match_id"]]["team_1_venue_prior_matches"] >= 5
                and features[match["match_id"]]["team_2_venue_prior_matches"] >= 5
                for match in rows
            ),
        },
    }
    return result


def _feature_vector(features: dict[str, float | int]) -> list[float]:
    return [float(features[name]) for name in FEATURE_NAMES]


def train_and_evaluate(
    matches: list[dict],
    model_path: Path,
    report_path: Path,
    archive_path: Path,
) -> dict:
    assignments = chronological_splits(matches)
    features = build_prematch_features(matches)
    training = [
        match for match in matches if assignments[match["match_id"]] == "train"
    ]
    training_outcomes = [match["outcome"] for match in training]
    if len(set(training_outcomes)) != 2:
        raise PrematchDataError(
            "Training split must contain wins for both listed-team positions."
        )

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(alpha=1.0, max_iter=1000, random_state=42),
    )
    model.fit(
        [_feature_vector(features[match["match_id"]]) for match in training],
        training_outcomes,
    )

    split_summary = {}
    for split_name in ("train", "validation", "test"):
        split_matches = [
            match
            for match in matches
            if assignments[match["match_id"]] == split_name
        ]
        split_summary[split_name] = {
            "matches": len(split_matches),
            "date_range": [
                split_matches[0]["match_date"],
                split_matches[-1]["match_date"],
            ],
        }
    evaluations = {
        split_name: evaluate_split(
            matches, split_name, assignments, features, model
        )
        for split_name in ("validation", "test")
    }
    test_metrics = evaluations["test"]["metrics"]
    beats_baseline = (
        test_metrics["elo_venue_logistic"]["brier_score"]
        < test_metrics["coin_flip_baseline"]["brier_score"]
        and test_metrics["elo_venue_logistic"]["log_loss"]
        < test_metrics["coin_flip_baseline"]["log_loss"]
    )
    report = {
        "model_version": MODEL_VERSION,
        "source": {
            "archive": archive_path.name,
            "archive_sha256": _sha256(archive_path),
            "match_count": len(matches),
            "winner_definition": (
                "Recorded source winner, including the recorded match winner "
                "when a tie-breaker decided the match."
            ),
        },
        "features": {
            "model_inputs": list(FEATURE_NAMES),
            "elo": {
                "initial_rating": INITIAL_ELO,
                "k_factor": ELO_K_FACTOR,
                "expected_score_scale": ELO_SCALE,
            },
            "venue_prior_matches": VENUE_PRIOR_MATCHES,
            "team_identity_aliases": TEAM_ALIASES,
            "venue_definition": (
                "Cricsheet venue string; missing values use 'Unknown venue'."
            ),
            "availability": (
                "Each rating and venue statistic uses only completed matches "
                "from dates before the predicted match. All matches on a date "
                "share the same pre-date snapshot."
            ),
        },
        "training": {
            "split": "train",
            "matches": len(training),
            "features_fit": "StandardScaler fit on training matches only.",
            "classifier": "LogisticRegression(alpha=1.0, max_iter=1000, random_state=42)",
        },
        "splits": split_summary,
        "evaluation": evaluations,
        "serving_recommendation": {
            "serve": beats_baseline,
            "rule": (
                "The model must improve both test Brier score and test log loss "
                "over the 50% baseline."
            ),
            "reason": (
                "The model clears the measured baseline on both test metrics."
                if beats_baseline
                else "The model does not improve both held-out metrics over the 50% baseline."
            ),
        },
        "limitations": [
            "Only the documented franchise rename aliases are merged; other franchise or venue name changes remain distinct.",
            "No toss, lineup, player availability, or explicit home-team feature is used.",
            "Venue history is sparse; both teams had five prior matches at the venue in only a subset of the test matches.",
            "The backtest updates Elo and venue history from results known before each match date, including prior validation/test dates.",
        ],
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Train and evaluate a date-safe pre-match IPL winner model."
    )
    parser.add_argument(
        "--matches-path",
        type=Path,
        default=project_root / "data" / "processed" / "matches.csv",
    )
    parser.add_argument(
        "--archive-path",
        type=Path,
        default=project_root / "data" / "raw" / "ipl_male_json.zip",
    )
    parser.add_argument(
        "--model-path",
        type=Path,
        default=project_root / "models" / "prematch_win_probability.joblib",
    )
    parser.add_argument(
        "--report-path",
        type=Path,
        default=project_root / "models" / "prematch_model_comparison.json",
    )
    args = parser.parse_args()
    for path, description in (
        (args.matches_path, "Matches CSV"),
        (args.archive_path, "Cricsheet archive"),
    ):
        if not path.is_file():
            parser.error(f"{description} not found: {path}")
    try:
        matches = load_matches(args.matches_path, args.archive_path)
        report = train_and_evaluate(
            matches, args.model_path, args.report_path, args.archive_path
        )
    except (OSError, ValueError, PrematchDataError) as error:
        parser.error(str(error))

    for split_name in ("validation", "test"):
        metrics = report["evaluation"][split_name]["metrics"]
        print(
            f"{split_name}: {report['evaluation'][split_name]['matches']:,} matches; "
            f"Brier 50%={metrics['coin_flip_baseline']['brier_score']:.4f}, "
            f"Elo={metrics['elo_expected_probability']['brier_score']:.4f}, "
            f"Elo+venue model={metrics['elo_venue_logistic']['brier_score']:.4f}"
        )
    print(f"Saved model to {args.model_path}")
    print(f"Saved evaluation to {args.report_path}")


if __name__ == "__main__":
    main()
