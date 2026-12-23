
# ============================================================
# SQL QUERY DEFINITIONS
# ============================================================


# ------------------------------------------------------------
# 1. YEARLY STEPS
# ------------------------------------------------------------

TOTAL_STEPS_YEARLY_QUERY = """
    WITH ranked_steps AS (
        SELECT user_id, `day`, steps, calories, distance, details, slot_duration,
            ROW_NUMBER() OVER (PARTITION BY user_id, `day` ORDER BY steps DESC) AS rn
        FROM steps
        WHERE  user_id in ({placeholders}) 
        AND `day` >= '2026-01-01' AND `day` < '2027-01-01'
    ),
    -- Select maximum steps per day
    daily_steps AS (
        SELECT user_id, `day`, steps, calories, distance, details, slot_duration
        FROM ranked_steps
        WHERE rn = 1
    ),
    -- Yearly calculations. It combines all daily records into one yearly summary per user.
    user_summary AS (
        SELECT
            user_id,
            SUM(steps) AS total_steps,
            SUM(calories) AS total_calories,
            SUM(distance) AS total_distance,
            AVG(steps) AS avg_steps,
            SUM(COALESCE(JSON_LENGTH(details), 0)) / (60/NULLIF(AVG(slot_duration), 0)) AS total_entries,
            MAX(steps) AS most_active_day_steps
        FROM daily_steps
        GROUP BY user_id
    ),
    -- Calculate monthly totals. It calculates the sum of daily maximum steps for each month.
    monthly_summary AS (
        SELECT user_id, MONTH(`day`) AS month_number, SUM(steps) AS monthly_steps
        FROM daily_steps
        GROUP BY user_id, MONTH(`day`)
    ),
    -- Find highest monthly steps and corresponding month
    monthly_best AS (
        SELECT user_id,
            MIN( CASE
                    WHEN monthly_steps = max_month_steps
                    THEN month_number
                END
            ) AS max_month_number,
            max_month_steps
        FROM (
            SELECT user_id, month_number, monthly_steps,
                MAX(monthly_steps) OVER ( PARTITION BY user_id) AS max_month_steps
            FROM monthly_summary
        ) m
        GROUP BY user_id, max_month_steps
    ),

    -- Most active date
    daily_best AS (
        SELECT
            ds.user_id,
            MIN(ds.`day`) AS most_active_date,
            us.most_active_day_steps
        FROM daily_steps ds
        JOIN user_summary us ON ds.user_id = us.user_id
    AND ds.steps = us.most_active_day_steps
        GROUP BY ds.user_id, us.most_active_day_steps
    )

    SELECT
        us.user_id,
        us.total_steps,
        us.total_calories,
        us.total_distance,
        us.avg_steps,
        us.total_entries,
        MONTHNAME(STR_TO_DATE(CONCAT('2026-', LPAD(mb.max_month_number, 2, '0'), '-01'),'%Y-%m-%d')) AS max_steps_month,
        mb.max_month_steps,
        DATE_FORMAT(db.most_active_date, '%M %e') AS most_active_date,
        us.most_active_day_steps

    FROM user_summary us
    LEFT JOIN monthly_best mb ON us.user_id = mb.user_id
    LEFT JOIN daily_best db ON us.user_id = db.user_id;
"""


# ------------------------------------------------------------
# 2. MULTISPORT
# ------------------------------------------------------------

MULTISPORT_QUERY = """
WITH workouts AS (
    SELECT
        ms.user_id,
        CONCAT(
   UPPER(LEFT(REPLACE(mst.name, '_', ' '), 1)),
   LOWER(SUBSTRING(REPLACE(mst.name, '_', ' '), 2))
  ) AS activity_type,
        -- mst.name AS activity_type,
        MONTH(ms.`day`) AS workout_month,
        ms.total_duration,
        ms.total_calories
    FROM multi_sport ms
    JOIN multi_sport_type mst
        ON ms.`type` = mst.id
    WHERE ms.`day` >= '2026-01-01'
      AND ms.`day` < '2027-01-01'
      AND ms.user_id in ({placeholders})
),
monthly AS (
    SELECT user_id, workout_month, COUNT(*) AS sessions
    FROM workouts
    GROUP BY user_id, workout_month
),
activities AS (
    SELECT
        user_id,
        activity_type,
        COUNT(*) AS sessions,
        SUM(total_duration) AS duration_sec
    FROM workouts
    GROUP BY user_id, activity_type
)
SELECT
    w.user_id,
    COUNT(*) AS workouts_completed,
    ROUND(SUM(COALESCE(w.total_calories, 0)), 2)
        AS total_activity_calories_2026,
    (
        SELECT MONTHNAME(STR_TO_DATE(m.workout_month, '%m'))
        FROM monthly m
        WHERE m.user_id = w.user_id
        ORDER BY m.sessions DESC, m.workout_month ASC
        LIMIT 1
    ) AS top_workout_month,

    (
        SELECT JSON_ARRAYAGG(
            JSON_OBJECT(
                'activity_type', REPLACE(activity_type, '_', ' '),
                'sessions', sessions,
                'duration', CONCAT(
                    FLOOR(duration_sec / 3600), 'h ',
                    FLOOR(MOD(duration_sec, 3600) / 60), 'm'
                )
            )
        )
        FROM (
            SELECT activity_type, sessions, duration_sec
            FROM activities a
            WHERE a.user_id = w.user_id
            ORDER BY sessions DESC, duration_sec DESC, activity_type ASC
            LIMIT 5
        ) AS top5
    ) AS top_5_activities

FROM workouts w
GROUP BY w.user_id;
"""


# ------------------------------------------------------------
# 3. SLEEP
# ------------------------------------------------------------

SLEEP_QUERY = """
WITH ranked_sleep AS (
    SELECT user_id, `day`, total, score,
 ROW_NUMBER() OVER ( PARTITION BY user_id, `day` ORDER BY score DESC, total DESC ) AS rn
    FROM sleep
    WHERE user_id in ({placeholders})
 AND `day` >= '2026-01-01'
 AND `day` < '2027-01-01'
),

daily_sleep AS (
    SELECT user_id, `day`, total, score
    FROM ranked_sleep
    WHERE rn = 1
),

best_sleep AS (
    SELECT user_id, MAX(total) AS best_sleep_total
    FROM daily_sleep
    WHERE total BETWEEN 180 AND 900
    GROUP BY user_id
)

SELECT
    d.user_id,
    COUNT(*) AS total_recoveries,
    CONCAT(
        FLOOR(b.best_sleep_total / 60), 'h',
        IF(
            MOD(b.best_sleep_total, 60) > 0,
            CONCAT(' ', MOD(b.best_sleep_total, 60), 'm'),
            ''
        )
    ) AS best_sleep_duration,
    CASE
  WHEN b.best_sleep_total IS NULL THEN NULL
  ELSE CONCAT(
   FLOOR(ROUND(AVG(d.total)) / 60), 'h',
   IF(
    MOD(ROUND(AVG(d.total)), 60) > 0,
    CONCAT(' ', MOD(ROUND(AVG(d.total)), 60), 'm'),
    ''
   )
  )
 END AS average_sleep_duration,
    MAX(d.score) AS best_sleep_score,
    ROUND(AVG(d.score), 0) AS average_sleep_score
FROM daily_sleep d
LEFT JOIN best_sleep b ON b.user_id = d.user_id
GROUP BY d.user_id, b.best_sleep_total;
"""


# ------------------------------------------------------------
# 4. SLEEP RHYTHM
# ------------------------------------------------------------

SLEEP_RHYTHM_QUERY = """
	SELECT
	 user_id,
	 CASE
	  WHEN AVG(ssc_pct) >= 80 THEN 'Highly Consistent'
	  WHEN AVG(ssc_pct) >= 60 THEN 'Fairly Consistent'
	  WHEN AVG(ssc_pct) >= 40 THEN 'Moderately Consistent'
	  ELSE 'Irregular'
	 END AS sleep_rhythm,
	 ROUND(AVG(ssc_pct), 0) AS average_sleep_consistency_pct,
	 ROUND(AVG(ssc_total), 0) AS average_sleep_consistency_score,
	 COUNT(*) AS total_records
	FROM titan.vitality_score_metric_save
	WHERE user_id IN ({placeholders})
	AND `score_date` >= '2026-01-01'
	AND `score_date` < '2027-01-01'
	GROUP BY user_id
	HAVING COUNT(*) > 0;
"""


# ------------------------------------------------------------
# 5. VITALITY INDEX
# ------------------------------------------------------------

VITALITY_INDEX_QUERY = """
WITH ranked_vitality AS (
    SELECT user_id, product_id, score_date, total_score, sc_total, hmc_total,
        sqc_total, ssc_total, ai_score,
        ROW_NUMBER() OVER ( PARTITION BY user_id, score_date ORDER BY total_score DESC ) AS rn
    FROM titan.vitality_score_metric_save
    WHERE user_id IN ({placeholders})
	AND score_date >= '2026-01-01' AND score_date < '2027-01-01'
),

vitality AS (
    SELECT
        user_id,
        COUNT(*) AS total_records,
        ROUND(AVG(CASE WHEN total_score = -1 THEN 1 ELSE total_score END), 0) AS vitality_index_avg,
        ROUND(AVG(CASE WHEN sc_total = -1 THEN 0 ELSE sc_total END), 0) AS consistency_avg,
        ROUND(AVG(CASE WHEN hmc_total = -1 THEN 0 ELSE hmc_total END), 0) AS hourly_mobility_avg,
        ROUND(AVG(CASE WHEN sqc_total = -1 THEN 0 ELSE sqc_total END), 0) AS sleep_quality_avg,
        ROUND(AVG(CASE WHEN ssc_total = -1 THEN 0 ELSE ssc_total END), 0) AS sleep_schedule_avg,
        ROUND(AVG(CASE WHEN ai_score = -1 THEN 0 ELSE ai_score END), 0) AS ai_score_avg
    FROM ranked_vitality
    WHERE rn = 1
    GROUP BY user_id
),

classified AS (
    SELECT
        *,
        CASE
            WHEN vitality_index_avg <= 10 THEN 'Reset'
            WHEN vitality_index_avg <= 20 THEN 'Spark'
            WHEN vitality_index_avg <= 30 THEN 'Flow'
            WHEN vitality_index_avg <= 40 THEN 'Raise'
            WHEN vitality_index_avg <= 50 THEN 'Balance'
            WHEN vitality_index_avg <= 60 THEN 'Strength'
            WHEN vitality_index_avg <= 70 THEN 'Commit'
            WHEN vitality_index_avg <= 80 THEN 'Thrive'
            WHEN vitality_index_avg <= 90 THEN 'Sustain'
            ELSE 'Elevate'
        END AS vitality_index_category,

        CASE
            WHEN vitality_index_avg >= 61
             AND consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND sleep_quality_avg >= 61
             AND sleep_schedule_avg >= 61
                THEN 'The Consistency Champion'

            WHEN consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND sleep_quality_avg >= 41
             AND sleep_schedule_avg >= 41
                THEN 'The Movement Champion'

            WHEN sleep_quality_avg >= 61
             AND sleep_schedule_avg >= 61
                THEN 'The Sleep Guardian'

            WHEN consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND (sleep_quality_avg < 41 OR sleep_schedule_avg < 41)
                THEN 'The Active Explorer'

            WHEN consistency_avg >= 41
             AND hourly_mobility_avg >= 41
             AND sleep_quality_avg >= 41
             AND sleep_schedule_avg >= 41
                THEN 'The Steady Builder'

            ELSE 'The Wellness Rebalancer'
        END AS wellness_personality,
        
        CASE
            WHEN vitality_index_avg >= 61
             AND consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND sleep_quality_avg >= 61
             AND sleep_schedule_avg >= 61
                THEN 'You have found your rhythm. Your commitment to balanced habits makes wellness a natural part of your everyday life.'

            WHEN consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND sleep_quality_avg >= 41
             AND sleep_schedule_avg >= 41
                THEN 'You keep moving, keep pushing and keep showing up. Your energy drives your wellness journey.'

            WHEN sleep_quality_avg >= 61
             AND sleep_schedule_avg >= 61
                THEN 'You know that recovery is just as important as activity. Rest is your superpower.'

            WHEN consistency_avg >= 61
             AND hourly_mobility_avg >= 61
             AND (sleep_quality_avg < 41 OR sleep_schedule_avg < 41)
                THEN 'You love being active and exploring your limits. Bring that same commitment to your recovery.'

            WHEN consistency_avg >= 41
             AND hourly_mobility_avg >= 41
             AND sleep_quality_avg >= 41
             AND sleep_schedule_avg >= 41
                THEN 'Every step counts. You are building healthy habits that can make a lasting difference.'

            ELSE 'Your wellness journey is yours to shape. Find your balance, strengthen your habits and take your next step.'
        END AS persona_description
    FROM vitality
)

SELECT
    user_id,
    total_records,
    vitality_index_avg,
    vitality_index_category,
    consistency_avg,
    hourly_mobility_avg,
    sleep_quality_avg,
    sleep_schedule_avg,
    ai_score_avg,
    wellness_personality,
    persona_description
FROM classified;
"""


# ------------------------------------------------------------
# 6. HEART RATE MULTISPORT
# ------------------------------------------------------------

HEART_RATE_MULTISPORT_QUERY = """
        SELECT
            user_id,
            `type`,
            heart_rate_zones
        FROM multi_sport
        WHERE user_id IN ({placeholders})
          AND `day` >= '2026-01-01'
          AND `day` < '2027-01-01'
          AND heart_rate_zones IS NOT NULL
"""


# ------------------------------------------------------------
# 7. VO2 MAX ANNUAL CHANGE
# ------------------------------------------------------------

VO2_MAX_ANNUAL_CHANGE_QUERY = """
WITH vo2 AS (
    SELECT
        user_id, vo2_max,
        ROW_NUMBER() OVER ( ORDER BY `day` ASC, id ASC) AS first_rank,
        ROW_NUMBER() OVER ( ORDER BY `day` DESC, id DESC) AS last_rank
    FROM multi_sport
    WHERE user_id in ({placeholders})
 AND `day` >= '2026-01-01'
 AND `day` < '2027-01-01'
 AND vo2_max IS NOT NULL
 AND vo2_max <> 0
),
vo2_summary AS (
    SELECT
        user_id,
        MAX(CASE WHEN first_rank = 1 THEN vo2_max END) AS first_vo2_max,
        MAX(CASE WHEN last_rank = 1 THEN vo2_max END) AS latest_vo2_max
    FROM vo2
    GROUP BY user_id
),
user_details AS (
    SELECT user_id, gender, TIMESTAMPDIFF(YEAR, dob, '2026-12-31') AS age
    FROM user
)
SELECT
    v.user_id,
    CAST(v.first_vo2_max AS CHAR) AS first_vo2_max,
    CAST(v.latest_vo2_max AS CHAR) AS latest_vo2_max,
    'ml/kg/min' AS vo2_max_unit,
 CAST(
   ROUND(
    (
     CAST(v.latest_vo2_max AS DECIMAL(12,2))
     - CAST(v.first_vo2_max AS DECIMAL(12,2))
    )
    / NULLIF(
     CAST(v.first_vo2_max AS DECIMAL(12,2)), 0
    ) * 100
   )
   AS CHAR
  ) AS vo2_max_annual_change,
    u.age,
    CASE
        WHEN u.age BETWEEN 20 AND 29 THEN '20-29'
        WHEN u.age BETWEEN 30 AND 39 THEN '30-39'
        WHEN u.age BETWEEN 40 AND 49 THEN '40-49'
        WHEN u.age BETWEEN 50 AND 59 THEN '50-59'
        WHEN u.age BETWEEN 60 AND 69 THEN '60-69'
        WHEN u.age BETWEEN 70 AND 79 THEN '70-79'
        WHEN u.age BETWEEN 80 AND 89 THEN '80-89'
        ELSE NULL
    END AS age_group,
    u.gender,
    
    CASE
        WHEN LOWER(TRIM(u.gender)) IN ('male', 'm', '1') THEN
            CASE
                WHEN u.age BETWEEN 20 AND 29 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 63.5 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 54.5 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 49.0 THEN 'Good'
                        WHEN v.latest_vo2_max >= 43.6 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 30 AND 39 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 58.8 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 50.0 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 43.4 THEN 'Good'
                        WHEN v.latest_vo2_max >= 37.0 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 40 AND 49 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 54.6 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 45.2 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 37.9 THEN 'Good'
                        WHEN v.latest_vo2_max >= 32.4 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 50 AND 59 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 47.6 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 38.3 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 31.8 THEN 'Good'
                        WHEN v.latest_vo2_max >= 26.9 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 60 AND 69 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 40.6 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 32.0 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 26.5 THEN 'Good'
                        WHEN v.latest_vo2_max >= 22.8 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 70 AND 79 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 34.0 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 25.9 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 22.2 THEN 'Good'
                        WHEN v.latest_vo2_max >= 19.1 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 80 AND 89 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 24.1 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 21.4 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 18.4 THEN 'Good'
                        WHEN v.latest_vo2_max >= 16.6 THEN 'Fair'
                        ELSE 'Poor'
                    END
                ELSE NULL
            END

        WHEN LOWER(TRIM(u.gender)) IN ('female', 'f', '0','2') THEN
            CASE
                WHEN u.age BETWEEN 20 AND 29 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 52.1 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 44.8 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 39.0 THEN 'Good'
                        WHEN v.latest_vo2_max >= 34.0 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 30 AND 39 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 45.9 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 37.0 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 31.0 THEN 'Good'
                        WHEN v.latest_vo2_max >= 26.4 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 40 AND 49 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 41.1 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 33.0 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 27.7 THEN 'Good'
                        WHEN v.latest_vo2_max >= 23.9 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 50 AND 59 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 36.0 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 28.4 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 24.6 THEN 'Good'
                        WHEN v.latest_vo2_max >= 21.5 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 60 AND 69 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 30.0 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 24.3 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 20.9 THEN 'Good'
                        WHEN v.latest_vo2_max >= 18.3 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 70 AND 79 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 24.3 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 20.8 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 18.3 THEN 'Good'
                        WHEN v.latest_vo2_max >= 16.2 THEN 'Fair'
                        ELSE 'Poor'
                    END
                WHEN u.age BETWEEN 80 AND 89 THEN
                    CASE
                        WHEN v.latest_vo2_max >= 22.7 THEN 'Superior'
                        WHEN v.latest_vo2_max >= 18.4 THEN 'Excellent'
                        WHEN v.latest_vo2_max >= 16.0 THEN 'Good'
                        WHEN v.latest_vo2_max >= 14.7 THEN 'Fair'
                        ELSE 'Poor'
                    END
                ELSE NULL
            END

        ELSE NULL
    END AS vo2_max_category
FROM vo2_summary v
LEFT JOIN user_details u ON u.user_id = v.user_id;
		
"""


# ------------------------------------------------------------
# 8. USER DETAILS
# ------------------------------------------------------------

USER_DETAILS_QUERY = """
        SELECT
            user_id,
            user_code,
            TIMESTAMPDIFF(YEAR, dob, CURDATE()) AS age,
            gender
        FROM `user`
        WHERE user_id IN ({placeholders})
          AND gender IS NOT NULL
          AND user_code IS NOT NULL
"""
