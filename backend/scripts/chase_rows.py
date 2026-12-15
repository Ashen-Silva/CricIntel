# Reconstructs chase progress after every delivery, including runs, wickets, legal balls, runs needed, balls left, and chase completion status.

# Calculate the running score and chase state after each delivery.

BOWLER_WICKET_KINDS = {
    "bowled",
    "caught",
    "caught and bowled",
    "lbw",
    "stumped",
    "hit wicket",
}

def build_chase_rows(chase: dict) -> list[dict]:
    target_runs = chase["target"]["runs"]
    scheduled_balls = chase["target"]["overs"] * 6
    total_runs = 0
    legal_balls = 0
    wickets_lost = 0

    rows = []
    for over in chase["overs"]:
        over_number = over["over"]
        for number, delivery in enumerate(over["deliveries"], start=1):
            runs_added = delivery["runs"]["total"]
            total_runs += runs_added
            wicket_kinds = [
                wicket["kind"] for wicket in delivery.get("wickets", [])
            ]
            wickets_lost += sum(kind != "retired hurt" for kind in wicket_kinds)
            bowler_wickets = sum(
                kind in BOWLER_WICKET_KINDS for kind in wicket_kinds
            )

            extras = delivery.get("extras", {})
            if "wides" not in extras and "noballs" not in extras:
                legal_balls += 1

            score = f"{total_runs}/{wickets_lost}"
            runs_needed = max(0, target_runs - total_runs)
            balls_left = scheduled_balls - legal_balls
            wickets_in_hand = 10 - wickets_lost

            if runs_needed == 0:
                chase_status = "Target reached"
            elif wickets_in_hand == 0:
                chase_status = "All out"
            elif balls_left == 0:
                chase_status = "Balls exhausted"
            else:
                chase_status = "In progress"

            rows.append(
                {
                    "Over": over_number,
                    "Delivery": number,
                    "Runs added": runs_added,
                    "Score": score,
                    "Total runs": total_runs,
                    "Wickets lost": wickets_lost,
                    "Extra types": ", ".join(extras),
                    "Wicket types": ", ".join(wicket_kinds),
                    "Bowler wickets on delivery": bowler_wickets,
                    "Delivery index": len(rows) + 1,
                    "Legal balls": legal_balls,
                    "Runs Needed": runs_needed,
                    "Balls Left": balls_left,
                    "Wickets in hand": wickets_in_hand,
                    "Chase status": chase_status,
                }
            )
    return rows
