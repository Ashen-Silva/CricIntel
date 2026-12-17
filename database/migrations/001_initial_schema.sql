-- Initial relational schema for the validated processed CSV tables.

CREATE TABLE matches (
    match_id TEXT PRIMARY KEY,
    match_date DATE NOT NULL,
    season TEXT NOT NULL,
    team_1 TEXT NOT NULL,
    team_2 TEXT NOT NULL,
    recorded_winner TEXT,
    chase_eligible BOOLEAN NOT NULL,
    exclusion_reason TEXT,
    chasing_team_won SMALLINT,
    CONSTRAINT matches_distinct_teams CHECK (team_1 <> team_2),
    CONSTRAINT matches_eligible_winner CHECK (
        NOT chase_eligible
        OR (
            recorded_winner IS NOT NULL
            AND recorded_winner IN (team_1, team_2)
        )
    ),
    CONSTRAINT matches_outcome_label CHECK (
        chasing_team_won IS NULL OR chasing_team_won IN (0, 1)
    ),
    CONSTRAINT matches_eligibility_fields CHECK (
        (
            chase_eligible
            AND exclusion_reason IS NULL
            AND chasing_team_won IS NOT NULL
        )
        OR (
            NOT chase_eligible
            AND exclusion_reason IS NOT NULL
            AND exclusion_reason <> ''
            AND chasing_team_won IS NULL
        )
    )
);

CREATE TABLE innings (
    match_id TEXT NOT NULL,
    innings_number SMALLINT NOT NULL CHECK (innings_number > 0),
    batting_team TEXT NOT NULL,
    scheduled_overs SMALLINT CHECK (scheduled_overs > 0),
    target_runs INTEGER CHECK (target_runs > 0),
    is_super_over BOOLEAN NOT NULL,
    PRIMARY KEY (match_id, innings_number),
    FOREIGN KEY (match_id)
        REFERENCES matches (match_id)
        ON DELETE CASCADE
);

CREATE TABLE deliveries (
    match_id TEXT NOT NULL,
    innings_number SMALLINT NOT NULL,
    delivery_index INTEGER NOT NULL CHECK (delivery_index > 0),
    over_index SMALLINT NOT NULL CHECK (over_index >= 0),
    delivery_in_over SMALLINT NOT NULL CHECK (delivery_in_over > 0),
    team_runs_added SMALLINT NOT NULL CHECK (team_runs_added >= 0),
    extra_types TEXT NOT NULL,
    dismissal_types TEXT NOT NULL,
    is_legal_ball BOOLEAN NOT NULL,
    PRIMARY KEY (match_id, innings_number, delivery_index),
    UNIQUE (match_id, innings_number, over_index, delivery_in_over),
    FOREIGN KEY (match_id, innings_number)
        REFERENCES innings (match_id, innings_number)
        ON DELETE CASCADE
);

CREATE TABLE chase_states (
    match_id TEXT NOT NULL,
    innings_number SMALLINT NOT NULL CHECK (innings_number = 2),
    delivery_index INTEGER NOT NULL CHECK (delivery_index > 0),
    total_runs INTEGER NOT NULL CHECK (total_runs >= 0),
    wickets_lost SMALLINT NOT NULL CHECK (wickets_lost BETWEEN 0 AND 10),
    legal_balls_used SMALLINT NOT NULL CHECK (legal_balls_used >= 0),
    runs_needed INTEGER NOT NULL CHECK (runs_needed >= 0),
    balls_left SMALLINT NOT NULL CHECK (balls_left >= 0),
    wickets_in_hand SMALLINT NOT NULL CHECK (wickets_in_hand BETWEEN 0 AND 10),
    chase_status TEXT NOT NULL CHECK (
        chase_status IN (
            'In progress',
            'Target reached',
            'All out',
            'Balls exhausted'
        )
    ),
    PRIMARY KEY (match_id, innings_number, delivery_index),
    CONSTRAINT chase_states_wicket_total CHECK (
        wickets_lost + wickets_in_hand = 10
    ),
    FOREIGN KEY (match_id, innings_number, delivery_index)
        REFERENCES deliveries (match_id, innings_number, delivery_index)
        ON DELETE CASCADE
);

CREATE INDEX matches_match_date_idx ON matches (match_date);
