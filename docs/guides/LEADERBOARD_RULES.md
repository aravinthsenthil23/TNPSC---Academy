# TNPSC AI Academy — Enterprise Leaderboard Rules

## 1. Eligibility & Fairness
Enterprise leaderboards (`GET /api/v1/analytics/leaderboards`) are served by `AnalyticsService.get_enterprise_leaderboard()` from `leaderboard_entries` joined with `users`, `test_versions`, and `test_templates`.

1. **Same Test Version Only:** Rankings compare students who completed the **exact same `test_version_id`** (`TestVersion`), preventing apples-to-oranges comparisons across different test templates or revised versions.
2. **Invalidated Attempts Excluded:** Attempts marked `INVALIDATED` or superseded (`is_latest=False`) are excluded from leaderboard computation.
3. **Deterministic Tie-Breaking:** Ties on score/marks are broken deterministically by `accuracy` and `time_taken_seconds` as stored in `LeaderboardEntry.rank_position`.
4. **Opt-In / Privacy:** Leaderboard entries expose rank, display name/anonymized label, score, percentage, accuracy, and time taken without leaking private student PII (email, phone, internal IDs).
