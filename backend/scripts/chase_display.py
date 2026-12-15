# Formats a chase as a readable table and prints the final score in the terminal.

# Print the chase table and final score in the terminal.

def print_chase(chasing_team: str, target_runs: int, rows: list[dict]) -> None:
    print(f"{chasing_team} chasing {target_runs}")
    print(
        f'{"Delivery record":>15}  {"Runs added":>10}  {"Score":>7}  '
        f'{"Legal balls":>11}  {"Runs needed":>13}  {"Balls left":>11}  '
        f'{"Wickets in hand":>17}'
    )

    for row in rows:
        delivery_record = f'{row["Over"]}.{row["Delivery"]}'
        print(
            f'{delivery_record:>15}  {row["Runs added"]:>10}  {row["Score"]:>7}  '
            f'{row["Legal balls"]:>11}  {row["Runs Needed"]:>13}  '
            f'{row["Balls Left"]:>11}  {row["Wickets in hand"]:>17}'
        )
    final_row = rows[-1]
    completed_overs, balls_in_current_over = divmod(final_row["Legal balls"], 6)
    print(f'Final score: {final_row["Score"]} in {completed_overs}.{balls_in_current_over} overs')
