
## Phase 9 — Current Affairs & Notification Preferences Tables (`0009_phase9_current_affairs`)
- `current_affairs_sources`: Verified official RSS/API source registry (`authority_level`, `sync_interval_hours`, sync status).
- `current_affairs_articles`: Bilingual articles (`title_en/ta`, `summary_en/ta`, `explanation_en/ta`), separated `original_published_date` & `event_date`, unique `content_checksum`, `verification_status`, `publication_status`.
- `current_affairs_quizzes` & `current_affairs_quiz_questions`: Verified daily/weekly/monthly CA quizzes.
- `current_affairs_compilations`: Monthly PDF compilation metadata.
- `notification_preferences`: Per-user channel toggles, `Asia/Kolkata` quiet hours, and disabled categories.

